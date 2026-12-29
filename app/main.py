import asyncio
import logging
import os
import threading
import time
from collections import deque
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timedelta, timezone
from logging.handlers import RotatingFileHandler

import psycopg2
from psycopg2.extras import RealDictCursor
from psycopg2.pool import ThreadedConnectionPool
import requests
from apscheduler.schedulers.background import BackgroundScheduler
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

HA_URL = os.getenv("HA_URL", "http://10.2.7.245:8123").rstrip("/")
HA_TOKEN = os.getenv("HA_TOKEN")
TABLE_NAME = os.getenv("PG_TABLE", "air_quality")
LOG_FILE = "error.log"
POLL_INTERVAL_SECONDS = max(1.0, float(os.getenv("POLL_INTERVAL_SECONDS", "2")))
AQI_WINDOW_SIZE = 12
AQI_WARMUP_MINUTES = 65  # ครอบคลุม 12 รอบ x 5 นาที + เผื่อจังหวะเวลาคลาดเคลื่อน
ERROR_LOG_THROTTLE_SECONDS = 60.0

CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "*").split(",")
    if origin.strip()
]

TH_TZ = timezone(timedelta(hours=7))

# หน่วยบนหน้าจอ Inkbird IAQM-129-W:
# CO2: ppm | Temp: °C | Humidity: % | PM2.5: µg/m³ | PM10: µg/m³ | TVOC: mg/m³ | HCHO: mg/m³
ENTITIES = {
    "co2_ppm": "sensor.tc2_301_iaqm_129_w_f3_carbon_dioxide",
    "hcho_mgm3": "sensor.tc2_301_iaqm_129_w_f3_formaldehyde",
    "humidity": "sensor.tc2_301_iaqm_129_w_f3_humidity",
    "pm25_ugm3": "sensor.tc2_301_iaqm_129_w_f3_pm2_5",
    "temp_c": "sensor.tc2_301_iaqm_129_w_f3_temperature",
    "tvoc_mgm3": "sensor.tc2_301_iaqm_129_w_f3_volatile_organic_compounds",
    # TODO: เพิ่ม PM10 เมื่อตรวจสอบ entity_id จริงใน Home Assistant แล้ว
}

HEADERS = {
    "Authorization": f"Bearer {HA_TOKEN}" if HA_TOKEN else "",
    "Content-Type": "application/json",
}


# ตั้งค่า Logging (thread-safe + rotating log กัน error.log โตไม่หยุด)
logger = logging.getLogger("iaqm129w")
logger.setLevel(logging.INFO)
if not logger.handlers:
    formatter = logging.Formatter("[%(asctime)s] %(levelname)s %(message)s")
    formatter.converter = lambda *args: datetime.now(TH_TZ).timetuple()

    file_handler = RotatingFileHandler(
        LOG_FILE, maxBytes=2_000_000, backupCount=3, encoding="utf-8"
    )
    file_handler.setLevel(logging.WARNING)
    file_handler.setFormatter(formatter)

    stream_handler = logging.StreamHandler()
    stream_handler.setLevel(logging.INFO)
    stream_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(stream_handler)

# State กลางที่ป้องกันด้วย Lock
aqi_history_1h: deque[int] = deque(maxlen=AQI_WINDOW_SIZE)
aqi_lock = threading.Lock()

latest_sensor_data: dict | None = None
cache_lock = threading.Lock()

ha_session = requests.Session()
ha_session.headers.update(HEADERS)
ha_fetch_lock = threading.Lock()

_last_error_log: dict[str, float] = {}
_error_throttle_lock = threading.Lock()

db_pool: ThreadedConnectionPool | None = None
db_pool_lock = threading.Lock()


def log_throttled(key: str, message: str, level: int = logging.WARNING):
    """กัน error ซ้ำ ๆ เขียนลง error.log รัวเกินไปตอน HA ล่ม"""
    now = time.monotonic()
    with _error_throttle_lock:
        last = _last_error_log.get(key, 0.0)
        if now - last < ERROR_LOG_THROTTLE_SECONDS:
            return
        _last_error_log[key] = now
    logger.log(level, message)


def clear_error_throttle(key: str):
    with _error_throttle_lock:
        if key in _last_error_log:
            _last_error_log.pop(key, None)


