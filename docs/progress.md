# Project Progress — Group 2 (TC2-301)

> อัปเดตล่าสุด: 2026-12-29
> ไฟล์นี้ใช้ส่งต่อบริบทระหว่างแชท — ก่อนปิดแชทให้สั่ง AI อัปเดตไฟล์นี้ และเมื่อเปิดแชทใหม่ให้เริ่มด้วย "อ่าน `docs/progress.md` แล้วทำต่อ"

## Current Focus (ขอบเขตงานของผู้ใช้ตอนนี้)
**เก็บข้อมูลเซนเซอร์ → ส่งขึ้นเว็บ (API/WS) → เก็บลง PostgreSQL ให้เพื่อนในกลุ่มนำไปเทรนโมเดลต่อ**
- Priority สูงสุดตอนนี้คือ **ความเสถียรของระบบเก็บข้อมูล, ความสะอาด/ถูกต้องของข้อมูลใน DB (`tc301`) และ API/WS ที่ไม่หน่วง/ไม่ล่ม**
- ส่วนอื่นของกลุ่ม 2 (`MQTT`, `AI Control Engine`, `ESP32`, `MCP`, `Tiny LLM`, `Docker`, `TLS/PQC`) ไว้เป็นภาพรวม/งานของเพื่อนในกลุ่มหรือเฟสถัดไป

## Done
- [x] เชื่อมต่อ Home Assistant ดึงค่าจากเครื่อง `Inkbird IAQM-129-W` (`co2_ppm`, `hcho_mgm3`, `humidity`, `pm25_ugm3`, `temp_c`, `tvoc_mgm3`)
- [x] คำนวณ AQI จาก PM2.5 ตามเกณฑ์ Inkbird (HJ 633-2012) — ยืนยันตรงกับหน้าจอเครื่องจริง (`PM2.5=28` → `AQI=40`)
- [x] บันทึกหน่วยจริงและเกณฑ์ระดับสีจากตัวเครื่อง `Inkbird IAQM-129-W` ลง `docs/architecture.md` (ยืนยันว่าตัวเครื่องมี `PM10` ด้วย)
- [x] บันทึกข้อมูลลง PostgreSQL ตาราง `tc301` ทุก 5 นาที พร้อมข้ามแถวที่เป็น NULL ทั้งหมด
- [x] สร้าง FastAPI endpoints: `GET /api/air-quality`, `GET /api/air-quality/history`, `WS /ws/air-quality`
- [x] แก้บั๊กและความเสถียรหลักใน `Main.py`:
  - เปลี่ยนเป็น `ThreadedConnectionPool` + `db_conn()` context manager (แก้ DB connection leak)
  - แก้ `calc_aqi_pm25` ให้คืน `None` เมื่อ `pm25` ติดลบ
  - แปลงหน่วย `hcho_mgm3` และ `tvoc_mgm3` โดยอ่าน `unit_of_measurement` จาก `attributes` ของ HA โดยตรง (`normalize_gas_unit`)
  - เพิ่ม `threading.Lock` ให้ `aqi_history_1h` และเพิ่ม `warmup_aqi_history()` โหลดค่า `pm25_ugm3` ภายใน 65 นาทีล่าสุดจาก DB ตอนเริ่มแอป
  - แยก background `poll_realtime_loop` + cache กลาง + `requests.Session` (ไม่ยิง HA ซ้ำต่อจำนวน WebSocket client)
  - เปลี่ยน `write_log` เป็น `logging` + `RotatingFileHandler` พร้อม throttle error ซ้ำทุก 60 วินาที
  - Validate `limit` (`1..1000`) และเรียง `ORDER BY ts DESC` ใน `/api/air-quality/history`, รองรับ `CORS_ORIGINS`, `POLL_INTERVAL_SECONDS`, `UVICORN_RELOAD` ผ่าน `.env`
  - เพิ่ม startup config validation และ error handling ตอน DB ล่ม
- [x] ทำความสะอาด `Node.js` (ลบ hardcoded token ออก เปลี่ยนไปอ่าน `HA_URL`/`HA_TOKEN` จาก env และแก้ double slash)
- [x] สร้าง `.gitignore`, `.env.example`, `requirements.txt` (อิงเวอร์ชันที่ติดตั้งจริง)
- [x] จัดตั้งระบบเอกสารส่งต่อบริบทข้ามแชท (`AGENTS.md`, `docs/architecture.md`, `docs/integration.md`, `docs/progress.md`) และบันทึกขอบเขตงานของทั้ง 3 กลุ่มครบแล้ว

