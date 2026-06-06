import os
import json
import logging
from typing import Optional, List
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import scraper
import analyzer
import mailer

# Setup Logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("nyn.main")

app = FastAPI(title="NYN - Know Your News AI", version="1.0.0")

# Enable CORS for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

SETTINGS_FILE = "/Users/apple/Desktop/NYN/settings.json"
LOGS_FILE = "/Users/apple/Desktop/NYN/email_logs.txt"

# Ensure log and config files exist
if not os.path.exists(LOGS_FILE):
    with open(LOGS_FILE, "w") as f:
        f.write("")

DEFAULT_SETTINGS = {
    "gemini_key": "",
    "smtp_server": "smtp.gmail.com",
    "smtp_port": 587,
    "smtp_username": "trader@example.com",
    "smtp_password": "mock",
    "sender_email": "trader@example.com",
    "receiver_email": "trader@example.com",
    "auto_mail_high_impact": False
}

if not os.path.exists(SETTINGS_FILE):
    with open(SETTINGS_FILE, "w") as f:
        json.dump(DEFAULT_SETTINGS, f, indent=4)

# Pydantic models
class EventModel(BaseModel):
    id: str
    date: str
    time: str
    currency: str
    impact: str
    event: str
    actual: str
    forecast: str
    previous: str

class AnalyzeRequest(BaseModel):
    event: EventModel
    geminiKey: Optional[str] = None

class EmailRequest(BaseModel):
    event: EventModel
    reportMd: str
    settings: dict

class SettingsModel(BaseModel):
    gemini_key: str
    smtp_server: str
    smtp_port: int
    smtp_username: str
    smtp_password: str
    sender_email: str
    receiver_email: str
    auto_mail_high_impact: bool

@app.get("/api/news", response_model=List[EventModel])
def get_news():
    """
    Fetch news from Forex Factory (or fallback mock)
    """
    try:
        events = scraper.parse_forex_factory_calendar()
        return events
    except Exception as e:
        logger.error(f"Error in news API: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/analyze")
def analyze_news(req: AnalyzeRequest):
    """
    Run NLP sentiment analysis and generate markdown report.
    """
    try:
        # Load local settings for fallback key if not passed explicitly
        gemini_key = req.geminiKey
        if not gemini_key:
            with open(SETTINGS_FILE, "r") as f:
                settings = json.load(f)
                gemini_key = settings.get("gemini_key", "")
                
        nlp_res, report_md = analyzer.analyze_news_item(req.event.dict(), gemini_key)
        return {
            "metrics": nlp_res,
            "reportMd": report_md
        }
    except Exception as e:
        logger.error(f"Error in analyze API: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/send-email")
def send_email(req: EmailRequest):
    """
    Send the report via email to the trader.
    """
    try:
        res = mailer.send_trader_email(req.settings, req.event.dict(), req.reportMd)
        return res
    except Exception as e:
        logger.error(f"Error in send-email API: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/settings", response_model=SettingsModel)
def get_settings():
    """
    Load the saved configuration settings.
    """
    try:
        with open(SETTINGS_FILE, "r") as f:
            settings = json.load(f)
        return settings
    except Exception as e:
        logger.error(f"Error loading settings: {e}")
        raise HTTPException(status_code=500, detail="Failed to load settings.")

@app.post("/api/settings")
def save_settings(settings: SettingsModel):
    """
    Save configuration settings.
    """
    try:
        with open(SETTINGS_FILE, "w") as f:
            json.dump(settings.dict(), f, indent=4)
        return {"status": "success", "detail": "Settings saved successfully."}
    except Exception as e:
        logger.error(f"Error saving settings: {e}")
        raise HTTPException(status_code=500, detail="Failed to save settings.")

@app.get("/api/logs")
def get_logs():
    """
    Get the contents of the email logs file.
    """
    try:
        if os.path.exists(LOGS_FILE):
            with open(LOGS_FILE, "r") as f:
                content = f.read()
            return {"content": content}
        return {"content": "No logs recorded yet."}
    except Exception as e:
        logger.error(f"Error loading logs: {e}")
        raise HTTPException(status_code=500, detail="Failed to load logs.")

@app.post("/api/logs/clear")
def clear_logs():
    """
    Clear the email logs.
    """
    try:
        with open(LOGS_FILE, "w") as f:
            f.write("")
        return {"status": "success", "detail": "Logs cleared successfully."}
    except Exception as e:
        logger.error(f"Error clearing logs: {e}")
        raise HTTPException(status_code=500, detail="Failed to clear logs.")

# Serve static files from the static directory
app.mount("/", StaticFiles(directory="/Users/apple/Desktop/NYN/static", html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    # Start the server on port 8000
    uvicorn.run(app, host="127.0.0.1", port=8000)
