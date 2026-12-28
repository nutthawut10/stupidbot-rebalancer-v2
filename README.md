<p align="center">
  <img src="brand/stupidbot-logo.svg" alt="StupidBot Studio V2" height="52" />
</p>

<h1 align="center">StupidBot Studio v2.1.0</h1>

<p align="center">
  บอท Smart Rebalancing คริปโตแบบ Open-Source (MIT) พร้อมเกราะ EMA 200, Trailing Stop, Backtest Lab 8 กราฟพร้อม Data Labels, Portable <code>.zip</code> และไฟล์เดี่ยว <code>.exe</code><br/>
  <em>Open-Source Crypto Smart Rebalancing Bot, EMA 200 Bear Shield &amp; Backtest Lab by <a href="https://www.youtube.com/@nutthawut10">Stupid Bot (@nutthawut10)</a></em>
</p>

<p align="center">
  <a href="https://github.com/nutthawut10/stupidbot-rebalancer-v2/releases/latest">Download v2.1.0 (Portable .zip / .exe)</a> &nbsp;·&nbsp;
  <a href="https://youtu.be/ics0huYRi0o">YouTube Tutorial</a> &nbsp;·&nbsp;
  <a href="https://youtube.com/shorts/mxcO66QVoGk">60s Shorts</a> &nbsp;·&nbsp;
  <a href="#windows-smartscreen--security-transparency">SmartScreen &amp; Security</a> &nbsp;·&nbsp;
  <a href="#คู่มือภาษาไทย-thai-guide">ภาษาไทย</a> &nbsp;·&nbsp;
  <a href="#english-guide">English</a> &nbsp;·&nbsp;
  <a href="LICENSE">MIT License</a>
</p>

<p align="center">
  <a href="https://youtu.be/ics0huYRi0o" title="Watch StupidBot Studio V2 Tutorial on YouTube">
    <img src="docs/assets/youtube_cover.png" alt="StupidBot Studio V2 YouTube Tutorial" width="780" />
  </a>
</p>

---

## คู่มือภาษาไทย (Thai Guide)

**StupidBot Studio v2.1.0** เป็นบอทปรับสมดุลพอร์ตคริปโต (Smart Rebalancing) ที่เปิดซอร์สโค้ดทั้งหมด 100% ภายใต้สัญญาอนุญาต MIT จากช่อง **Stupid Bot (@nutthawut10)** รองรับทั้งแพ็กเกจ **Windows Portable `.zip`**, ไฟล์เดี่ยว **Windows `.exe`** และการรันจาก Python Source Code โดยเริ่มต้นในโหมด **Paper Trading** และผูกพอร์ตเฉพาะ **`127.0.0.1`** เป็นค่าเริ่มต้น (ไม่ต้องแก้ไฟล์ `config.ini` ไม่ขอเปิด Windows Firewall และไม่ต้องใส่ API Key)

### มีอะไรใหม่ใน v2.1.0 (Production Class Upgrade)

- **Data Labels ครบทุกกราฟ (8 กราฟ ECharts):** แสดงค่าตัวเลขตรงบนกราฟโดยไม่ต้องเอาเมาส์ชี้ — `endLabel` + `Peak` / `Max DD` + เส้น `Initial Capital` บนกราฟ Equity, ป้ายชื่อ + มูลค่า USD + `%` บน Pie/Donut, ตัวเลขในช่อง Heatmap 7×24 พร้อมสีตัวอักษรคอนทราสต์อัตโนมัติ และป้าย `%` บน/ล่างแท่งกราฟเปรียบเทียบทุกชุด
- **ฟอนต์ Prompt ครบทุกน้ำหนัก (400–900) แบบ Offline:** ฝังฟอนต์ `Prompt` ครบ 6 น้ำหนักและ Apache ECharts 5 ในเครื่อง ไม่ต้องพึ่ง CDN ภายนอก และรองรับหน้าจอ `1920×1080`, `1366×768`, `390×844` โดยไม่มี Horizontal Overflow
- **เสริมความปลอดภัยระดับ Production:** ผูกเซิร์ฟเวอร์เฉพาะ `127.0.0.1`, ป้องกัน CSV Formula Injection (`= + - @`), ตรวจสอบ Allowlist ของ Symbol/Side/Timeframe, ปฏิเสธ `NaN`/`Infinity` ด้วย HTTP 422 สะอาด, ล้างคีย์ลับออกจากข้อความผิดพลาดทุกจุด และล็อก Cache แบบ Thread-Safe
- **แพ็กเกจ Windows 10/11 คู่ขนาน (Portable `.zip` + Onefile `.exe`):** บิลด์แบบ `--noupx` พร้อม `app.manifest` (`asInvoker` ไม่ถาม UAC Admin), PE `version_info.txt`, โหลด `certifi` SSL CA Bundle อัตโนมัติ และไฟล์ตรวจสอบ `SHA256SUMS.txt`

