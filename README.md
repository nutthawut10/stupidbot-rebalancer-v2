<p align="center">
  <img src="brand/logo-horizontal.svg" alt="StupidBot Studio — Smart Rebalancing Bot V2" height="68" />
</p>

<h1 align="center">StupidBot Studio — Smart Rebalancing Bot V2</h1>

<p align="center">
  <strong>บอท Smart Rebalancing คริปโตแบบ Open-Source 100% พร้อม Web UI สว่างสะอาดตา, เกราะ EMA 200, Trailing Stop และ Backtest Lab</strong><br/>
  <em>Flagship Open-Source Crypto Smart Rebalancing Bot by <a href="https://www.youtube.com/@nutthawut10">Stupid Bot Channel (@nutthawut10)</a></em>
</p>

<p align="center">
  <a href="https://github.com/nutthawut10/stupidbot-rebalancer-v2/releases/latest"><img src="https://img.shields.io/badge/Download-Windows%20.exe%20(v2.0.0)-2563EB.svg?style=flat-square&logo=windows" alt="Download Windows .exe" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-0B3954.svg?style=flat-square" alt="MIT License" /></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-10B981.svg?style=flat-square" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/FastAPI-Uvicorn-0B3954.svg?style=flat-square" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Paper%20Trading-100%25%20Safe-10B981.svg?style=flat-square" alt="Paper Trading Safe" />
  <a href="https://www.youtube.com/@nutthawut10"><img src="https://img.shields.io/badge/YouTube-@nutthawut10-EF4444.svg?style=flat-square" alt="Stupid Bot YouTube" /></a>
</p>

---

## 🚀 ดาวน์โหลดใช้งานได้ 2 ช่องทาง (2 Ways to Run)

เลือกวิธีที่ถนัดได้เลย — ทั้งแบบ **ดับเบิลคลิก `.exe` ใช้งานได้ทันที** และแบบ **Open-Source เต็มรูปแบบ** สำหรับสาย Dev!

