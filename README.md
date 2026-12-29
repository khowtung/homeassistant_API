# IAQM-129W Air Quality API (TC2-301)

FastAPI service สำหรับดึงข้อมูลคุณภาพอากาศจาก `Inkbird IAQM-129-W` ผ่าน Home Assistant, บันทึกลง PostgreSQL ทุก 5 นาที (DB `tc301_g2`, ตาราง `air_quality`) และให้บริการ REST API / WebSocket

## โครงสร้างโฟลเดอร์

```text
homeassistant_API/
├── app/                     # โค้ดหลักของ API & ตัวเก็บข้อมูลลง PostgreSQL
│   ├── __init__.py
│   └── main.py
├── docker/                  # ไฟล์สำหรับสร้าง Docker image & รันบน Server
│   ├── Dockerfile
│   └── docker-compose.yml
├── scripts/                 # สคริปต์เสริมสำหรับทดสอบ Home Assistant
│   └── test_ha.js
├── .env.example             # ตัวอย่างไฟล์ตั้งค่า (คัดลอกเป็น .env ก่อนรัน)
├── .dockerignore
├── .gitignore
├── requirements.txt         # รายการ Python packages
└── README.md
```

## Deploy บน Server ด้วย Docker Compose (รวม PostgreSQL)

```bash
git clone https://github.com/khowtung/homeassistant_API.git
cd homeassistant_API
cp .env.example .env
nano .env
docker compose -f docker/docker-compose.yml --env-file .env up -d --build
```

- PostgreSQL (`db`) และตาราง `air_quality` (กำหนดผ่าน `PG_TABLE`) จะถูกสร้างให้อัตโนมัติตอนเริ่มระบบ
- ดู log การทำงาน:
  ```bash
  docker compose -f docker/docker-compose.yml --env-file .env logs -f api
  ```
- อัปเดตโค้ดครั้งต่อไป:
  ```bash
  git pull
  docker compose -f docker/docker-compose.yml --env-file .env up -d --build
  ```

## รันแบบ Local (ไม่ใช้ Docker)

```powershell
python -m app.main
# หรือ
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## Export ข้อมูลเป็น `.csv` สำหรับเทรนโมเดล

```bash
# Export ทั้งตาราง air_quality (เรียงจากเก่า -> ใหม่)
docker compose -f docker/docker-compose.yml --env-file .env exec -T db \
  psql -U postgres -d tc301_g2 -c "\copy (SELECT * FROM air_quality ORDER BY ts ASC) TO STDOUT WITH CSV HEADER" \
  > air_quality_data.csv
```

## API Endpoints

- `GET /api/air-quality` — ค่าสดล่าสุด (อัปเดตทุก 2 วินาที)
- `GET /api/air-quality/history?limit=24` — ข้อมูลย้อนหลัง (`limit` = `1..1000`, เรียง `ts DESC`)
- `WS /ws/air-quality` — WebSocket ส่งค่าสดทุก 2 วินาที
- `GET /docs` — Swagger UI สำหรับทดสอบ API
