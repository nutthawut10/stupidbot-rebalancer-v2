<p align="center">
  <img src="brand/logo-horizontal.svg" alt="StupidBot Studio — Smart Rebalancing Bot V2" height="72" />
</p>

<h1 align="center">StupidBot Studio — Smart Rebalancing Bot V2</h1>

<p align="center">
  <strong>บอท Smart Rebalancing คริปโต Open-Source 100% พร้อมเกราะ EMA 200, Trailing Stop, Backtest Lab 5 กราฟ และไฟล์ <code>.exe</code> คลิกเดียวใช้งานได้เลย</strong><br/>
  <em>100% Open-Source Crypto Smart Rebalancing Bot, EMA 200 Bear Shield &amp; Clean-Bright Multi-Chart Backtest Lab by <a href="https://www.youtube.com/@nutthawut10"><strong>Stupid Bot Channel (@nutthawut10)</strong></a></em>
</p>

<p align="center">
  <a href="https://github.com/nutthawut10/stupidbot-rebalancer-v2/releases/latest"><img src="https://img.shields.io/badge/Release-v2.0.0%20(.exe)-2563EB.svg?style=for-the-badge&logo=windows" alt="Release v2.0.0 (.exe)" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-0B3954.svg?style=for-the-badge" alt="License MIT" /></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-10B981.svg?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/FastAPI-Uvicorn-009688.svg?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Apache%20ECharts-5-F43F5E.svg?style=for-the-badge&logo=apacheecharts&logoColor=white" alt="Apache ECharts 5" />
  <a href="https://youtu.be/ics0huYRi0o"><img src="https://img.shields.io/badge/YouTube-Tutorial-EF4444.svg?style=for-the-badge&logo=youtube&logoColor=white" alt="YouTube Tutorial" /></a>
</p>

<p align="center">
  <a href="#-คู่มือภาษาไทย-thai-guide"><strong>🇹🇭 คู่มือภาษาไทย</strong></a> &nbsp;·&nbsp;
  <a href="#-english-guide"><strong>🇬🇧 English Guide</strong></a> &nbsp;·&nbsp;
  <a href="https://github.com/nutthawut10/stupidbot-rebalancer-v2/releases/latest"><strong>⬇️ Download .exe</strong></a> &nbsp;·&nbsp;
  <a href="#-พาทัวร์หน้าจอจริงครบทุกหน้า-multi-screen-tour"><strong>📸 Screenshots Tour</strong></a> &nbsp;·&nbsp;
  <a href="https://youtu.be/ics0huYRi0o"><strong>🎬 Watch Tutorial</strong></a>
</p>

<p align="center">
  <a href="https://youtu.be/ics0huYRi0o" title="Watch Full StupidBot Studio V2 Documentary & Tutorial on YouTube">
    <img src="docs/assets/youtube_cover.png" alt="Watch StupidBot Studio V2 Full Tutorial on YouTube" width="820" />
  </a>
</p>