def validate_config():
    missing = []
    if not HA_TOKEN:
        missing.append("HA_TOKEN")
    if not os.getenv("PG_DB"):
        missing.append("PG_DB")
    if not os.getenv("PG_PASSWORD"):
        missing.append("PG_PASSWORD")
    if missing:
        logger.warning("Missing required environment variables: %s", ", ".join(missing))


def get_db_pool() -> ThreadedConnectionPool:
    global db_pool
    with db_pool_lock:
        if db_pool is None:
            db_pool = ThreadedConnectionPool(
                minconn=1,
                maxconn=10,
                host=os.getenv("PG_HOST", "localhost"),
                port=os.getenv("PG_PORT", "5432"),
                dbname=os.getenv("PG_DB"),
                user=os.getenv("PG_USER", "postgres"),
                password=os.getenv("PG_PASSWORD"),
                connect_timeout=5,
            )
        return db_pool


@contextmanager
def db_conn():
    """ยืม connection จาก pool และคืนกลับเสมอ (แก้ connection leak ของ psycopg2)"""
    pool = get_db_pool()
    conn = pool.getconn()
    try:
        yield conn
        conn.commit()
    except Exception:
        if conn.closed == 0:
            conn.rollback()
        raise
    finally:
        pool.putconn(conn, close=(conn.closed != 0))


def close_db_pool():
    global db_pool
    with db_pool_lock:
        if db_pool is not None:
            db_pool.closeall()
            db_pool = None


def init_db():
    """สร้างตารางใหม่พร้อมคอลัมน์ id รันเลขอัตโนมัติ"""
    query = f"""
    CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
        id SERIAL PRIMARY KEY,
        ts TIMESTAMPTZ NOT NULL,
        temp_c DOUBLE PRECISION,
        co2_ppm DOUBLE PRECISION,
        humidity DOUBLE PRECISION,
        hcho_mgm3 DOUBLE PRECISION,
        tvoc_mgm3 DOUBLE PRECISION,
        pm25_ugm3 DOUBLE PRECISION,
        aqi_calc INTEGER
    );
    CREATE INDEX IF NOT EXISTS idx_{TABLE_NAME}_ts ON {TABLE_NAME} (ts DESC);
    """
    with db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(query)


def calc_aqi_pm25(pm25: float | None) -> int | None:
    """คำนวณ AQI จาก PM2.5 ตามเกณฑ์เครื่อง Inkbird (HJ 633-2012)"""
    if pm25 is None:
        return None
    c = float(pm25)
    if c < 0:
        log_throttled("neg_pm25", f"Ignoring negative PM2.5 value: {c}")
        return None
    breakpoints = [
        (0.0, 35.0, 0, 50),
        (35.0, 75.0, 50, 100),
        (75.0, 115.0, 100, 150),
        (115.0, 150.0, 150, 200),
        (150.0, 250.0, 200, 300),
        (250.0, 350.0, 300, 400),
        (350.0, 500.0, 400, 500),
    ]
    for c_low, c_high, i_low, i_high in breakpoints:
        if c_low <= c <= c_high:
            return round(((i_high - i_low) / (c_high - c_low)) * (c - c_low) + i_low)
    return 500


def get_aqi_avg_1h() -> int | None:
    """อ่านค่าเฉลี่ย AQI 1 ชม. อย่างปลอดภัยข้าม thread"""
    with aqi_lock:
        snapshot = list(aqi_history_1h)
    return round(sum(snapshot) / len(snapshot)) if snapshot else None


def warmup_aqi_history():
    """โหลดค่า PM2.5 ล่าสุดภายใน ~1 ชม. จาก DB มาตั้งต้น aqi_history_1h หลังเปิด/รีสตาร์ตเซิร์ฟเวอร์"""
    query = f"""
    SELECT pm25_ugm3
    FROM {TABLE_NAME}
    WHERE pm25_ugm3 IS NOT NULL
      AND ts >= NOW() - %s
    ORDER BY ts DESC
    LIMIT %s
    """
    try:
        with db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(query, (timedelta(minutes=AQI_WARMUP_MINUTES), AQI_WINDOW_SIZE))
                rows = cur.fetchall()
        restored = []
        for (pm25,) in reversed(rows):
            aqi = calc_aqi_pm25(pm25)
            if aqi is not None:
                restored.append(aqi)
        with aqi_lock:
            aqi_history_1h.clear()
            aqi_history_1h.extend(restored)
        logger.info("Warmed up AQI 1h window with %d reading(s) from DB", len(restored))
    except Exception as e:
        logger.warning("Could not warm up AQI history from DB: %s", e)


