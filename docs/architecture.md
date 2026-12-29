# Architecture — Group 2 (TC2-301)

> อัปเดตล่าสุด: 2026-12-28 (จาก System Diagram กลุ่มที่ 2 และโค้ดปัจจุบันใน `Main.py`)

## System Pipeline
1. **Sensing (`Inkbird IAQM-129-W`)**
   - ค่าที่ต้องวัดตามสเกล: `CO₂`, `PM2.5`, `PM10`, `Temp`, `Humidity`, `TVOC`, `HCHO`, `AQI`
   - ปัจจุบันดึงผ่าน Home Assistant REST API (`/api/states/<entity_id>`)
   - Entity ที่ผูกแล้วใน `Main.py`:
     - `co2_ppm`: `sensor.tc2_301_iaqm_129_w_f3_carbon_dioxide`
     - `hcho_mgm3`: `sensor.tc2_301_iaqm_129_w_f3_formaldehyde`
     - `humidity`: `sensor.tc2_301_iaqm_129_w_f3_humidity`
     - `pm25_ugm3`: `sensor.tc2_301_iaqm_129_w_f3_pm2_5`
     - `temp_c`: `sensor.tc2_301_iaqm_129_w_f3_temperature`
     - `tvoc_mgm3`: `sensor.tc2_301_iaqm_129_w_f3_volatile_organic_compounds`
   - หมายเหตุ: บนตัวเครื่อง **Inkbird IAQM-129-W** แสดงค่า **`PM10` (`µg/m³`)** ด้วย (ยังรอตรวจสอบ `entity_id` ใน Home Assistant เพื่อเพิ่มเข้า `Main.py`)

### หน่วยและเกณฑ์ระดับสีจากตัวเครื่อง Inkbird IAQM-129-W (ยืนยันจากรูปตัวเครื่อง 2026-12-29)
| ค่า | หน่วยบนจอเครื่อง | Good (เขียว) | Acceptable (เหลือง) | Unhealthy (ส้ม) |
|---|---|---|---|---|
| `Temp` | `°C` | — | — | — |
| `Humidity` | `%` | — | — | — |
| `CO₂` | `ppm` | `400–1000` | `1001–1400` | `1401–5000` |
| `PM2.5` | `µg/m³` | `0–35` | `36–75` | `76–999` |
| `PM10` | `µg/m³` | `0–60` | `61–80` | `81–999` |
| `TVOC` | `mg/m³` | `0–0.5` | `0.51–1.0` | `1.01–5` |
| `HCHO` | `mg/m³` | `0–0.08` | `0.081–0.1` | `0.11–2` |
| `AQI` | *(ตัวเลข)* | `0–50` | `51–100` | `101–500` |

> ตรวจสอบจริงกับหน้าจอเครื่อง: `PM2.5 = 28 µg/m³` → `calc_aqi_pm25(28) = 40` ตรงกับ `AQI = 040` บนจอเครื่องพอดี

### กลไกความเสถียรใน `Main.py` (อัปเดต 2026-12-29)
- **Connection Pool**: ใช้ `psycopg2.pool.ThreadedConnectionPool` คืน connection ทุกครั้งผ่าน context manager `db_conn()`
- **Shared Poller & Cache**: Background `asyncio` loop ดึงข้อมูลจาก Home Assistant รอบเดียวทุก `POLL_INTERVAL_SECONDS` (ค่าเริ่มต้น `2` วินาที) ผ่าน `requests.Session` แล้วแชร์ cache ให้ทั้ง `GET /api/air-quality` และ `WS /ws/air-quality`
- **AQI 1h Warmup**: ตอนเริ่มเซิร์ฟเวอร์จะโหลด `pm25_ugm3` ล่าสุดจากตาราง `tc301` ภายใน **65 นาทีล่าสุด** (สูงสุด 12 ค่า) มาคำนวณ `aqi_history_1h` ต่อเนื่องกันหลังรีสตาร์ต (ถ้าล่มนานเกิน 1 ชม. จะไม่ดึงค่าเก่ามาปน)
- **Logging**: ใช้ `logging` + `RotatingFileHandler` (`error.log`, สูงสุด 2 MB x 3 ไฟล์) พร้อม throttle error ซ้ำทุก 60 วินาทีต่อ entity
2. **AI Control Engine** *(ยังไม่ได้เริ่มพัฒนา)*
   - วิเคราะห์คุณภาพอากาศ (Air Quality Analysis)
   - กำหนดกฎควบคุมอุปกรณ์แบบ Rule-based / AI Hybrid
   - ปรับการทำงานตามจำนวนคน (รับ JSON จากกลุ่มที่ 1)
   - เพิ่มประสิทธิภาพพลังงาน (Energy Optimization)
3. **Tiny LLM Agent (On-Premise) + MCP** *(ยังไม่ได้เริ่มพัฒนา)*
   - ถาม-ตอบข้อมูลสภาพแวดล้อม, แนะนำการตั้งค่าควบคุม, วิเคราะห์ข้อผิดปกติ
   - สั่งงานอุปกรณ์ผ่าน MCP (Natural Language)
   - ช่องทางให้บริการที่วางแผนไว้: Web / LINE / API
   - Model ตัวอย่างจากแผน: Llama 3.2, Phi, Qwen
4. **Actuation** *(ยังไม่ได้เริ่มพัฒนา)*
   - เครื่องปรับอากาศ (Air Conditioner), ระบบเติมอากาศ (Ventilation / Fresh Air), แสงสว่าง (Lighting)
   - ควบคุมผ่าน `ESP32` / `Modbus` / `Relay`
5. **Data Exchange & Storage**
   - เป้าหมาย: `MQTT Broker` ↔ `MCP Gateway` ↔ `Database (Time-series / Event / Log)`
   - ปัจจุบัน: `PostgreSQL` (ตาราง `tc301`, เก็บทุก 5 นาที)

## Current Database Schema (`tc301`)
```sql
CREATE TABLE IF NOT EXISTS tc301 (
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
CREATE INDEX IF NOT EXISTS idx_tc301_ts ON tc301 (ts DESC);
```
- `aqi_calc`: ค่าเฉลี่ย AQI จาก PM2.5 (สูตร Inkbird HJ 633-2012) จากรอบเก็บทุก 5 นาที สูงสุด 12 รอบ (~1 ชั่วโมง)

## Target KPIs (Group 2)
| ตัวชี้วัด | เป้าหมาย |
|---|---|
| ความแม่นยำการควบคุม | `≥ 95%` |
| ลดการใช้พลังงาน | `≥ 15–30%` |
| `CO₂` | `< 1,000 ppm` |
| `PM2.5` | `≤ 25 µg/m³` |
| เวลาตอบสนองสั่งควบคุมอุปกรณ์ | `≤ 3 วินาที` |
| ความถูกต้องคำตอบ Tiny LLM Agent | `≥ 95%` |

## Deployment & Security (Target)
- `Docker` containerization
- `TLS` encryption + PQC-Ready (Post-Quantum Cryptography readiness)