<p align="center">
  ▶️ <strong>ดูคลิปเต็ม 12 นาที (เจาะทฤษฎี Shannon's Demon + พาใช้แอปจริง):</strong> <a href="https://youtu.be/ics0huYRi0o">https://youtu.be/ics0huYRi0o</a><br/>
  ⚡ <strong>สรุปสั้น 60 วินาที (YouTube Shorts):</strong> <a href="https://youtube.com/shorts/mxcO66QVoGk">https://youtube.com/shorts/mxcO66QVoGk</a>
</p>

---

## 🇹🇭 คู่มือภาษาไทย (Thai Guide)

ยินดีต้อนรับ **เพื่อนๆ สายเลือด Crypto** และ **ชาวกลุ่มหนูทดลอง** กลับมาตามสัญญาตั้งแต่วันแรกที่เปิดช่อง **Stupid Bot (@nutthawut10)**!  
**StupidBot Studio V2** เปิด **Source Code 100% (MIT License)** ให้ตรวจสอบและต่อยอดได้ทุกบรรทัด พร้อมแจก **Standalone Windows `.exe`** ที่ดับเบิลคลิกเปิดหน้าเว็บ **Clean & Bright Web UI** ใช้งานได้ทันที — **ไม่ต้องเปิด Notepad แก้ไฟล์ `config.ini`** และ **เริ่มต้นในโหมด Paper Trading ปลอดภัย 100%**

---

### 🧠 ที่มาและหลักการทำงาน: Auto-Rebalance & Claude Shannon's Demon

รู้ไหมครับว่า... **ต่อให้ราคาคริปโตวิ่งขึ้นๆ ลงๆ ทั้งปีแล้วกลับมาปิดที่ราคาเดิม `0%` พอร์ตของคุณก็ยังโตเป็นกำไรได้จริง!**

แนวคิดนี้มีรากฐานจากงานวิจัยระดับตำนาน 2 ชิ้น:
1. **Modern Portfolio Theory (Harry Markowitz, 1952 — รางวัลโนเบลเศรษฐศาสตร์):** การจัดสัดส่วนสินทรัพย์เสี่ยงควบคู่เงินสดช่วยลดความผันผวนของพอร์ตและเพิ่มผลตอบแทนต่อความเสี่ยง (Sharpe Ratio)
2. **Shannon's Demon (Claude Shannon, MIT ทศวรรษ 1960s):** บิดาแห่งทฤษฎีสารสนเทศพิสูจน์ทางคณิตศาสตร์ว่า หากถือพอร์ตแบบ **50% สินทรัพย์ผันผวน + 50% เงินสด (USDT)** แล้วคอยปรับสมดุล (**Rebalance**) ให้กลับมา `50:50` ทุกครั้งที่ราคาเหวี่ยง เราสามารถ *"เก็บเกี่ยวความผันผวน"* ให้กลายเป็นกำไรทบต้นได้ แม้ราคาสุดท้ายจะอยู่ที่เดิม `0%`

<p align="center">
  <img src="docs/assets/shannon_scale_hero.png" alt="Claude Shannon's Demon — 50:50 Portfolio Rebalancing Scale" width="760" />
</p>

#### 📐 พิสูจน์ตัวเลขทีละขั้น (ตลาด `0%` → กำไร `+13.23%/ปี`!)

สมมติเริ่มลงทุน **`100,000 บาท`** แบ่งเป็น **BTC `50,000 บาท`** + **USDT `50,000 บาท`** (สัดส่วน `50:50`):

| จังหวะตลาด | ราคา BTC | มูลค่าพอร์ตก่อนปรับ | การกระทำของบอท (Rebalance → 50:50) | มูลค่าพอร์ตรวม |
| :--- | :---: | :--- | :--- | :---: |
| **1. เริ่มต้น** | `100` | BTC `50,000` + USDT `50,000` | ตั้งสัดส่วนตั้งต้น `50:50` | **`100,000 บาท`** |
| **2. ราคาร่วง `-50%`** | `50` | BTC `25,000` + USDT `50,000` = `75,000` | 🟢 **ช้อนซื้อถูกอัตโนมัติ** `12,500 บาท` → BTC `37,500` + USDT `37,500` | `75,000 บาท` |
| **3. ราคาเด้งกลับ `0%`** | `100` | BTC โต `2 เท่า` = `75,000` + USDT `37,500` | 🔴 **แบ่งขายแพงทำกำไร** → พอร์ตกลับมาสมดุล `50:50` | **`112,500 บาท`** *(รอบเหวี่ยงแรง)* |
| **กรณีสวิงปกติ (`±20%` → กลับ `0%`)** | `100 → 80 → 100` | BTC ร่วงแล้วเด้งกลับที่เดิม `0%` | ช้อนซื้อตอน `-20%` แล้วขายทำกำไรเมื่อเด้งกลับ `0%` | **`101,250 บาท` (`+1.25%/รอบ`)** |

> 💡 **พลังดอกเบี้ยทบต้น:** เพียงแค่ตลาดสวิงไซด์เวย์ `±20%` แล้วกลับมาที่เดิม `0%` แค่ **10 รอบต่อปี** เงิน `100,000 บาท` จะทบต้นเป็น **`113,227 บาท` (`+13.23%/ปี`)** โดยที่ราคาเหรียญไม่ได้ขึ้นเลยสักบาท!  
> และใน **StupidBot V2** เรายกระดับด้วย **Threshold Drift (`3.0%`) + เกราะ EMA 200 Trend Filter + Trailing Stop + Partial Take-Profit** เพื่อลดจุดอ่อนในตลาดขาลงรุนแรง (Bear Market) และไม่เทรดถี่เกินจนโดนค่าธรรมเนียมกิน

#### 🏗️ สถาปัตยกรรมระบบ (System Architecture)

```mermaid
flowchart LR
    MF["📡 Market Feed\n(Binance / Bitkub Public API\n+ 180-Day Multi-Regime Data)"] --> ENG["⚙️ Rebalance Engine\n+ 🛡️ EMA 200 Bear Shield\n(Trailing Stop & Partial TP)"]
    ENG --> EX["🔌 Paper / Live Adapter\n(Paper Default 100% Safe\n| Bitkub V3 | Binance Dry-Run)"]
    EX --> DB[("💾 SQLite & Alerts\ndata/stupidbot.db\nTelegram / Discord / Webhook")]
    DB --> UI["🌤️ Clean-Bright ECharts UI\n(FastAPI + WebSocket\n5 Tabs • 5 Interactive Charts)"]
    UI -.->|Live Controls & Config| ENG
```

---

### 📊 ผลทดสอบซิมูเลชั่น 180 วัน (4,320 แท่งเทียนรายชั่วโมง)

ทดสอบบนชุดข้อมูลแบบ Deterministic **180 วันครบทั้ง 3 สภาวะตลาด (Bull 60 วัน + Sideways 60 วัน + Bear & Recovery 60 วัน)** ด้วยเงินทุนเริ่มต้น `$10,000` ค่าธรรมเนียม `0.10%` และสัดส่วนเป้าหมาย `40% BTC / 25% ETH / 15% SOL / 20% USDT`:

| กลยุทธ์ (Strategy) | เงินทุนสุดท้าย (จาก $10,000) | ผลตอบแทนรวม (Total Return) | Rebalance Alpha vs B&H | Max Drawdown | Sharpe Ratio | รอบรีบาลานซ์ / ค่าฟีรวม |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Buy & Hold** *(ถือเฉยๆ)* | `$11,607.23` | `+16.07%` | — | `-56.57%` | `0.84` | `0 รอบ` / `$0.00` |
| **Periodic DCA** *(ทยอยซื้อรายสัปดาห์)* | `$9,081.14` | `-9.19%` | `-25.26%` | `-41.72%` | `-0.53` | `0 รอบ` / `$0.00` |
| **StupidBot V2** *(Smart Rebalance)* | `$11,773.50` | `+17.73%` | `+1.66%` | `-53.96%` | `0.93` | `205 รอบ` / `$269.86` |
| **StupidBot V2 + EMA 200** *(Overview Default)* | `$12,796.00` | **`+27.96%`** | **`+11.89%`** | **`-42.04%`** *(ลดเจ็บ `+14.53%`)* | **`1.56`** | `148 รอบ` / `$298.85` |
| **👑 StupidBot V2 + EMA 200 + Full Shields** *(Backtest Lab)* | **`$12,866.72`** | **`+28.67%`** | **`+12.60%`** | **`-42.14%`** *(ลดเจ็บ `+14.43%`)* | **`1.59`** | `185 รอบ` / `$319.41` |

> 📌 *หมายเหตุ:* ชุดข้อมูล `Overview Default` ใช้ค่าตั้งต้นของหน้า Dashboard (`+27.96%`, Sharpe `1.56`, ลด Max Drawdown ได้ `+14.53%` เทียบ Buy & Hold) ส่วน `Backtest Lab (Full Shields)` เปิดใช้ **EMA 200 + Trailing Stop + Partial TP** ครบทุกตัวที่ `Threshold 3.0% / Fee 0.10%` ทำผลตอบแทนได้ **`+28.67%`** (Sharpe `1.59`) — คุณสามารถกดรันทดสอบซ้ำด้วยตัวเองหรือดึงแท่งเทียนจริง `500 ชม.` จาก Binance ได้ทันทีในแท็บ **Backtest Lab**!

---

### 🚀 ดาวน์โหลดและติดตั้งได้ 2 ช่องทาง (2 Ways to Run)

เลือกวิธีที่เหมาะกับคุณได้เลย — ฟรี 100% ไม่มีค่าใช้จ่าย ไม่มีกลุ่ม VIP:

#### 📦 ช่องทางที่ 1: สำหรับผู้ใช้ทั่วไป — ไม่ต้องลง Python (1-Click Windows `.exe`)
1. ดาวน์โหลดไฟล์ **`StupidBotStudioV2.exe`** จาก 👉 **[GitHub Releases v2.0.0 (Latest)](https://github.com/nutthawut10/stupidbot-rebalancer-v2/releases/latest)**
2. **ดับเบิลคลิก `StupidBotStudioV2.exe`** ได้ทันที!
3. โปรแกรมจะสตาร์ทเว็บเซิร์ฟเวอร์ในเครื่อง (`http://127.0.0.1:8000` หรือพอร์ตว่างถัดไป) และเปิดหน้าเว็บ **StupidBot Studio V2** บนเบราว์เซอร์ให้อัตโนมัติ
4. ข้อมูลพอร์ต ประวัติเทรด (`data/stupidbot.db`) และการตั้งค่า (`.env`) จะถูกเก็บไว้ข้างไฟล์ `.exe` — **ปิดแล้วเปิดใหม่ข้อมูลไม่หาย!**

> 💡 *หมายเหตุ Windows SmartScreen:* เนื่องจากเป็นไฟล์ `.exe` Open-Source แจกฟรีที่ไม่ได้ซื้อใบรับรองดิจิทัลเชิงพาณิชย์ (Code Signing Certificate) หาก Windows แจ้งเตือนครั้งแรกสามารถกด **More info → Run anyway** หรือตรวจสอบโค้ดและรันจาก Source Code ด้านล่างได้ทุกบรรทัด

#### 💻 ช่องทางที่ 2: สำหรับสาย Dev / นำไปพัฒนาต่อ (100% Open-Source MIT)

**Windows (1-Click Launcher):**
```bash
git clone https://github.com/nutthawut10/stupidbot-rebalancer-v2.git
cd stupidbot-rebalancer-v2
start.bat
```
*(สคริปต์ `start.bat` จะสร้าง `.venv`, ติดตั้งแพ็กเกจทั้งหมด และเปิดหน้าเว็บ `http://127.0.0.1:8000` ให้อัตโนมัติ)*

**macOS / Linux:**
```bash
git clone https://github.com/nutthawut10/stupidbot-rebalancer-v2.git
cd stupidbot-rebalancer-v2
chmod +x start.sh && ./start.sh
```

**รันตรงผ่าน Uvicorn / Python:**
```bash
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**Docker:**
```bash
docker build -t stupidbot-v2 .
docker run -p 8000:8000 stupidbot-v2
```

---

## 📸 พาทัวร์หน้าจอจริงครบทุกหน้า (Multi-Screen Tour)

> ภาพด้านล่างทั้งหมดบันทึกจากแอป **StupidBot Studio V2** ที่รันจริงในเบราว์เซอร์ (`1920px` Full-Resolution Clean & Bright Light-Mode UI) พร้อมคำอธิบายครบทั้ง **ภาษาไทย (🇹🇭)** และ **English (🇬🇧)**

### 1. 📊 Overview Dashboard — แดชบอร์ดภาพรวม (6 KPIs + 5 Interactive ECharts)

![Overview Dashboard — 6 KPIs & 5 Interactive ECharts](docs/screenshots/01_overview_dashboard.png)

- 🇹🇭 **ภาพรวมครบจบในหน้าเดียว:** แถบราคาสด (`BTC / ETH / SOL`), ปุ่มสลับช่วงตลาด (`180 วันรวม / Bull / Sideways / Bear`), การ์ด KPI 6 ช่อง (Live Equity, ผลตอบแทน V2, Rebalance Alpha, Max Drawdown, Sharpe Ratio, สถานะเกราะ EMA 200 & ค่าธรรมเนียม) พร้อม **5 กราฟ Interactive (Apache ECharts 5)**:
  1. **Equity Curve & Drawdown Shield:** เทียบเส้นพอร์ต 4 กลยุทธ์ พร้อมจุดซื้อ/ขายและพื้นที่ Drawdown
  2. **Asset Allocation Pie:** วงนอก = สัดส่วนจริงปัจจุบัน เทียบวงใน = สัดส่วนเป้าหมาย (`BTC / ETH / SOL / USDT`)
  3. **Profit & Cost Attribution Donut:** ผ่าไส้ในกำไรแยกตามแนวโน้มตลาด, Rebalance Alpha, เกราะ EMA 200 และค่าธรรมเนียมจริง
  4. **7×24 Volatility & Profit Density Heatmap:** หาชั่วโมงทอง (Golden Hour) ที่ตลาดผันผวนและรีบาลานซ์ทำกำไรดีที่สุด
  5. **3-Regime Benchmark Bar Chart:** วัดผลตรงๆ ในตลาดขาขึ้น (Bull), ไซด์เวย์ (Sideways) และขาลง (Bear)
- 🇬🇧 **All-in-One Executive Command Center:** Features a live crypto ticker strip, 4-mode regime switcher (`180D All / Bull / Sideways / Bear`), 6 live KPI cards, and all **5 interactive Apache ECharts 5 visualizations** (Equity Curve + Drawdown overlay, Nested Current-vs-Target Allocation Pie, Profit & Fee Attribution Donut, 7×24 UTC Volatility/Profit Density Heatmap, and 3-Regime Strategy Comparison Bar Chart).

---

### 2. 🤖 Live Paper Bot Studio — สตูดิโอจำลองบอทสด (ความเร็ว 60x Demo)

![Live Paper Bot Studio — 60x Speed, Auto-100% Sliders & Live Feed](docs/screenshots/02_live_bot_studio.png)

- 🇹🇭 **คุมบอทสดแบบเรียลไทม์:** เลือกความเร็วซิมูเลชั่นได้ **`1x / 10x / 60x Demo`** หรือกดข้าม `+12 ชม.` เพื่อดูบอทรีบาลานซ์สดๆ, ปรับสัดส่วนพอร์ตด้วย **สไลเดอร์ Auto-100%** (หรือเลือก 3 พรีเซ็ต: *สมดุล / ปลอดภัย / สายซิ่ง*), ปรับ `Threshold %`, `Trading Fee %`, `Slippage %`, เปิด/ปิดสวิตช์ **🛡️ EMA 200 Trend Filter**, **📉 Trailing Stop**, และ **💰 Partial Take-Profit** พร้อมดูกราฟ Live Equity, ตาราง Drift รายเหรียญ และ Live Activity Feed ที่บันทึกสถานะลง SQLite อัตโนมัติ
- 🇬🇧 **Real-Time Paper Trading Sandbox:** Control live simulations at **`1x / 10x / 60x Demo`** speed (or step `+12h`), configure target weights with **auto-normalizing 100% sliders** and 3 quick presets (*Balanced / Defensive / Aggressive*), toggle **EMA 200 Trend Filter**, **Trailing Stop Protection**, and **Partial Take-Profit**, and watch real-time drift tracking, positions, and execution logs persisted to SQLite.

---

### 3. 🧪 180-Day Backtest Lab — ห้องแล็บทดสอบกลยุทธ์ย้อนหลัง

![180-Day Backtest Lab — 4-Strategy Comparison & Monthly Returns](docs/screenshots/03_backtest_lab.png)

- 🇹🇭 **พิสูจน์กลยุทธ์ด้วยข้อมูลจริง:** เลือกช่วงตลาดได้ 5 โหมด (`180 วันรวม`, `Bull 60 วัน`, `Sideways 60 วัน`, `Bear 60 วัน`, หรือ **`ดึงแท่งเทียนจริง 500 ชม. ล่าสุดจาก Binance`**) ปรับเงินทุนเริ่มต้น, `Threshold %`, `Trading Fee %` และเลือกเปิด/ปิดเกราะป้องกันแต่ละตัว แล้วเปรียบเทียบ 4 กลยุทธ์แบบเคียงข้างกัน (**Buy & Hold** vs **Periodic DCA** vs **StupidBot V2** vs **StupidBot V2 + EMA200**) พร้อมกราฟ Equity Curve และ **Monthly Returns (%)** รายเดือน
- 🇬🇧 **Deterministic & Live-Data Strategy Lab:** Run instant comparisons across 5 market datasets (180-day multi-regime, isolated Bull/Sideways/Bear windows, or **live 500-hour Binance OHLCV candles**). Customize starting capital, drift threshold, fee rate, and individual shields (`EMA200 / TrailStop / PartialTP`) to inspect side-by-side 4-strategy scorecards, equity curves, and monthly return bars.

---

### 4. 📋 Trade Audit Log — สมุดบัญชีประวัติเทรด & ส่งออก CSV

![Trade Audit Log — Filterable SQLite History & 1-Click CSV Export](docs/screenshots/04_trade_audit.png)

- 🇹🇭 **ตรวจสอบได้ทุกออเดอร์ โปร่งใส 100%:** ทุกคำสั่งซื้อ-ขายจะถูกบันทึกลงฐานข้อมูล **SQLite** พร้อมสรุปจำนวนรายการ, Volume รวม และค่าธรรมเนียมสะสม รองรับการค้นหาคำสำคัญ, กรองตามเหรียญ (`BTC / ETH / SOL`), กรองฝั่ง (`BUY / SELL`), แสดง **เหตุผล (Reason)** ของทุกออเดอร์อย่างชัดเจน (เช่น *Smart Rebalance Drift*, *Partial Take-Profit*, *Trailing Stop*) และกด **⬇️ ส่งออก CSV (Export)** ไปวิเคราะห์ต่อใน Excel ได้ในคลิกเดียว
- 🇬🇧 **Complete Auditable SQLite Trade Ledger:** Every simulated or dry-run order is recorded in SQLite with total trade count, volume, and cumulative fees. Search by keyword, filter by asset (`BTC / ETH / SOL`) or side (`BUY / SELL`), inspect the exact trigger reason (*Smart Rebalance*, *Partial Take-Profit*, *Trailing Stop*) plus post-trade equity, and export the full history via **1-Click CSV Export**.

---

### 5. ⚙️ Web Settings & Alerts — ตั้งค่า API & แจ้งเตือนผ่านเว็บ (ลาก่อน Notepad `config.ini`!)

![Web Settings & Alerts — Paper/Dry-Run Safe Lock & Telegram/Discord Preview](docs/screenshots/05_settings_alerts.png)

- 🇹🇭 **ไม่ต้องเปิด Notepad แก้ `config.ini` อีกต่อไป:** เลือกโหมดการทำงานผ่านหน้าเว็บได้ 3 รูปแบบ (**🧪 Paper Trading ค่าเริ่มต้น**, **🇹🇭 Bitkub V3 Dry-Run Safe Lock**, **🌐 Binance Spot Dry-Run Safe Lock**) พร้อมสวิตช์ **🔒 Strict Dry-Run Safety Lock** ที่เปิดล็อกไว้เสมอเป็นค่าเริ่มต้น คีย์ลับทั้งหมดเก็บลงไฟล์ `.env` ในเครื่องคุณเท่านั้น และรองรับตั้งค่าแจ้งเตือน **Telegram Bot**, **Discord Webhook**, และ **Generic JSON Webhook (n8n / LINE Relay)** พร้อมปุ่ม **👁️ ทดสอบพรีวิว (Dry-Run Preview)** ดูหน้าตา JSON Payload ได้ทันที
- 🇬🇧 **Zero `config.ini` Hassle — Secure Local Web Settings:** Switch cleanly between **Paper Trading (Default)**, **Bitkub V3 (HMAC-SHA256 Dry-Run)**, and **Binance Spot (`/api/v3/order/test` Dry-Run)** with a **Strict Dry-Run Safety Lock** enabled by default. All API secrets stay strictly in your local `.env` file. Configure **Telegram**, **Discord**, and **Generic JSON Webhooks** with an instant in-page **Dry-Run Preview** inspector.

---

### 6. ℹ️ About Stupid Bot & Risk Disclaimer — แบรนด์ช่อง & คำเตือนความเสี่ยงอย่างตรงไปตรงมา

![About Stupid Bot Channel & Honest Risk Disclaimer Modal](docs/screenshots/06_about_modal.png)

- 🇹🇭 **โปร่งใส ซื่อสัตย์ สไตล์ Stupid Bot:** หน้าต่างสรุปความสามารถหลัก V2, ปณิธาน Open-Source 100%, คำเตือนความเสี่ยงอย่างตรงไปตรงมา (เริ่มต้นในโหมด Paper Trading ไม่ใช่คำแนะนำการลงทุน) พร้อมลิงก์ตรงไปยัง YouTube Channel และ GitHub Repository
- 🇬🇧 **Transparent Branding & Honest Risk Disclosure:** Quick-reference modal highlighting V2's open-source mission, core engine capabilities, a clear Paper-Trading-first risk disclaimer, and direct links to the Stupid Bot YouTube channel and GitHub repo.

---

### 🔌 คู่มือเชื่อมต่อ Exchange API (Bitkub / Binance) & แจ้งเตือน Telegram / Discord

1. เปิดแท็บ **⚙️ ตั้งค่า & แจ้งเตือน (Settings & Alerts)** บนหน้าเว็บ `http://127.0.0.1:8000`
2. **โหมดเริ่มต้นคือ `Paper Trading` (ปลอดภัย 100% ไม่ต้องกรอก API Key)** — แนะนำให้ทดลองรันโหมด Paper จนเข้าใจจังหวะรีบาลานซ์ ค่าธรรมเนียม และเกราะ EMA 200 อย่างน้อย 2–4 สัปดาห์
3. **หากต้องการทดสอบเชื่อมต่อ Bitkub V3 หรือ Binance Spot:**
   - สร้าง API Key บนกระดานเทรดของคุณ โดยเปิดเฉพาะสิทธิ์ **Spot Read / Spot Trade** เท่านั้น
   - > 🚨 **กฎเหล็กด้านความปลอดภัย:** **ห้ามเปิดสิทธิ์ถอนเงิน (Withdraw) เด็ดขาด!** และแนะนำให้ตั้งค่า IP Whitelist บนกระดานเทรดเสมอ
   - กรอก API Key / Secret ในหน้าเว็บแล้วกด **💾 บันทึกการตั้งค่าทั้งหมด** — ระบบจะบันทึกเฉพาะในไฟล์ `.env` บนเครื่องของคุณ (ถูกกันไว้ใน `.gitignore` ไม่มีทางหลุดขึ้น GitHub)
   - ค่าเริ่มต้นจะเปิด **🔒 Strict Dry-Run Safety Lock (`dry_run=True`)** เสมอ (Binance จะยิงเฉพาะ `/api/v3/order/test` และ Bitkub จะจำลอง payload ปลอดภัย ไม่ส่งออเดอร์เงินจริงโดยไม่ตั้งใจ)
4. **ตั้งค่าการแจ้งเตือน (Telegram / Discord / Webhook):**
   - **Telegram:** สร้างบอทผ่าน `@BotFather` เพื่อรับ `Bot Token` และนำ `Chat ID` มากรอก
   - **Discord:** เปิดห้อง Discord → *Edit Channel → Integrations → Webhooks → Copy Webhook URL*
   - **Generic JSON Webhook:** รองรับการยิง JSON เข้า **n8n**, **Make**, หรือ **LINE Messaging API Relay**
   - กดปุ่ม **👁️ ทดสอบพรีวิว (Dry-Run Preview)** เพื่อเช็คข้อความก่อนกด **📨 ส่งแจ้งเตือนจริง (Test Live)**

---

### 🗂️ โครงสร้างโค้ด & การรัน Automated Tests (`pytest`)

```text
stupidbot-rebalancer-v2/
├── app/
│   ├── main.py                  # FastAPI REST + WebSocket/SSE live runtime
│   ├── database.py              # SQLite persistence + local .env secret manager
│   └── models.py                # Pydantic v2 schemas & validation
├── engine/
│   ├── rebalancer.py            # Smart rebalancing, EMA 200 shield, trailing stop, partial TP
│   ├── backtester.py            # 4-strategy benchmark, attribution donut, 7x24 heatmap
│   └── notifier.py              # Async Telegram, Discord & Generic JSON Webhook notifier
├── exchanges/
│   ├── adapters.py              # PaperExchangeAdapter, BitkubAdapter, BinanceAdapter (Dry-Run locked)
│   └── market_feed.py           # Public Binance & Bitkub REST prices + offline fallback
├── data/
│   └── market_data.py           # Deterministic 180-day hourly Bull/Sideways/Bear dataset (4,320 bars)
├── static/
│   ├── index.html               # 5-tab Clean & Bright Light-Mode Web UI
│   ├── styles.css               # Shared design tokens & responsive Bento grid
│   └── app.js                   # Interactive controls, WebSocket stream & 5 Apache ECharts
├── docs/
│   ├── assets/                  # Editorial visuals (Shannon's Demon scale & YouTube banner)
│   └── screenshots/             # 6 verified full-resolution screenshots (01–06)
├── brand/                       # Official Stupid Bot Channel SVG/PNG brand assets
├── tests/
│   └── test_engine_and_api.py   # 9 automated unit & API integration tests
├── launcher.py                  # Standalone Windows .exe & auto-browser launcher
├── start.bat / start.sh         # 1-click source launchers (Windows / macOS / Linux)
└── Dockerfile                   # Containerized deployment
```

รันชุดทดสอบอัตโนมัติ (9/9 Automated Tests):
```bash
python -m pytest -v
```

---

### 🌐 ช่องทางติดตาม & คอมมูนิตี้ (Stupid Bot Community)

- 📺 **YouTube Channel:** [Stupid Bot (@nutthawut10)](https://www.youtube.com/@nutthawut10)
- 🎬 **คลิปสอนใช้งานฉบับเต็ม (16:9):** [บอท Auto-Rebalance ทำกำไรตอนตลาด 0% ได้ยังไง? + แจกฟรี StupidBot V2](https://youtu.be/ics0huYRi0o)
- ⚡ **สรุปสั้น 60 วินาที (Shorts):** [YouTube Shorts — StupidBot V2](https://youtube.com/shorts/mxcO66QVoGk)
- 💬 **LINE OpenChat:** [Stupid Bot (กลุ่มรวม หนูทดลอง) รุ่นที่ 2](https://line.me/ti/g2/4JhATdUsG6FHNC_R2avBMw?utm_source=invitation&utm_medium=link_copy&utm_campaign=default)
- 📘 **Facebook:** [Que Nutthawut](https://www.facebook.com/QueNutthawut/)
- ⭐ **เป้าหมาย 100 Stars — โหวตฟีเจอร์ V2.1 ฟรี!** แจ้งบั๊กหรือเสนอฟีเจอร์ใหม่ได้ที่ 👉 [GitHub Issues](https://github.com/nutthawut10/stupidbot-rebalancer-v2/issues)

---

### ⚠️ คำเตือนด้านความเสี่ยง (Risk Disclaimer)

> **ซอฟต์แวร์เพื่อการศึกษาและการทดสอบกลยุทธ์ — เริ่มต้นในโหมด Paper Trading ปลอดภัย 100%**
>
> โปรแกรมนี้พัฒนาขึ้นเพื่อการศึกษา การทดสอบกลยุทธ์เชิงปริมาณ และเป็นตัวอย่างโค้ด Open-Source เท่านั้น **ไม่ใช่คำแนะนำในการลงทุน (Not Financial Advice)** ผลการทดสอบย้อนหลัง (Backtest) ไม่ได้การันตีผลตอบแทนในอนาคต การลงทุนในสินทรัพย์ดิจิทัลมีความเสี่ยงสูงและอาจสูญเสียเงินลงทุนได้ โปรดใช้เงินเย็น ทดสอบในโหมด Paper Trading ให้เข้าใจครบถ้วนก่อนเสมอ และห้ามเปิดสิทธิ์ Withdraw บน API Key เด็ดขาด — *"จำไว้เสมอว่ามันคือ 'บอทโง่' ที่แค่มีวินัยกว่าคนและขยันเฝ้าตลาดให้ 24 ชม. ขอให้เพื่อนๆ สายเลือด Crypto โชคดี... To The Moon! 🚀"*

---

## 🇬🇧 English Guide

Welcome to **StupidBot Studio V2** — a **100% Open-Source (MIT License)** crypto smart rebalancing bot, bear-market defense engine, and clean light-mode multi-chart Backtest Lab created by **[Stupid Bot Channel (@nutthawut10)](https://www.youtube.com/@nutthawut10)**. Available both as a **1-click standalone Windows `.exe`** (no Python required) and as clean, modular Python + FastAPI source code.

---

### 🧠 What is Smart Rebalancing & Claude Shannon's Demon?

Can a portfolio grow profitably even when the underlying crypto market whipsaws all year and finishes at **`0%` net price change**? **Yes — mathematically proven.**

- **Modern Portfolio Theory (Harry Markowitz, 1952):** Combining volatile assets with cash reserves improves risk-adjusted returns (Sharpe Ratio).
- **Shannon's Demon (Claude Shannon, MIT 1960s):** Holding a **50% volatile asset / 50% stablecoin (USDT)** portfolio and systematically rebalancing back to `50:50` forces you to *buy low* on dips and *sell high* on rebounds — harvesting volatility into compounding returns.
- **Concrete Example (`0%` Sideways Market):** On a `±20%` swing that returns to `0%`, rebalancing turns `100,000 → 101,250` (`+1.25%` per cycle). Compounded over 10 sideways cycles per year, that yields **`+13.23%/yr`** on a flat market.
- **StupidBot V2 Upgrade:** Combines **Drift-Threshold Rebalancing (`3.0%` default)** with an **EMA 200 Defensive Bear Shield**, **Trailing Stop Protection**, and **Partial Take-Profit** to avoid fee drag and cushion severe bear-market drawdowns.

---

### ✨ Key Features

- 🌤️ **Clean & Bright SaaS Web UI:** 5 responsive tabs powered by **Apache ECharts 5** (Equity Curve + Drawdown Shield, Nested Current-vs-Target Pie, Profit & Fee Attribution Donut, 7×24 Volatility/Profit Density Heatmap, and 3-Regime Benchmark Bar).
- 🛡️ **EMA 200 Defensive Bear Shield:** Automatically shifts portfolio allocation defensively into USDT (`65%` default) when BTC trades below its 200-hour EMA.
- 📉 **Trailing Stop & Partial Take-Profit:** Locks in profits during parabolic rallies (`+15%`) and trims exposure on sharp pullbacks (`-8%` from peak).
- 🧪 **180-Day Backtest Lab & Live Binance Feed:** Benchmark **Buy & Hold** vs **Periodic DCA** vs **StupidBot V2** vs **StupidBot V2 + EMA 200** across 4,320 deterministic multi-regime hourly candles or live 500-hour Binance OHLCV data.
- 💾 **SQLite Persistence & CSV Audit:** Every rebalance trade, trigger reason, fee, and portfolio snapshot is persisted in `data/stupidbot.db` with 1-click CSV export.
- 🔒 **Zero-`config.ini` Web Settings & Strict Dry-Run Lock:** Starts in **100% Safe Paper Trading Mode** by default; Bitkub V3 and Binance Spot adapters ship with `dry_run=True` safety lock and local `.env` storage.

*(Scroll up to the [📸 Multi-Screen Tour](#-พาทัวร์หน้าจอจริงครบทุกหน้า-multi-screen-tour) to inspect all 6 real `1920px` application screenshots with bilingual descriptions.)*

---

### 📊 180-Day Backtest Summary (4,320 Hourly Bars)

Tested on the bundled deterministic **180-day multi-regime dataset** (60D Bull + 60D Sideways + 60D Bear & Recovery), `$10,000` initial capital, `0.10%` trading fee, `40% BTC / 25% ETH / 15% SOL / 20% USDT`:

| Strategy | Final Equity | Total Return | Alpha vs B&H | Max Drawdown | Sharpe Ratio | Rebalances / Fees |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Buy & Hold** | `$11,607.23` | `+16.07%` | — | `-56.57%` | `0.84` | `0` / `$0.00` |
| **Periodic DCA** *(Weekly)* | `$9,081.14` | `-9.19%` | `-25.26%` | `-41.72%` | `-0.53` | `0` / `$0.00` |
| **StupidBot V2** *(Smart Rebalance)* | `$11,773.50` | `+17.73%` | `+1.66%` | `-53.96%` | `0.93` | `205` / `$269.86` |
| **StupidBot V2 + EMA 200** *(Overview Default)* | `$12,796.00` | **`+27.96%`** | **`+11.89%`** | **`-42.04%`** *(Saved `+14.53%`)* | **`1.56`** | `148` / `$298.85` |
| **👑 StupidBot V2 + EMA 200 + Full Shields** *(Backtest Lab)* | **`$12,866.72`** | **`+28.67%`** | **`+12.60%`** | **`-42.14%`** *(Saved `+14.43%`)* | **`1.59`** | `185` / `$319.41` |

---

### ⚡ Quickstart: 2 Ways to Run

#### Option 1 — Standalone Windows `.exe` (No Python Required)
1. Download **`StupidBotStudioV2.exe`** from **[GitHub Releases v2.0.0](https://github.com/nutthawut10/stupidbot-rebalancer-v2/releases/latest)**.
2. Double-click `StupidBotStudioV2.exe`. It launches a local FastAPI server (`http://127.0.0.1:8000`) and opens the dashboard automatically in your browser.
3. Your SQLite database (`data/stupidbot.db`) and `.env` settings are saved right next to the executable.

> *Windows SmartScreen Note:* Because this is a community open-source binary without a paid commercial code-signing certificate, Windows SmartScreen may show a first-run prompt. Click **More info → Run anyway**, or inspect and run directly from the Python source below.

#### Option 2 — From Python Source or Docker

```bash
# 1. Clone the repository
git clone https://github.com/nutthawut10/stupidbot-rebalancer-v2.git
cd stupidbot-rebalancer-v2

# 2a. Windows 1-Click Launcher (auto-creates .venv & opens browser)
start.bat

# 2b. macOS / Linux 1-Click Launcher
chmod +x start.sh && ./start.sh

# 2c. Direct Uvicorn launch
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000

# 2d. Docker
docker build -t stupidbot-v2 .
docker run -p 8000:8000 stupidbot-v2
```

---

### 🔌 Exchange Adapters & Notification Webhooks

Manage everything from the **⚙️ Settings & Alerts** tab (no manual `config.ini` editing):

- **Exchange Modes:**
  - `paper` *(Default)* — 100% offline-safe Paper Trading simulator with `$10,000` virtual balance. No API keys required.
  - `bitkub_dry_run` — Bitkub Spot V3 adapter (`HMAC-SHA256`) locked in safe dry-run mode by default.
  - `binance_dry_run` — Binance Spot V3 adapter targeting `/api/v3/order/test` by default.
- **Security Best Practices:**
  - All keys are stored exclusively in your local `.env` file (excluded via `.gitignore`).
  - **NEVER enable Withdrawal permissions** on any exchange API key — restrict keys to Spot Read/Trade + IP Whitelist only.
- **Alert Channels:**
  - **Telegram Bot API** (`Bot Token` + `Chat ID`)
  - **Discord Webhook** (rich embed cards)
  - **Generic JSON Webhook** (compatible with n8n, Make, or LINE Messaging API relays)
  - Includes a built-in **Dry-Run Preview** button to inspect exact payloads before sending live alerts.

---

### 🏗️ Project Architecture & Running `pytest`

The codebase cleanly separates the FastAPI web layer (`app/`), quantitative strategy & backtesting engines (`engine/`), exchange/feed adapters (`exchanges/`), deterministic market dataset (`data/`), and Vanilla JS + Apache ECharts 5 frontend (`static/`).

Verify all 9 automated unit & FastAPI integration tests locally:
```bash
python -m pytest -v
```

---

### 🤝 Contributing & MIT License

Contributions, bug reports, and V2.1 feature ideas are warmly welcome!
1. Fork the repository and create your feature branch (`git checkout -b feat/your-feature`).
2. Add or update tests in `tests/test_engine_and_api.py` and verify `python -m pytest -v` passes.
3. Open a Pull Request or vote on upcoming V2.1 features in **[GitHub Issues](https://github.com/nutthawut10/stupidbot-rebalancer-v2/issues)**.

Released under the **[MIT License](LICENSE)** — free to study, modify, and build upon.

---

### ⚠️ Risk Disclaimer

> **Educational & Quantitative Research Software — Paper Trading Enabled by Default**
>
> This software is provided strictly for educational purposes, strategy simulation, and open-source learning. It is **not financial advice**. Historical backtest results do not guarantee future performance. Cryptocurrency trading involves substantial risk of loss. Always test thoroughly in Paper Trading mode, understand exchange fees and slippage, and never enable API Withdrawal permissions.

---

<p align="center">
  Made with 💙 for <strong>เพื่อนๆ สายเลือด Crypto</strong> by <a href="https://www.youtube.com/@nutthawut10"><strong>Stupid Bot Channel (@nutthawut10)</strong></a> — <em>To The Moon! 🚀</em>
</p>