def normalize_gas_unit(key: str, val: float, unit: str | None) -> float:
    """แปลงหน่วย HCHO / TVOC ให้เป็น mg/m³ ตรงกับหน้าจอเครื่อง Inkbird โดยอิง unit_of_measurement จาก HA"""
    u = (unit or "").strip().lower().replace("μ", "µ")
    if "µg" in u or "ug" in u:
        return round(val / 1000.0, 4)
    if "mg" in u:
        return round(val, 4)
    if not u:
        # กรณี HA ไม่ส่งหน่วยมา ให้คง fallback เฉพาะ HCHO แบบเดิมและแจ้งเตือน
        if key == "hcho_mgm3" and val > 1.0:
            log_throttled(f"unit_{key}", f"Missing unit for {key}; converting heuristic value={val}")
            return round(val / 1000.0, 4)
        return val
    log_throttled(f"unit_{key}", f"Unexpected unit for {key}: '{unit}' (keeping raw value)")
    return val


def fetch_state(entity_id: str) -> tuple[float | None, str | None]:
    if not HA_TOKEN:
        log_throttled("missing_ha_token", "HA_TOKEN is not set; skipping Home Assistant fetch")
        return None, None
    try:
        res = ha_session.get(f"{HA_URL}/api/states/{entity_id}", timeout=5)
        res.raise_for_status()
        payload = res.json()
        state = payload.get("state")
        unit = (payload.get("attributes") or {}).get("unit_of_measurement")
        clear_error_throttle(entity_id)
        if state in (None, "unknown", "unavailable"):
            return None, unit
        return float(state), unit
    except Exception as e:
        log_throttled(entity_id, f"Error fetching {entity_id}: {e}")
        return None, None


def get_cached_sensor_data() -> dict | None:
    with cache_lock:
        return dict(latest_sensor_data) if latest_sensor_data is not None else None


def read_realtime_sensors() -> dict:
    """ดึงค่าสดจาก Home Assistant ณ วินาทีนั้น พร้อมอัปเดต cache กลาง"""
    global latest_sensor_data
    with ha_fetch_lock:
        data: dict = {
            "ts": datetime.now(TH_TZ).isoformat(),
        }
        for key, entity_id in ENTITIES.items():
            val, unit = fetch_state(entity_id)
            if val is not None and key in ("hcho_mgm3", "tvoc_mgm3"):
                val = normalize_gas_unit(key, val, unit)
            data[key] = val

        # AQI สด (ตรงกับหน้าจอเครื่อง Inkbird)
        data["aqi_realtime"] = calc_aqi_pm25(data["pm25_ugm3"])
        # AQI เฉลี่ย 1 ชั่วโมงล่าสุด (จากรอบเก็บทุก 5 นาที)
        data["aqi_avg_1h"] = get_aqi_avg_1h()

    with cache_lock:
        latest_sensor_data = dict(data)
    return data


def collect_and_save_5min():
    """รันทุก 5 นาที: ข้ามการบันทึกถ้าเป็น NULL ทั้งหมด และบันทึกลง error.log แทน"""
    row = read_realtime_sensors()

    sensor_keys = ["temp_c", "co2_ppm", "humidity", "hcho_mgm3", "tvoc_mgm3", "pm25_ugm3"]
    if all(row[k] is None for k in sensor_keys):
        log_throttled(
            "skip_insert",
            "SKIP INSERT: ดึงข้อมูลจาก Home Assistant ไม่ได้ (ค่าเป็น NULL ทั้งหมด)",
        )
        return

    if row["aqi_realtime"] is not None:
        with aqi_lock:
            aqi_history_1h.append(row["aqi_realtime"])
            count = len(aqi_history_1h)
            aqi_to_save = round(sum(aqi_history_1h) / count)
        if count == AQI_WINDOW_SIZE:
            logger.info("[%s] ครบ 1 ชั่วโมง -> AQI เฉลี่ย = %s", row["ts"], aqi_to_save)
    else:
        aqi_to_save = get_aqi_avg_1h()

    # อัปเดต cache ให้ aqi_avg_1h สอดคล้องทันทีหลัง append
    with cache_lock:
        if latest_sensor_data is not None:
            latest_sensor_data["aqi_avg_1h"] = aqi_to_save

    db_row = {
        "ts": row["ts"],
        "temp_c": row["temp_c"],
        "co2_ppm": row["co2_ppm"],
        "humidity": row["humidity"],
        "hcho_mgm3": row["hcho_mgm3"],
        "tvoc_mgm3": row["tvoc_mgm3"],
        "pm25_ugm3": row["pm25_ugm3"],
        "aqi_calc": aqi_to_save,
    }

    insert_sql = f"""
    INSERT INTO {TABLE_NAME}
    (ts, temp_c, co2_ppm, humidity, hcho_mgm3, tvoc_mgm3, pm25_ugm3, aqi_calc)
    VALUES (%(ts)s, %(temp_c)s, %(co2_ppm)s, %(humidity)s, %(hcho_mgm3)s, %(tvoc_mgm3)s, %(pm25_ugm3)s, %(aqi_calc)s)
    """
    try:
        with db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(insert_sql, db_row)
        logger.info(
            "[%s] Saved (5-min): PM2.5=%s, AQI_1h=%s",
            db_row["ts"],
            db_row["pm25_ugm3"],
            db_row["aqi_calc"],
        )
    except Exception as e:
        logger.error("Database insert error: %s", e)


