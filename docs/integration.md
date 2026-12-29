# Cross-Group Integration Contracts & Scope Overview

> อัปเดตล่าสุด: 2026-12-29 (เพิ่มรายละเอียดขอบเขตงานจาก System Diagram ของกลุ่มที่ 1 และกลุ่มที่ 3)
> เมื่อตกลงรายละเอียดเพิ่มกับกลุ่ม 1 หรือกลุ่ม 3 ให้แก้ไฟล์นี้และบันทึกหมายเหตุวันที่เปลี่ยนแปลงไว้ด้านล่าง

---

## ภาพรวมขอบเขตงานของกลุ่มอื่น (อ้างอิงจาก System Diagram)

### กลุ่มที่ 1 — AI Occupancy & Multi-Sensor Fusion
- **หน้าที่หลัก**: ตรวจจับและนับจำนวนคนในห้อง TC2-301 แบบเรียลไทม์ด้วยการผสาน **CCTV (YOLO)** และ **UWB** บน Edge AI Computer + พัฒนา **Tiny LLM Agent** & **MCP Service**
- **ผลลัพธ์ / ข้อมูลที่กลุ่ม 1 มี**:
  - จำนวนคนแบบเรียลไทม์ (Real-time People Count)
  - แผนที่ความหนาแน่น (Occupancy Heatmap)
  - การแจ้งเตือนเหตุผิดปกติ (คนหนาแน่นเกิน / ไม่มีผู้ใช้งาน)
  - API / MCP Service (`Web / LINE / API`)
- **Tech Stack**: `YOLO`, `UWB`, `Python`, `Tiny LLM` (Llama 3.2 / Phi / Qwen), `MCP`, `Docker`, `TLS + PQC-Ready`
- **KPI กลุ่มที่ 1**: Accuracy `≥ 95%` (เดิม ~80%), Latency `≤ 1 วินาที`, รองรับ `≥ 30 คน`, Tiny LLM Agent Q&A, Secure API/MCP (PQC-Ready)

### กลุ่มที่ 3 — Digital Twin, UI & Secure Integration
- **หน้าที่หลัก**: พัฒนา **Digital Twin 3 มิติ** และ **UI/Dashboard (Web / Mobile / LINE)** ของห้อง TC2-301 โดยรวมข้อมูลจากกลุ่มที่ 1 และกลุ่มที่ 2 + พัฒนา **Tiny LLM Agent** & **MCP** ที่ปลอดภัย
- **ข้อมูลที่กลุ่ม 3 ต้องใช้**:
  - จากกลุ่มที่ 1: จำนวนคน (Occupancy)
  - จากกลุ่มที่ 2: คุณภาพอากาศ (`CO₂`, `PM2.5`, `Temp`, `RH` + ค่าอื่นจาก Inkbird) และ**สถานะอุปกรณ์** (แอร์, แสงสว่าง, พัดลมเติมอากาศ) รวมถึงการ**สั่งควบคุมอุปกรณ์ (Manual/Auto)** ผ่าน MCP/API
  - ข้อมูลพลังงาน (`Energy / Power`) *(รอยืนยันผู้รับผิดชอบแหล่งข้อมูล)*
- **ผลลัพธ์ / บริการ**: Digital Twin 3D เรียลไทม์, Dashboard บริหารจัดการ, Tiny LLM Agent, MCP Service, ความปลอดภัย (Access Control, Audit Log, `TLS 1.3` + PQC Ready)
- **Tech Stack**: `Unity / Three.js`, `React`, `Python`, `Tiny LLM` (Llama 3.2 / Phi / Qwen), `MCP`, `Docker`, `Cybersecurity + PQC-Ready` (ZT, TLS, KEM)
- **KPI กลุ่มที่ 3**: Digital Twin 3D เรียลไทม์, Latency `≤ 2 วินาที` (แสดงผล/สั่งงาน), Uptime `≥ 99%`, LLM Agent Q&A `≥ 95%`, รองรับขยาย `≥ 3 เท่า`, ลดพลังงานร่วมกับกลุ่ม 1 และ 2 `≥ 15–30%`

---

## จุดเชื่อมต่อข้อมูลกับกลุ่มที่ 2

### 1. กลุ่มที่ 1 → กลุ่มที่ 2 (รับจำนวนคนและเหตุการณ์พื้นที่)
- **สถานะ**: ข้อตกลงเบื้องต้น
- **รูปแบบข้อมูล**: **JSON** (จำนวนคนในห้อง TC2-301)
- **ช่องทางส่ง**: *รอยืนยัน* (เช่น `HTTP POST /api/occupancy`, `MQTT topic`, หรือเรียกผ่าน `MCP Service` ของกลุ่ม 1)
- **ความถี่ในการส่ง**: *รอยืนยัน* (กลุ่ม 1 มีเป้าหมาย Latency `≤ 1 วินาที`)
- **ข้อมูลเพิ่มเติมที่กลุ่ม 1 มี (อาจตกลงรับเพิ่มในอนาคต)**: Occupancy Heatmap, สถานะ Presence (UWB), Occupancy Alert (หนาแน่นเกิน/ไม่มีคนใช้งาน)