### 📦 ช่องทางที่ 1: สำหรับผู้ใช้ทั่วไป — ไม่ต้องลง Python (1-Click Windows `.exe`)
1. ดาวน์โหลดไฟล์ **`StupidBotStudioV2.exe`** จาก 👉 **[GitHub Releases v2.0.0 (Latest)](https://github.com/nutthawut10/stupidbot-rebalancer-v2/releases/latest)**
2. **ดับเบิลคลิก `StupidBotStudioV2.exe`** ได้ทันที!
3. โปรแกรมจะสตาร์ทเซิร์ฟเวอร์ในเครื่อง (`127.0.0.1:8000`) และเปิดหน้าเว็บ **StupidBot Studio V2** บนเบราว์เซอร์ให้อัตโนมัติ พร้อมบันทึกฐานข้อมูล `data/stupidbot.db` และการตั้งค่า `.env` ไว้ข้างไฟล์ `.exe` (ปิด-เปิดใหม่ข้อมูลไม่หาย!)

> 💡 *หมายเหตุ Windows SmartScreen:* เนื่องจากเป็นไฟล์ `.exe` Open-Source ที่ไม่ได้ซื้อใบรับรองดิจิทัลเชิงพาณิชย์ หาก Windows แจ้งเตือนครั้งแรกสามารถกด **More info → Run anyway** หรือตรวจสอบโค้ดและรันจาก Source Code ด้านล่างได้ 100%

### 💻 ช่องทางที่ 2: สำหรับสาย Dev / นำไปต่อยอด (Full Open-Source)
```bash
git clone https://github.com/nutthawut10/stupidbot-rebalancer-v2.git
cd stupidbot-rebalancer-v2
start.bat
```
- **Windows:** ดับเบิลคลิก `start.bat` (สร้าง `.venv` + ติดตั้งแพ็กเกจ + เปิดหน้าเว็บให้อัตโนมัติ) หรือรันตรงด้วย `python launcher.py` / `uvicorn app.main:app --host 127.0.0.1 --port 8000`
- **macOS / Linux:** `chmod +x start.sh && ./start.sh`
- **Docker:** `docker build -t stupidbot-v2 . && docker run -p 8000:8000 stupidbot-v2`

---

## 🎯 ทำไมต้อง V2? (Why StupidBot Studio V2?)

กลับมาตามสัญญาตั้งแต่วันแรกที่เปิดช่อง **Stupid Bot** — ครั้งนี้ **เปิด Source Code 100% ทุกบรรทัด (MIT License)** ให้สาย Dev ตรวจสอบและต่อยอดได้อิสระ พร้อมแจก **Standalone Windows `.exe` ที่เปิดหน้าเว็บ Web UI สว่างสะอาดตาให้อัตโนมัติ** และ **ไม่ต้องเปิด Notepad แก้ไฟล์ `config.ini`** อีกต่อไป!

- 🌤️ **Clean & Bright Light-Mode Web UI:** หน้าเว็บแดชบอร์ดสว่าง สบายตา อ่านง่าย พร้อม 5 กราฟวิเคราะห์แบบ Interactive (Apache ECharts 5)
- 🛡️ **EMA 200 Defensive Trend Filter:** เกราะป้องกันตลาดขาลง ย้ายพอร์ตเข้า USDT อัตโนมัติเมื่อ BTC หลุดเส้น EMA 200
- 📉 **Trailing Stop & Partial Take-Profit:** ล็อกกำไรบางส่วนเมื่อเหรียญพุ่งแรง และลดความเสี่ยงเมื่อราคาย่อจากจุดสูงสุด
- 🧪 **Backtest Lab & 4-Strategy Benchmark:** เปรียบเทียบ **Buy & Hold** vs **Periodic DCA** vs **StupidBot V2** vs **V2 + EMA 200** บนข้อมูล 180 วัน (Bull / Sideways / Bear) หรือแท่งเทียนจริงจาก Binance
- 💾 **SQLite State Persistence:** ปิด-เปิดโปรแกรมใหม่ พอร์ต ประวัติเทรด และการตั้งค่าไม่หาย
- 🔌 **Safe Exchange Adapters & Alerts:** เริ่มต้นด้วย **Paper Trading Mode (ปลอดภัย 100%)** พร้อมโครงสร้าง Bitkub V3 / Binance Spot (ล็อก `dry_run=True` เป็นค่าเริ่มต้น) และแจ้งเตือน Telegram / Discord / Webhook

---

## ⚡ 60-Second Quickstart (ติดตั้งและรันภายใน 60 วินาที)

### Windows (1-Click Launcher)
```bash
git clone https://github.com/nutthawut10/stupidbot-rebalancer-v2.git
cd stupidbot-rebalancer-v2
start.bat
```
ดับเบิลคลิก `start.bat` ได้เลย! ระบบจะสร้าง `.venv`, ติดตั้งไลบรารีให้อัตโนมัติ และเปิดหน้าเว็บ `http://127.0.0.1:8000` ให้ทันที

### macOS / Linux
```bash
git clone https://github.com/nutthawut10/stupidbot-rebalancer-v2.git
cd stupidbot-rebalancer-v2
chmod +x start.sh && ./start.sh
```

### Docker
```bash
docker build -t stupidbot-v2 .
docker run -p 8000:8000 stupidbot-v2
```

---

## 📸 App Showcase (5 Tabs — Clean & Bright SaaS UI)

| Overview Dashboard (6 KPIs + 5 Charts) | Live Paper Bot Studio |
| :---: | :---: |
| ![Overview Dashboard](docs/screenshots/01_overview_dashboard.png) | ![Live Bot Studio](docs/screenshots/02_live_bot_studio.png) |

| Backtest Lab & Regime Proof | Settings & Alerts (No More `config.ini`!) |
| :---: | :---: |
| ![Backtest Lab](docs/screenshots/03_backtest_lab.png) | ![Settings & Alerts](docs/screenshots/05_settings_alerts.png) |

| Trade Audit Log & Slippage History | About Stupid Bot & Risk Disclaimer |
| :---: | :---: |
| ![Trade Audit](docs/screenshots/04_trade_audit.png) | ![About Modal](docs/screenshots/06_about_modal.png) |

---

## 🏗️ Modular Architecture

```mermaid
flowchart LR
    UI["Clean Bright Web UI\n(5 Tabs + Apache ECharts 5)"] <-->|REST + WebSocket| API["FastAPI Server\n(app/main.py)"]
    API --> ENG["Smart Rebalancer Engine\n(EMA200 + Trailing Stop + Partial TP)"]
    API --> BT["Backtest & Benchmark Engine\n(Buy & Hold vs DCA vs V2)"]
    API --> DB[("SQLite Persistence\ndata/stupidbot.db")]
    API --> NOTIF["Async Notifier\n(Telegram / Discord / Webhook)"]
    ENG --> EX["Exchange Adapters\nPaper (Default) | Bitkub | Binance"]
    BT --> MD["180-Day Multi-Regime Data\n+ Live Binance/Bitkub Feed"]
```

### Project Structure
```text
stupidbot-rebalancer-v2/
├── app/
│   ├── main.py              # FastAPI REST + WebSocket/SSE live runtime
│   ├── database.py          # SQLite persistence + local .env secret manager
│   └── models.py            # Pydantic v2 schemas & validation
├── engine/
│   ├── rebalancer.py        # Smart rebalancing, EMA200 shield, trailing stop, partial TP
│   ├── backtester.py        # 4-strategy benchmark, attribution donut, 7x24 heatmap
│   └── notifier.py          # Async Telegram, Discord & Generic Webhook notifier
├── exchanges/
│   ├── adapters.py          # PaperExchangeAdapter, BitkubAdapter, BinanceAdapter
│   └── market_feed.py       # Public Binance & Bitkub REST prices + offline fallback
├── data/
│   └── market_data.py       # Deterministic 180-day hourly Bull/Sideways/Bear dataset
├── static/
│   ├── index.html           # 5-tab Clean & Bright Light-Mode Web UI
│   ├── styles.css           # Shared design tokens & responsive Bento grid
│   └── app.js               # Interactive controls, WebSocket stream & 5 ECharts
├── brand/                   # Stupid Bot Channel official SVG brand assets
├── tests/
│   └── test_engine_and_api.py
├── launcher.py              # Standalone Windows .exe & auto-browser launcher
├── start.bat / start.sh     # 1-click source launchers
└── Dockerfile
```

---

## 🧪 Running Automated Tests

```bash
python -m pytest -v
```

---

## ⚠️ คำเตือนด้านความเสี่ยง (Risk Disclaimer)

> **บอทเพื่อการศึกษาและการทดสอบกลยุทธ์ — เริ่มต้นในโหมด Paper Trading ปลอดภัย 100%**
>
> ซอฟต์แวร์นี้พัฒนาขึ้นเพื่อการศึกษา การทดสอบกลยุทธ์เชิงปริมาณ และเป็นตัวอย่างโค้ด Open-Source เท่านั้น **ไม่ใช่คำแนะนำในการลงทุน** การซื้อขายคริปโทเคอร์เรนซีมีความเสี่ยงสูงและอาจสูญเสียเงินลงทุนได้ โปรดทดสอบในโหมด Paper Trading จนเข้าใจการทำงาน ค่าธรรมเนียม และความเสี่ยงทั้งหมดก่อนเสมอ — *"จำไว้ว่ามันคือ 'บอทโง่' ที่แค่มีวินัยและขยันเฝ้าให้ 24 ชม.!"*

---

<p align="center">
  Made with 💙 for <strong>เพื่อนๆ สายเลือด Crypto</strong> by <a href="https://www.youtube.com/@nutthawut10"><strong>Stupid Bot Channel (@nutthawut10)</strong></a> — <em>To The Moon! 🚀</em>
</p>