### หลักการทำงาน: Auto-Rebalance และ Shannon's Demon

แนวคิดหลักมาจาก **Modern Portfolio Theory** (Harry Markowitz, 1952) และ **Shannon's Demon** (Claude Shannon, 1960s): เมื่อถือสินทรัพย์ผันผวนควบคู่กับเงินสด (USDT) แล้วปรับสมดุลกลับสู่สัดส่วนเดิมเมื่อราคาเหวี่ยง ระบบจะทยอยซื้อตอนราคาย่อและทยอยขายตอนราคาขึ้นโดยอัตโนมัติ

ตัวอย่างพอร์ต `100,000 บาท` (สัดส่วน `50% BTC / 50% USDT`):

| จังหวะตลาด | ราคา BTC | การปรับสมดุล (Rebalance -> 50:50) | มูลค่าพอร์ตรวม |
| :--- | :---: | :--- | :---: |
| 1. เริ่มต้น | `100` | BTC `50,000` + USDT `50,000` | `100,000 บาท` |
| 2. ย่อตัว `-50%` | `50` | ซื้อ BTC เพิ่ม `12,500` -> `37,500 / 37,500` | `75,000 บาท` |
| 3. กลับมาราคาเดิม `0%` | `100` | ขาย BTC ทำกำไรกลับสู่ `50:50` | `112,500 บาท` |
| สวิงปกติ `±20% -> 0%` | `100 -> 80 -> 100` | เก็บส่วนต่าง `+1.25%` ต่อรอบ (10 รอบทบต้น `+13.23%`) | `101,250 บาท` |

ใน **StupidBot V2** เพิ่มตัวกรองลดความเสี่ยง 4 ชั้น ได้แก่ **Threshold Drift (`3.0%`)**, **EMA 200 Trend Filter** (ย้ายไปถือ USDT `65%` เมื่อ BTC ต่ำกว่า EMA 200 พร้อม Hysteresis Band กันสัญญาณหลอก), **Trailing Stop**, และ **Partial Take-Profit** พร้อม Cooldown กันการซื้อกลับซ้ำทันที

<p align="center">
  <img src="docs/assets/shannon_scale_hero.png" alt="Shannon's Demon 50:50 Rebalancing" width="720" />
</p>

```mermaid
flowchart LR
    MF["Market Feed\n(Binance / Bitkub Public API\n+ 180D Multi-Regime Dataset)"] --> ENG["Rebalance Engine\nThreshold Drift + EMA 200\nTrailing Stop + Partial TP"]
    ENG --> EX["Exchange Adapter\nPaper Default | Bitkub V3\nBinance Spot (Dry-Run Locked)"]
    EX --> DB[("SQLite & Alerts\ndata/stupidbot.db\nTelegram / Discord / Webhook")]
    DB --> UI["Web Dashboard\nFastAPI + WebSocket\n5 Tabs · 5 ECharts"]
    UI -.->|Live Controls & Config| ENG
```

### ผลทดสอบย้อนหลัง 180 วัน (4,320 แท่งรายชั่วโมง)

ทดสอบบนชุดข้อมูลแบบ Deterministic ครบทั้ง 3 สภาวะตลาด (Bull 60 วัน + Sideways 60 วัน + Bear & Recovery 60 วัน) ทุนเริ่มต้น `$10,000`, Fee `0.10%`, Slippage `0.05%`, สัดส่วน `40% BTC / 25% ETH / 15% SOL / 20% USDT`, Threshold `3.0%`:

| กลยุทธ์ | มูลค่าสุดท้าย | ผลตอบแทนรวม | Alpha vs B&H | Max Drawdown | Sharpe Ratio | รีบาลานซ์ / ค่าฟี |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Buy & Hold** | `$11,607.23` | `+16.07%` | — | `-56.57%` | `0.84` | `0` / `$0.00` |
| **Periodic DCA** (รายสัปดาห์) | `$9,081.14` | `-9.19%` | `-25.26%` | `-41.72%` | `-0.53` | `0` / `$0.00` |
| **StupidBot V2** (Smart Rebalance) | `$12,456.00` | `+24.56%` | `+8.49%` | `-50.08%` | `1.19` | `126` / `$276.28` |
| **StupidBot V2 + EMA 200** | **`$12,992.51`** | **`+29.93%`** | **`+13.86%`** | **`-40.31%`** *(ลดลง `+16.26%`)* | **`1.68`** | `115` / `$310.29` |

สามารถทดสอบปรับพารามิเตอร์หรือดึงแท่งเทียนจริง 500 ชั่วโมงล่าสุดจาก Binance ได้ทันทีในแท็บ **Backtest**

### วิธีติดตั้งและใช้งาน (v2.1.0)

**1. แพ็กเกจ Portable `.zip` (แนะนำที่สุดสำหรับ Windows 10/11!)**
1. ดาวน์โหลด `StupidBot_Rebalancer_v2.1.0_Portable_Win64.zip` จาก [GitHub Releases v2.1.0](https://github.com/nutthawut10/stupidbot-rebalancer-v2/releases/latest)
2. แตกไฟล์ ZIP ทั้งหมดลงโฟลเดอร์ที่เขียนไฟล์ได้ (เช่น `D:\StupidBot`) แล้วดับเบิลคลิก `StupidBot_Rebalancer_v2.1.0.exe`
3. ไม่มีการแตกไฟล์ชั่วคราวลง `%TEMP%` จึงเปิดทำงานไวที่สุดและลดการแจ้งเตือน False Positive จาก Antivirus ได้ดีที่สุด

**2. ไฟล์เดี่ยว Windows `.exe` (ไม่ต้องติดตั้ง Python)**
1. ดาวน์โหลด `StupidBot_Rebalancer_v2.1.0.exe` จาก [GitHub Releases v2.1.0](https://github.com/nutthawut10/stupidbot-rebalancer-v2/releases/latest)
2. ดับเบิลคลิกเพื่อรัน โปรแกรมจะผูกเฉพาะ `http://127.0.0.1:8000` และเปิดเบราว์เซอร์อัตโนมัติเมื่อ `/api/health` พร้อม (หากพอร์ต 8000 ไม่ว่างจะสลับพอร์ต `8001–8010` ให้อัตโนมัติ)
3. ฐานข้อมูล `data/stupidbot.db` และไฟล์ตั้งค่า `.env` จะถูกบันทึกไว้ในโฟลเดอร์เดียวกับไฟล์ `.exe`

**3. รันจาก Python Source Code หรือ Docker**
```bash
git clone https://github.com/nutthawut10/stupidbot-rebalancer-v2.git
cd stupidbot-rebalancer-v2

# Windows (สร้าง .venv, ติดตั้งแพ็กเกจ และรัน launcher.py อัตโนมัติ)
start.bat

# macOS / Linux
chmod +x start.sh && ./start.sh

# รันตรงผ่าน Launcher (127.0.0.1 เท่านั้น)
pip install -r requirements.txt
python launcher.py

# หรือสร้างไฟล์ .exe + Portable .zip ด้วยตัวเอง (บันทึกลง D:\stupidbot-render\exe_build\rebalancer_v2\)
python build_exe.py

# Docker
docker build -t stupidbot-v2 .
docker run -p 8000:8000 stupidbot-v2
```

---

## Windows SmartScreen & Security Transparency

> **ความโปร่งใสด้านความปลอดภัยสำหรับผู้ใช้ Windows 10/11 (TH + EN)**

### ภาษาไทย
- **ทำไม Windows SmartScreen ถึงอาจแสดงหน้าต่างสีน้ำเงิน "Windows protected your PC"?**
  ไฟล์ `StupidBot_Rebalancer_v2.1.0.exe` เป็นซอฟต์แวร์ **Open-Source 100% (MIT)** ที่แจกฟรีและ **ไม่ได้ซื้อใบรับรอง EV Code Signing เชิงพาณิชย์** (ซึ่งมีค่าใช้จ่ายรายปีสูง) ระบบ SmartScreen ของ Windows จึงแสดงคำเตือนตามปกติสำหรับไฟล์ `.exe` ที่เพิ่งเผยแพร่ใหม่
- **วิธีเปิดใช้งานใน 2 ขั้นตอน (หากมั่นใจและตรวจสอบแฮชแล้ว):**
  1. คลิกปุ่ม **More info** (*ข้อมูลเพิ่มเติม*)
  2. คลิกปุ่ม **Run anyway** (*เรียกใช้ต่อไป*)
- **วิธีตรวจสอบความถูกต้องด้วย SHA-256 (เทียบกับ `SHA256SUMS.txt` บน GitHub Releases):**
  ```powershell
  Get-FileHash .\StupidBot_Rebalancer_v2.1.0_Portable_Win64.zip -Algorithm SHA256
  Get-FileHash .\StupidBot_Rebalancer_v2.1.0.exe -Algorithm SHA256
  ```
- **ตัวเลือกที่แนะนำเพื่อความสบายใจสูงสุด:**
  - ใช้ชุด **Portable `.zip`** (`StupidBot_Rebalancer_v2.1.0_Portable_Win64.zip`) — บิลด์ด้วย `--noupx` และไม่แตกไฟล์ลง `%TEMP%` จึงเปิดไวและลด False Positive ของ Defender ได้ดีที่สุด
  - หรือรันจากซอร์สโค้ด Python โดยตรงผ่าน **`start.bat`** (สามารถตรวจสอบโค้ดทุกบรรทัดก่อนรันได้ 100%)
- **การรับประกันพฤติกรรมระบบ:** โปรแกรมใช้ Manifest ระดับ `asInvoker` (ไม่ขอสิทธิ์ Administrator / UAC), ผูกเซิร์ฟเวอร์เฉพาะ **`127.0.0.1`** (ไม่ขอเปิด Windows Defender Firewall และไม่เปิดพอร์ตออกเครือข่ายภายนอก), และเริ่มต้นในโหมด **Paper Trading + Strict Dry-Run Lock** เสมอ

### English
- **Why does Windows SmartScreen show "Windows protected your PC"?**
  `StupidBot_Rebalancer_v2.1.0.exe` is a 100% free, open-source (MIT) release without a paid commercial EV Code Signing certificate. Windows SmartScreen displays this standard warning for newly published unsigned executables.
- **2-Step Launch (after verifying the download):**
  1. Click **More info**
  2. Click **Run anyway**
- **Verify Integrity via SHA-256 (compare with `SHA256SUMS.txt` on GitHub Releases):**
  ```powershell
  Get-FileHash .\StupidBot_Rebalancer_v2.1.0_Portable_Win64.zip -Algorithm SHA256
  Get-FileHash .\StupidBot_Rebalancer_v2.1.0.exe -Algorithm SHA256
  ```
- **Recommended Alternatives:**
  - **Portable `.zip`** (`StupidBot_Rebalancer_v2.1.0_Portable_Win64.zip`): built with `--noupx`, zero `%TEMP%` self-extraction, fastest startup, and lowest Windows Defender false-positive rate.
  - **Run from Source (`start.bat` / `./start.sh`):** inspect 100% of the Python/JS source code locally and launch directly with Python.
- **Runtime Guarantees:** Runs strictly as `asInvoker` (zero UAC admin prompts), binds strictly to **`127.0.0.1`** (zero Windows Firewall prompts, zero inbound network exposure), and boots in **Paper Trading + Dry-Run Lock ON** by default.

---

## หน้าจอใช้งานจริง (Application Tour)

### 1. ภาพรวมพอร์ต (Overview Dashboard)
![Overview Dashboard](docs/screenshots/01_overview_dashboard.png)
แถบราคาสด, ปุ่มสลับสภาวะตลาด (`180 วัน / Bull / Sideways / Bear`), การ์ด KPI 6 ช่อง และกราฟ Interactive 5 ตัว (Equity & Drawdown, Current vs. Target Pie, Profit Attribution Donut, 7x24 Volatility Heatmap, 3-Regime Benchmark)

### 2. บอทจำลองสด (Live Paper Bot Studio)
![Live Paper Bot Studio](docs/screenshots/02_live_bot_studio.png)
ควบคุมบอทจำลองที่ความเร็ว `1x / 10x / 60x` หรือกดข้าม `+12 ชม.` ปรับสัดส่วน Auto-100% พร้อมสวิตช์เปิด-ปิด `EMA 200`, `Trailing Stop` และ `Partial Take-Profit`

### 3. ห้องทดสอบกลยุทธ์ (Backtest Lab)
![Backtest Lab](docs/screenshots/03_backtest_lab.png)
เปรียบเทียบ 4 กลยุทธ์บนชุดข้อมูลเดียวกัน รองรับทั้งชุดข้อมูล 180 วันและแท่งเทียนจริง 500 ชม. จาก Binance พร้อมกราฟผลตอบแทนรายเดือน

### 4. ประวัติการเทรดและส่งออก CSV (Trade Audit)
![Trade Audit Log](docs/screenshots/04_trade_audit.png)
บันทึกทุกคำสั่งซื้อ-ขายลง SQLite ค้นหา กรองตามเหรียญหรือฝั่งซื้อ-ขาย และส่งออกเป็นไฟล์ CSV ได้ในคลิกเดียว

### 5. ตั้งค่าและการแจ้งเตือน (Settings & Alerts)
![Settings & Alerts](docs/screenshots/05_settings_alerts.png)
สลับโหมด `Paper Trading`, `Bitkub V3 (Dry-Run)` และ `Binance Spot (Dry-Run)` ผ่านหน้าเว็บ คีย์ลับเก็บไว้ใน `.env` ในเครื่องเท่านั้น พร้อมพรีวิวการแจ้งเตือน Telegram, Discord และ JSON Webhook

### 6. ข้อมูลโปรเจกต์และคำเตือนความเสี่ยง (About)
![About Modal](docs/screenshots/06_about_modal.png)

---

### ความปลอดภัยและการตั้งค่า API / แจ้งเตือน

- ระบบเริ่มต้นในโหมด **Paper Trading** และเปิด **Strict Dry-Run Safety Lock** เสมอเป็นค่าเริ่มต้น
- หากเชื่อมต่อ Bitkub V3 หรือ Binance Spot ให้เปิดเฉพาะสิทธิ์ **Spot Read / Spot Trade** และตั้ง IP Whitelist — **ห้ามเปิดสิทธิ์ถอนเงิน (Withdraw) เด็ดขาด**
- ไฟล์ `.env` และฐานข้อมูล `data/*.db` ถูกกันไว้ใน `.gitignore` ไม่ถูกอัปโหลดขึ้น Git

### โครงสร้างโปรเจกต์และการรัน Tests

```text
stupidbot-rebalancer-v2/
├── app/              # FastAPI REST + WebSocket/SSE, SQLite persistence, Pydantic schemas (v2.1.0)
├── engine/           # Rebalancer math, EMA 200 shield, thread-safe Backtester, Async Notifier
├── exchanges/        # Paper / Bitkub V3 / Binance Spot adapters (allowlist-validated) & price feed
├── data/             # Deterministic 180-day hourly multi-regime market dataset
├── static/           # Swiss-Modern Web UI + bundled Prompt 400–900 TTFs & Apache ECharts 5
├── brand/            # Stupid Bot SVG/PNG/ICO logo assets
├── tests/            # 25 automated unit, security, packaging & FastAPI integration tests
├── launcher.py       # Strict 127.0.0.1 launcher with certifi SSL & auto-browser readiness
├── build_exe.py      # Dual-format --noupx packager (Onefile .exe + Portable Win64 .zip)
├── app.manifest      # Official Windows 10/11 DPI-aware asInvoker manifest
└── version_info.txt  # Windows PE VERSIONINFO metadata (2.1.0.0)
```

รันชุดทดสอบอัตโนมัติ (25 tests):
```bash
python -m pytest -v
```

### ช่องทางติดตาม

- YouTube Channel: [Stupid Bot (@nutthawut10)](https://www.youtube.com/@nutthawut10)
- Full Tutorial (16:9): https://youtu.be/ics0huYRi0o
- 60s Summary (Shorts): https://youtube.com/shorts/mxcO66QVoGk
- LINE OpenChat: [Stupid Bot Community](https://line.me/ti/g2/4JhATdUsG6FHNC_R2avBMw?utm_source=invitation&utm_medium=link_copy&utm_campaign=default)
- Facebook: [Que Nutthawut](https://www.facebook.com/QueNutthawut/)
- Issues & Feature Requests: [GitHub Issues](https://github.com/nutthawut10/stupidbot-rebalancer-v2/issues)

---

## English Guide

**StupidBot Studio v2.1.0** is a 100% open-source (MIT) crypto smart rebalancing bot and multi-chart backtest lab by **[Stupid Bot (@nutthawut10)](https://www.youtube.com/@nutthawut10)**. It ships as a **Portable Win64 `.zip`** (zero `%TEMP%` extraction), a standalone 1-click **Windows `.exe`**, and modular Python/FastAPI source code, with offline-bundled Prompt (`400–900`) fonts, full data labels across all 8 ECharts visualizations, strict `127.0.0.1` binding, and Paper Trading enabled by default.

### Core Capabilities

- **Smart Threshold Rebalancing:** Auto-normalizing multi-asset weights (`BTC / ETH / SOL / USDT`) with configurable drift threshold, fee, and slippage modeling.
- **Bear-Market & Profit Shields:** EMA 200 defensive shift to USDT (with hysteresis band), Trailing Stop, and Partial Take-Profit with anti-whipsaw cooldown.
- **180-Day & Live Binance Backtest Lab:** Compare Buy & Hold, Periodic DCA, StupidBot V2, and V2 + EMA 200 across 4,320 deterministic hourly bars or 500 live Binance candles.
- **SQLite Audit Trail & CSV Export:** Persistent portfolio state across restarts, exact trade summaries, search/filter, and 1-click CSV export.
- **Local Web Settings & Alerts:** Manage Bitkub V3 / Binance Spot dry-run locks and Telegram, Discord, or generic JSON webhook notifications without editing `config.ini`; secrets stay in your local `.env`.

### 180-Day Benchmark Summary (4,320 Hourly Bars)

Dataset: 60D Bull + 60D Sideways + 60D Bear & Recovery | Capital: `$10,000` | Fee: `0.10%` | Slippage: `0.05%` | Weights: `40/25/15/20` | Threshold: `3.0%`

| Strategy | Final Equity | Total Return | Alpha vs B&H | Max Drawdown | Sharpe | Rebalances / Fees |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Buy & Hold** | `$11,607.23` | `+16.07%` | — | `-56.57%` | `0.84` | `0` / `$0.00` |
| **Periodic DCA** (Weekly) | `$9,081.14` | `-9.19%` | `-25.26%` | `-41.72%` | `-0.53` | `0` / `$0.00` |
| **StupidBot V2** | `$12,456.00` | `+24.56%` | `+8.49%` | `-50.08%` | `1.19` | `126` / `$276.28` |
| **StupidBot V2 + EMA 200** | **`$12,992.51`** | **`+29.93%`** | **`+13.86%`** | **`-40.31%`** *(saved `+16.26%`)* | **`1.68`** | `115` / `$310.29` |

### Quickstart (v2.1.0)

- **Portable Win64 `.zip` (Recommended):** Download `StupidBot_Rebalancer_v2.1.0_Portable_Win64.zip` from [GitHub Releases](https://github.com/nutthawut10/stupidbot-rebalancer-v2/releases/latest), extract to a writable folder, and run `StupidBot_Rebalancer_v2.1.0.exe`.
- **Single-File Windows `.exe`:** Download `StupidBot_Rebalancer_v2.1.0.exe` from [GitHub Releases](https://github.com/nutthawut10/stupidbot-rebalancer-v2/releases/latest) and double-click to launch `http://127.0.0.1:8000`.
- **Source:** Run `start.bat` (Windows), `./start.sh` (macOS/Linux), or `pip install -r requirements.txt && python launcher.py`.
- **Tests:** Run `python -m pytest -v` (25 unit, security, packaging, and API integration tests).

### Risk Disclaimer

This software is intended strictly for educational use, quantitative strategy testing, and open-source learning. It is **not financial advice**. Historical backtests do not guarantee future performance. Always test in Paper Trading mode and never enable API withdrawal permissions.

---

<p align="center">
  Stupid Bot (@nutthawut10) · MIT License
</p>