async def poll_realtime_loop(stop_event: asyncio.Event):
    """Background poller ตัวเดียวดึงข้อมูลจาก HA แล้วอัปเดต cache ให้ทุก API / WebSocket ใช้ร่วมกัน"""
    while not stop_event.is_set():
        await asyncio.to_thread(read_realtime_sensors)
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=POLL_INTERVAL_SECONDS)
        except asyncio.TimeoutError:
            pass


@asynccontextmanager
async def lifespan(app: FastAPI):
    validate_config()
    try:
        init_db()
        warmup_aqi_history()
    except Exception as e:
        logger.error("Database startup initialization failed: %s", e)

    await asyncio.to_thread(collect_and_save_5min)

    scheduler = BackgroundScheduler()
    scheduler.add_job(collect_and_save_5min, "interval", minutes=5, max_instances=1)
    scheduler.start()

    stop_event = asyncio.Event()
    poll_task = asyncio.create_task(poll_realtime_loop(stop_event))
    try:
        yield
    finally:
        stop_event.set()
        poll_task.cancel()
        try:
            await poll_task
        except asyncio.CancelledError:
            pass
        scheduler.shutdown(wait=False)
        close_db_pool()
        ha_session.close()


app = FastAPI(title="IAQM-129W Air Quality API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/air-quality")
def get_air_quality():
    """คืนค่าล่าสุดจาก cache กลาง (ดึงสดทันทีหากยังไม่มี cache)"""
    cached = get_cached_sensor_data()
    return cached if cached is not None else read_realtime_sensors()


@app.get("/api/air-quality/history")
def get_history(limit: int = Query(default=24, ge=1, le=1000)):
    """ดึงข้อมูลย้อนหลังจาก PostgreSQL สำหรับทำกราฟ / เทรนโมเดล"""
    query = f"SELECT * FROM {TABLE_NAME} ORDER BY ts DESC LIMIT %s"
    try:
        with db_conn() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query, (limit,))
                return cur.fetchall()
    except Exception as e:
        logger.error("Database query error in /api/air-quality/history: %s", e)
        raise HTTPException(status_code=503, detail="Database unavailable")


@app.websocket("/ws/air-quality")
async def websocket_air_quality(websocket: WebSocket):
    """WebSocket ส่งข้อมูลจาก cache กลางให้หน้าเว็บทุก ๆ POLL_INTERVAL_SECONDS วินาที"""
    await websocket.accept()
    try:
        while True:
            data = get_cached_sensor_data()
            if data is None:
                data = await asyncio.to_thread(read_realtime_sensors)
            await websocket.send_json(data)
            await asyncio.sleep(POLL_INTERVAL_SECONDS)
    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected")
    except Exception as e:
        logger.warning("WebSocket error: %s", e)


if __name__ == "__main__":
    import sys
    from pathlib import Path
    import uvicorn

    project_root = str(Path(__file__).resolve().parent.parent)
    if project_root not in sys.path:
        sys.path.insert(0, project_root)

    reload_enabled = os.getenv("UVICORN_RELOAD", "false").lower() == "true"
    target = "app.main:app" if reload_enabled else app
    uvicorn.run(target, host="0.0.0.0", port=8000, reload=reload_enabled)