#### ร่างโครงสร้าง JSON (ตัวอย่าง รอยืนยันกับกลุ่ม 1)
```json
{
  "room": "TC2-301",
  "ts": "2026-12-29T11:22:00+07:00",
  "occupancy": 12
}
```

### 2. กลุ่มที่ 2 → กลุ่มที่ 1 (ส่งข้อมูลสภาพอากาศและสถานะอุปกรณ์)
- **สถานะ**: ตามแผน System Diagram (*รอยืนยันรายละเอียด*)
- **ช่องทางส่ง**: `MQTT` / `MCP` / Control API

### 3. กลุ่มที่ 2 → กลุ่มที่ 3 (ส่งค่า Inkbird, สถานะอุปกรณ์ และการสั่งควบคุม)
- **สถานะ**: ข้อตกลงเบื้องต้น — ส่งค่าจากเครื่อง **Inkbird IAQM-129-W** ผ่าน **API**
- **ข้อกำหนดด้านเวลาจากกลุ่ม 3**: KPI Latency แสดงผล/สั่งงาน `≤ 2 วินาที` (จึงควรทำ cache/shared poller เพื่อลดภาระ Home Assistant และคุม response time ให้สม่ำเสมอ)
- **Endpoint ที่มีอยู่ปัจจุบันใน `Main.py`**:

#### `GET /api/air-quality`
ดึงค่าสดจาก Home Assistant (Inkbird IAQM-129-W)
```json
{
  "ts": "2026-12-29T11:22:00+07:00",
  "co2_ppm": 620.0,
  "hcho_mgm3": 0.018,
  "humidity": 52.0,
  "pm25_ugm3": 12.0,
  "temp_c": 25.5,
  "tvoc_mgm3": 0.018,
  "aqi_realtime": 17,
  "aqi_avg_1h": 18
}
```
> หมายเหตุ: ค่าตัวเลขในตัวอย่างเป็นเพียงรูปแบบข้อมูล ฟิลด์ที่อาจเป็น `null` ได้หากเซนเซอร์ส่ง `unknown`/`unavailable`

#### `GET /api/air-quality/history?limit=24`
ดึงข้อมูลย้อนหลังจาก PostgreSQL (ตาราง `tc301`, เก็บทุก 5 นาที) — คืนเป็น JSON array ของแถว (`id`, `ts`, `temp_c`, `co2_ppm`, `humidity`, `hcho_mgm3`, `tvoc_mgm3`, `pm25_ugm3`, `aqi_calc`)

#### `WS /ws/air-quality`
ส่ง JSON รูปแบบเดียวกับ `GET /api/air-quality` ทุก ๆ 2 วินาที

---

## รายการที่ต้องตกลงร่วมกันทั้ง 3 กลุ่ม
- [ ] **Infrastructure กลาง**: ใช้ `MQTT Broker` และ `MCP Gateway` ตัวกลางร่วมกันหรือแยกต่อกลุ่ม (รวมถึงรูปแบบ topic / tool naming)
- [ ] **กลุ่ม 1 ↔ กลุ่ม 2**: ยืนยันช่องทางส่ง (`HTTP` / `MQTT` / `MCP`), JSON schema, ความถี่การส่ง และว่าจะส่ง Alert/Heatmap มาด้วยหรือไม่
- [ ] **กลุ่ม 2 ↔ กลุ่ม 3**: ยืนยัน base URL / port, auth (API key / JWT / mTLS), CORS origin, และรอบการดึงข้อมูลเพื่อให้ทัน KPI `≤ 2 วินาที`
- [ ] **กลุ่ม 2 ↔ กลุ่ม 3 (เฟสถัดไป)**: ออกแบบ API / MCP สำหรับ**สถานะอุปกรณ์** และ**สั่งควบคุมอุปกรณ์ (Manual/Auto)** (แอร์, แสงสว่าง, พัดลมเติมอากาศ) พร้อม Access Control & Audit Log
- [ ] **แหล่งข้อมูล `Energy / Power`**: ยืนยันว่ากลุ่ม 2 เป็นผู้วัด/ส่งให้กลุ่ม 3 หรือดึงจากระบบอื่น
- [ ] **ฟิลด์ `PM10`**: ตรวจสอบว่าเครื่อง/HA รองรับและกลุ่ม 3 ต้องการหรือไม่
- [ ] **Security Standard**: ตกลงมาตรฐาน `TLS 1.3` / Zero Trust / PQC-Ready ร่วมกันทั้ง 3 กลุ่ม

---

## Change Log
- **2026-12-28**: บันทึกข้อตกลงเริ่มต้น — กลุ่ม 1 ส่งจำนวนคนเป็น JSON, กลุ่ม 2 ส่งค่าจากเครื่อง Inkbird ให้กลุ่ม 3 ผ่าน API
- **2026-12-29**: เพิ่มขอบเขตงาน, เทคโนโลยี, KPI และจุดเชื่อมต่อจาก System Diagram ของกลุ่มที่ 1 (AI Occupancy & Multi-Sensor Fusion) และกลุ่มที่ 3 (Digital Twin, UI & Secure Integration) พร้อม checklist สิ่งที่ต้องตกลงร่วมกันทั้ง 3 กลุ่ม
