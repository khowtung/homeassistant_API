// Legacy test script — ใช้ environment variables แทนการ hardcode token
// ตัวอย่างการรัน (PowerShell):
//   $env:HA_URL="http://10.2.7.245:8123"; $env:HA_TOKEN="<your_token>"; node scripts/test_ha.js

const HA_URL = (process.env.HA_URL || 'http://10.2.7.245:8123').replace(/\/+$/, '');
const TOKEN = process.env.HA_TOKEN;
const ENTITY_ID = process.env.HA_ENTITY_ID || 'sensor.tc2_301_iaqm_129_w_f3_carbon_dioxide';

if (!TOKEN) {
  console.error('Missing HA_TOKEN environment variable');
  process.exit(1);
}

async function getInkbirdData() {
  try {
    const response = await fetch(`${HA_URL}/api/states/${ENTITY_ID}`, {
      headers: {
        Authorization: `Bearer ${TOKEN}`,
        'Content-Type': 'application/json',
      },
    });

    if (!response.ok) {
      throw new Error(`HTTP ${response.status} ${response.statusText}`);
    }

    const data = await response.json();
    const unit = data.attributes?.unit_of_measurement ?? '';
    console.log(`ค่าปัจจุบัน: ${data.state} ${unit}`.trim());
  } catch (err) {
    console.error('Error fetching Home Assistant data:', err.message);
    process.exit(1);
  }
}

getInkbirdData();
