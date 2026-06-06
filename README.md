# NYN (Know Your News) - Agentic AI Quantitative Trading Platform

NYN is an agentic AI system designed to help traders analyze and announce macroeconomic news surprise deviations and their sentiment-driven impact on financial markets. By scraping the Forex Factory calendar, processing metrics via a Google Gemini LLM agent, and dispatching summaries via email notifications, NYN provides traders with a real-time information flow.

---

## 🛠️ System Architecture

The project is built as a modular python backend coupled with a modern single-page-application (SPA) user interface.

```mermaid
graph TD
    FF[Forex Factory Webpage] -->|curl_cffi scraper| SC[Scraper Module]
    SC -->|List of Events| API[FastAPI Server]
    API -->|HTTP GET /api/news| FE[Frontend UI Dashboard]
    FE -->|HTTP POST /api/analyze| API
    API -->|Request Analysis| AN[NLP Analyzer Module]
    AN -->|Gemini API / Local Fallback| API
    API -->|HTTP POST /api/send-email| MS[Mailer Module]
    MS -->|SMTP server / Simulated File Log| TM[Trader Mailbox]
```

### 1. Scraping Core (`scraper.py`)
- **Forex Factory Scraper**: Leverages `curl_cffi` to mimic browser headers and bypass Cloudflare protection schemas.
- **Data Extractor**: Extracts event datetime, currency, impact rating (High, Medium, Low), actual numbers, forecast numbers, and historical previous outcomes.
- **Mock Fallback**: In case of network downtime, it automatically serves a list of weekly economic events (JOLTS, CPI, Non-Farm Payrolls, FOMC Statements) mapped dynamically to the current calendar week.

### 2. Natural Language Processing & Sentiment Engine (`analyzer.py`)
- **Google Gemini Integration**: Performs structured zero-shot prompting of Google Gemini to analyze market sentiment, volatility risk indices, and identify impacted pairs.
- **Statistical Engine**: Computes Surprise Deviation metrics based on Actual vs. Forecast data, dynamically recognizing currency directional polarity (e.g. higher-than-expected unemployment claims is bearish for USD, whereas higher-than-expected GDP is bullish).
- **Asset Mapping**: Selects primary impacted assets (e.g., EUR/USD, Gold, DXY, USD/CAD) based on currency volatility.

### 3. SMTP & Simulator Dispatcher (`mailer.py`)
- **SMTP Engine**: Connects to secure servers (TLS/SSL) to dispatch briefs.
- **Email Template**: Builds HTML newsletters featuring dark themes, neon borders, surprise analytics, and full report layouts.
- **Local Dispatch Simulator**: Logs the formatted, plain-text email alerts to `email_logs.txt` when credentials are in mock mode.

### 4. Interactive Dashboard Frontend (`index.html`, `style.css`, `app.js`)
- **Visual Clocks**: Real-time synchronization of Local, GMT, and New York/EST time zones.
- **Dynamic Filters**: Filters events by Low, Medium, and High impact ratings and live search inputs.
- **Status Drawer panels**:
  - **Settings Panel**: Configure custom API keys and SMTP profiles.
  - **Email Log Drawer**: Inspect sent alert briefs and clear files directly from the UI.
- **NLP Sentiment Meter**: Interactive gradient bar indicating sentiment polarity (-1.00 Bearish to +1.00 Bullish).
- **Volatility Risk Bar**: Custom multi-stage rating blocks representing volatility thresholds.

---

## 🚀 Getting Started

### 1. Requirements
Ensure you have the required python modules installed:
```bash
pip install fastapi uvicorn curl_cffi beautifulsoup4 pydantic google-generativeai
```

### 2. Start the Server
Run the backend web app:
```bash
python3 main.py
```
The server will bind to `http://127.0.0.1:8000`.

### 3. Accessing the Platform
Open your browser and navigate to:
```url
http://127.0.0.1:8000
```

---

## ⚙️ Configuration Setup

### SMTP & Gemini API Settings
1. Click the **Settings** gear icon in the top header.
2. Enter your **Google Gemini API Key** to enable live AI generated briefings. (If left empty, a robust local fallback rule-based analysis is generated).
3. Update the **SMTP configurations** (e.g., SMTP Host: `smtp.gmail.com`, Port: `587`, and your email username/password).
4. Check **Auto-Mail High Impact Events** to trigger automated dispatches.
5. Click **Save Configurations**.