## Remaining / Known Items
- **Action needed (ผู้ใช้)**: **Revoke token เก่าใน Home Assistant** (ตัวที่เคยอยู่ใน `Node.js` เดิม) แล้วสร้างใหม่ใส่ใน `.env` หากยังไม่ได้ทำ
- **ยังไม่ได้ทดสอบกับ HA/DB จริงหลังแก้**: ทดสอบเฉพาะ syntax (`py_compile`) และ unit assertions ของ `calc_aqi_pm25` / `normalize_gas_unit` — ควรทดลองรัน `python Main.py` ต่อกับ HA/PostgreSQL จริงเพื่อยืนยันการทำงาน
- **PM10**: ตัวเครื่อง Inkbird IAQM-129-W แสดง `PM10 (µg/m³)` แต่ยังรอตรวจ `entity_id` ใน Home Assistant เพื่อเพิ่มเข้า `Main.py` และ DB
- **DB training usability**: พิจารณาว่าจะเพิ่มคอลัมน์ `aqi_realtime` และ `pm10_ugm3` แยกใน `tc301` หรือไม่ เพื่อความชัดเจนเวลาเพื่อนนำไปเทรนโมเดล
- **CORS / Auth สำหรับใช้งานจริง**: ตอนนี้ `CORS_ORIGINS` ตั้ง default เป็น `*` ไว้ให้ทดสอบสะดวก — ควรจำกัด origin ของกลุ่ม 3 เมื่อ deploy จริง

## Next Steps (Backlog)
### โฟกัสปัจจุบันของผู้ใช้ (Data Collection → Web API → DB for Training)
- [ ] Revoke token เก่าใน Home Assistant และทดสอบรัน `Main.py` ใหม่กับ HA/PostgreSQL จริง (ดู log ตอน startup ว่า warm up AQI สำเร็จ และเช็ค `/api/air-quality`, `/api/air-quality/history`, `/ws/air-quality`)
- [ ] ตรวจสอบ `entity_id` ของ `PM10` ใน Home Assistant (และยืนยันกับกลุ่ม 3 / เพื่อนในกลุ่มว่าจะเก็บเพิ่มไหม)
- [ ] ตรวจสอบคุณภาพ/ความสม่ำเสมอของข้อมูลในตาราง `tc301` สำหรับการนำไปเทรน (เช่น พิจารณาเก็บ `aqi_realtime` แยกจาก `aqi_avg_1h` และสร้าง date-range filter หรือ CSV export)
- [ ] ยืนยัน API contract & `CORS_ORIGINS` กับทีมเว็บ/กลุ่ม 3 (คุม Latency `≤ 2 วินาที`)

### เฟสถัดไป / ขอบเขตภาพรวมของกลุ่มที่ 2 (เพื่ออ้างอิง)
- [ ] ประชุมยืนยันรายการใน `docs/integration.md` กับกลุ่ม 1 และกลุ่ม 3 (MQTT/MCP กลาง, JSON schema, auth/CORS, แหล่งข้อมูล `Energy/Power`, การควบคุม Manual/Auto)
- [ ] ออกแบบและทำ endpoint / MQTT subscriber สำหรับรับ **JSON จำนวนคน** จากกลุ่ม 1 (รองรับ KPI `≤ 1 วินาที`)
- [ ] ตั้งค่า `MQTT Broker` และออกแบบ topic สำหรับข้อมูลเซนเซอร์และสถานะอุปกรณ์
- [ ] พัฒนา AI Control Engine (Rule-based / Hybrid) + เชื่อมต่อ `ESP32` / `Modbus` / `Relay` (ตอบสนอง `≤ 3 วินาที`)
- [ ] พัฒนา `MCP Gateway` (พร้อม Access Control & Audit Log) และ `Tiny LLM Agent (On-Premise)`
- [ ] Containerize ด้วย `Docker` และตั้งค่า `TLS 1.3` (+ PQC-Ready)

## Session Log
- **2026-12-28**: รีวิวโค้ด `Main.py` / `Node.js`, ออกแบบวิธีแชร์บริบทโปรเจกต์ข้ามแชท และสร้าง `AGENTS.md`, `docs/architecture.md`, `docs/integration.md`, `docs/progress.md`
- **2026-12-29**: อัปเดต `docs/integration.md` ด้วยขอบเขตงาน/เทคโนโลยี/KPI ของกลุ่ม 1 และ 3; ปรับโฟกัสงานปัจจุบันของผู้ใช้; บันทึกหน่วย/เกณฑ์ระดับสีจากตัวเครื่องจริง; แก้บั๊กและความเสถียรใน `Main.py` + ทำความสะอาด `Node.js` + สร้าง `.gitignore`, `.env.example`, `requirements.txt`
