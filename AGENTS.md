# AGENTS.md — RMUTL Group 2: Smart Environment & Device Control

This file is automatically loaded by Antigravity at the start of every new chat in this workspace. Keep it concise; put detailed specs and updates in `docs/`.

## Project Overview
- **Project**: Smart Building TC2-301 Next Generation (RMUTL)
- **Team**: กลุ่มที่ 2 — Smart Environment & Device Control (ระบบตรวจวัดคุณภาพอากาศและควบคุมอุปกรณ์อัจฉริยะ พร้อม Tiny LLM Agent + MCP)
- **User's Current Scope (โฟกัสหลักของผู้ใช้ตอนนี้)**: เก็บข้อมูลจาก `Inkbird IAQM-129-W` → ส่งผ่าน API/WebSocket ให้เว็บนำไปแสดงผล → บันทึกลง PostgreSQL ให้เพื่อนในกลุ่มนำไปเทรนโมเดลต่อ *(ยังไม่เน้นทำส่วนควบคุมอุปกรณ์, MQTT, หรือ Tiny LLM เองในตอนนี้)*
- **Site**: ห้อง TC2-301
- **Core Objectives**:
  1. ตรวจวัดและวิเคราะห์คุณภาพอากาศแบบเรียลไทม์ด้วย `Inkbird IAQM-129-W`
  2. ควบคุมอุปกรณ์อาคาร (แอร์, แสงสว่าง, พัดลมเติมอากาศ) แบบอัตโนมัติและประหยัดพลังงาน
  3. พัฒนา Tiny LLM Agent (On-Premise) และบริการผ่าน MCP ให้กลุ่มอื่นใช้งานข้อมูลสภาพแวดล้อมและสั่งควบคุมได้

## Cross-Group Agreements (Initial)
See full details and draft schemas in [docs/integration.md](docs/integration.md).
- **Group 1 → Group 2**: ส่งข้อมูล**จำนวนคน (occupancy)** มาเป็น **JSON** *(ช่องทางส่ง เช่น HTTP/MQTT และ schema ละเอียดยังรอยืนยัน)*
- **Group 2 → Group 1**: ส่งข้อมูลคุณภาพอากาศและสถานะอุปกรณ์ผ่าน MQTT/MCP *(รายละเอียดรอยืนยัน)*
- **Group 2 → Group 3**: ส่งค่าจากเครื่อง **Inkbird IAQM-129-W** ให้ผ่าน **API** (สำหรับ Dashboard & Digital Twin 3D) — ปัจจุบันมี `GET /api/air-quality`, `GET /api/air-quality/history`, และ `WS /ws/air-quality`

## Tech Stack & Target KPIs
- **Stack**: `Inkbird IAQM-129-W`, Home Assistant, `ESP32` (Modbus/Relay), `Python` (`FastAPI`, `psycopg2`, `APScheduler`), `PostgreSQL`, `MQTT Broker`, `MCP Gateway`, `Tiny LLM` (Llama 3.2 / Phi / Qwen), `Docker`, `TLS` + PQC-Ready
- **KPIs**: Control accuracy `≥ 95%`, Energy saving `≥ 15–30%`, `CO₂ < 1,000 ppm`, `PM2.5 ≤ 25 µg/m³`, Control response `≤ 3 s`, Tiny LLM Q&A accuracy `≥ 95%`

## Current Workspace Files
- `Main.py` — FastAPI server polling Home Assistant (`tc301` table in PostgreSQL, 5-min scheduler, REST API, WebSocket)
- `Node.js` — Legacy test script *(cleaned to read `HA_URL`/`HA_TOKEN` from env; old leaked token still needs revocation in Home Assistant)*
- `.env` / `.env.example` — Local secrets (`HA_URL`, `HA_TOKEN`, `PG_*`) — **never print or commit `.env`**
- `.gitignore` / `requirements.txt` — Git ignore rules and pinned Python dependencies

## Documentation Map
Read these files on demand rather than duplicating them here:
- [docs/architecture.md](docs/architecture.md) — System architecture, sensors, DB schema, KPIs, and scope gap
- [docs/integration.md](docs/integration.md) — Data contracts with Group 1 & Group 3 (update whenever agreements change)
- [docs/progress.md](docs/progress.md) — Current status, known bugs/issues, and next tasks

## Working Rules for AI Agents
- Reply to the user in **Thai** (keep technical identifiers/code in English).
- **Security**: Never print, copy, or hardcode secrets/tokens from `.env` or `Node.js`. Warn before any Git setup if `.gitignore` is missing.
- **Database**: Remember `psycopg2`'s `with conn:` does **not** close connections; use proper closing or pooling when editing DB code.
- **Keeping Context Fresh**: When finishing a feature, fixing a bug, or changing an API/group contract, update `docs/progress.md` (and `docs/integration.md` / `docs/architecture.md` if affected).
