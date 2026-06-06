import re
import logging
import requests

logger = logging.getLogger("nyn.analyzer")

def parse_financial_value(val_str):
    """
    Helper to clean and parse financial strings like '272K', '4.0%', '-1.5M', '4.35%' into floats.
    Returns None if the value cannot be parsed or is empty.
    """
    if not val_str or val_str.strip() == "":
        return None
    
    cleaned = val_str.strip().replace(",", "")
    
    # Check for negative values
    multiplier = 1.0
    if cleaned.startswith("-"):
        multiplier = -1.0
        cleaned = cleaned[1:]
    elif cleaned.startswith("+"):
        cleaned = cleaned[1:]
        
    # Check suffix
    suffix_match = re.search(r"([KkMmBbn%]|\s*K|\s*M|\s*B)$", cleaned)
    num_str = cleaned
    if suffix_match:
        suffix = suffix_match.group(1).strip().upper()
        num_str = cleaned[:-len(suffix_match.group(1))].strip()
        if suffix == "K":
            multiplier *= 1000.0
        elif suffix == "M":
            multiplier *= 1000000.0
        elif suffix == "B":
            multiplier *= 1000000000.0
        # Percentages are left as-is, just float parsed, e.g. 4.0% -> 4.0
        
    try:
        return float(num_str) * multiplier
    except ValueError:
        logger.warning(f"Could not parse financial string to float: {val_str}")
        return None

def analyze_event_nlp(event):
    """
    Runs a rule-based NLP sentiment analysis on the event data.
    Determines sentiment, surprise index, market sensitivity, and expected movements.
    Returns a dictionary of results.
    """
    currency = event.get("currency", "USD")
    name = event.get("event", "")
    impact = event.get("impact", "Low")
    actual_str = event.get("actual", "")
    forecast_str = event.get("forecast", "")
    previous_str = event.get("previous", "")
    
    actual = parse_financial_value(actual_str)
    forecast = parse_financial_value(forecast_str)
    previous = parse_financial_value(previous_str)
    
    # Determine direction logic: is a higher number bullish or bearish?
    # True = Higher is Bullish, False = Higher is Bearish
    higher_is_bullish = True
    
    name_lower = name.lower()
    if any(x in name_lower for x in ["unemployment", "claims", "jobless", "deficit", "contraction"]):
        # Higher unemployment or claims or deficit is bearish for the currency
        higher_is_bullish = False
        
    sentiment = "Neutral"
    score = 0.0 # -1.0 to 1.0
    surprise_pct = 0.0
    surprise_desc = "inline with forecast"
    
    if actual is not None:
        reference = forecast if forecast is not None else previous
        if reference is not None and reference != 0:
            diff = actual - reference
            surprise_pct = (diff / abs(reference)) * 100.0
            
            if abs(diff) < 1e-5:
                sentiment = "Neutral"
                score = 0.0
                surprise_desc = "exactly inline with expectations"
            else:
                if higher_is_bullish:
                    if diff > 0:
                        sentiment = "Bullish"
                        # Cap score at 1.0, scale based on surprise
                        score = min(1.0, max(0.1, abs(surprise_pct) / 10.0))
                        surprise_desc = f"better than forecast by +{diff:.2f}"
                    else:
                        sentiment = "Bearish"
                        score = max(-1.0, min(-0.1, -abs(surprise_pct) / 10.0))
                        surprise_desc = f"worse than forecast by {diff:.2f}"
                else:
                    if diff < 0:
                        # Negative metric (e.g. unemployment) went down -> Bullish!
                        sentiment = "Bullish"
                        score = min(1.0, max(0.1, abs(surprise_pct) / 10.0))
                        surprise_desc = f"better than forecast (decreased by {abs(diff):.2f})"
                    else:
                        sentiment = "Bearish"
                        score = max(-1.0, min(-0.1, -abs(surprise_pct) / 10.0))
                        surprise_desc = f"worse than forecast (increased by +{diff:.2f})"
        else:
            sentiment = "Neutral"
            score = 0.0
            surprise_desc = "released (no forecast available)"
    else:
        sentiment = "Neutral"
        score = 0.0
        surprise_desc = "pending release"
        
    # Scale score to exact float precision
    score = round(score, 2)
    
    # Asset lists
    usd_pairs = ["EUR/USD", "GBP/USD", "USD/JPY", "USD/CAD", "Gold (XAU/USD)", "DXY (US Dollar Index)"]
    eur_pairs = ["EUR/USD", "EUR/GBP", "EUR/JPY", "EUR/CHF"]
    gbp_pairs = ["GBP/USD", "EUR/GBP", "GBP/JPY", "GBP/CHF"]
    aud_pairs = ["AUD/USD", "AUD/NZD", "AUD/JPY"]
    cad_pairs = ["USD/CAD", "CAD/JPY"]
    jpy_pairs = ["USD/JPY", "EUR/JPY", "GBP/JPY"]
    
    pairs_map = {
        "USD": usd_pairs,
        "EUR": eur_pairs,
        "GBP": gbp_pairs,
        "AUD": aud_pairs,
        "CAD": cad_pairs,
        "JPY": jpy_pairs
    }
    
    impacted_assets = pairs_map.get(currency, [f"{currency}/USD", f"GBP/{currency}", f"{currency}/JPY"])
    
    # Volatility rating
    volatility = "Low"
    if impact == "High":
        volatility = "Extreme" if sentiment in ["Bullish", "Bearish"] and abs(score) > 0.4 else "High"
    elif impact == "Medium":
        volatility = "Medium"
        
    return {
        "sentiment": sentiment,
        "score": score,
        "surprise_pct": round(surprise_pct, 2),
        "surprise_desc": surprise_desc,
        "impacted_assets": impacted_assets,
        "volatility": volatility,
        "higher_is_bullish": higher_is_bullish
    }

def generate_report_fallback(event, nlp_res):
    """
    Generates a structured, rich AI economic report when no Gemini API key is available.
    """
    sentiment = nlp_res["sentiment"]
    score = nlp_res["score"]
    surprise_desc = nlp_res["surprise_desc"]
    volatility = nlp_res["volatility"]
    assets = ", ".join(nlp_res["impacted_assets"])
    
    # Technical playbook generation based on sentiment
    if sentiment == "Bullish":
        playbook = (
            f"1. Momentum Buy: Initiate long positions on {event['currency']} currency pairs (or short on counters like EUR/USD if {event['currency']} is USD).\n"
            f"2. Retracement Entry: Look for the first 5-minute pullback to the 20 EMA for a high-probability entry.\n"
            f"3. Stop Loss: Place stops tight, below the pre-release consolidation range.\n"
            f"4. Take Profit: Targets should be set at major daily resistance levels or standard average true range (ATR) targets."
        )
        executive_summary = (
            f"The release of '{event['event']}' for {event['currency']} came in {surprise_desc}. This represents a strong expansionary signal, exceeding market consensus. "
            f"As a result, we expect immediate buying pressure on {event['currency']} assets as institutional traders adjust their monetary projections."
        )
    elif sentiment == "Bearish":
        playbook = (
            f"1. Momentum Sell: Initiate short positions on {event['currency']} currency pairs (or long on counters like EUR/USD if {event['currency']} is USD).\n"
            f"2. Retracement Entry: Wait for a temporary relief bounce to the 9 EMA on the 1-minute chart before executing short orders.\n"
            f"3. Stop Loss: Protect positions with stops just above the spike highs created during the news release.\n"
            f"4. Take Profit: Exit at the next key psychological round-number or recent weekly support levels."
        )
        executive_summary = (
            f"The release of '{event['event']}' for {event['currency']} was disappointing, coming in {surprise_desc}. This contractionary data indicates economic headwind. "
            f"Traders are actively pricing in weaker growth prospects, leading to immediate depreciation risks for the {event['currency']}."
        )
    else:
        playbook = (
            "1. Range-Bound Play: Expect choppy, sideways consolidation. Avoid chasing breakouts as they are likely to fail.\n"
            "2. Grid Trading: Suitable environment for mean-reversion and grid strategies near daily pivots.\n"
            "3. Wait and Watch: The risk-to-reward ratio is low. Recommend standing aside and monitoring other news releases."
        )
        executive_summary = (
            f"The release of '{event['event']}' for {event['currency']} was {surprise_desc}. Since the figures align closely with consensus, "
            "market participants have already priced in this event. No major structural shift in monetary policy expectations is expected from this release."
        )
        
    report = f"""# NYN AI MARKET BRIEF: {event['event'].upper()} ({event['currency']})
**Date/Time:** {event['date']} {event['time']}
**Source:** Forex Factory Calendar
**AI Sentiment:** {sentiment} (Score: {score:+.2f})
**Volatility Risk:** {volatility}

## 1. EXECUTIVE SUMMARY
{executive_summary}

## 2. NLP SENTIMENT & DEVIATION
- **Actual:** `{event['actual'] or 'Pending'}` vs **Forecast:** `{event['forecast'] or 'N/A'}` (Previous: `{event['previous'] or 'N/A'}`)
- **Surprise Deviation:** The release was {surprise_desc}.
- **NLP Score Analysis:** The financial NLP analyzer mapped this event to a **{score:+.2f}** score. This shows that the market surprise is {sentiment.lower()} and will skew capital flows into {event['currency']} denominated positions in the short term.

## 3. MARKET IMPACT & ASSETS AFFECTED
- **Primary Assets:** {assets}
- **Volatility Outlook:** The {volatility} volatility index suggests that spreads will widen significantly. High-frequency algorithms will dominate the first 1-3 minutes of the release. We recommend waiting for 5 minutes for the 'smart money' distribution phase before taking positions.

## 4. TRADER PLAYBOOK & EXECUTION GUIDE
{playbook}

---
*Disclaimer: Generated by NYN Agentic Quant AI. Algorithmic news trading carries high risk. Past performance does not guarantee future results.*
"""
    return report.strip()

def analyze_news_item(event, gemini_key=None):
    """
    Analyzes the news event using NLP. If gemini_key is provided, calls Google Gemini API.
    Otherwise, generates a highly structured fallback markdown report.
    Returns: (nlp_results_dict, markdown_report_str)
    """
    # Run core NLP calculations
    nlp_res = analyze_event_nlp(event)
    
    if not gemini_key or gemini_key.strip() == "":
        report = generate_report_fallback(event, nlp_res)
        return nlp_res, report
        
    # Gemini API call
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={gemini_key}"
    headers = {"Content-Type": "application/json"}
    
    prompt = f"""
You are NYN (Know Your News), a sophisticated agentic quant AI assistant for professional forex traders.
Analyze the following economic calendar news event and create an extremely detailed, professional, and actionable markdown trading brief.

Event Details:
- Currency: {event['currency']}
- Event Name: {event['event']}
- Date & Time: {event['date']} {event['time']}
- Impact Level: {event['impact']}
- Actual: {event['actual'] or 'Pending'}
- Forecast: {event['forecast'] or 'N/A'}
- Previous: {event['previous'] or 'N/A'}

NLP Calculations Done Locally:
- Sentiment: {nlp_res['sentiment']}
- Surprise Score: {nlp_res['score']} (Range is -1.0 Bearish to +1.0 Bullish)
- Surprise Details: {nlp_res['surprise_desc']}
- Volatility: {nlp_res['volatility']}
- Impacted Assets: {', '.join(nlp_res['impacted_assets'])}

Write a professional report using the following structure:
# NYN AI MARKET BRIEF: [EVENT NAME] ([CURRENCY])
**Date/Time:** [Date/Time]
**AI Sentiment:** [Bullish/Bearish/Neutral] (Score: [Score])
**Volatility Risk:** [Low/Medium/High/Extreme]

## 1. EXECUTIVE SUMMARY
[Write a sharp, 2-3 sentence financial summary explaining what happened and the immediate reaction.]

## 2. NLP SENTIMENT & DEVIATION
- **Actual:** [Actual Value] vs **Forecast:** [Forecast Value] (Previous: [Previous Value])
- **Surprise Deviation:** Explain the mathematical surprise and what it implies for the currency's central bank rate path.
- **NLP Score Analysis:** Interpret the surprise score of {nlp_res['score']}.

## 3. MARKET IMPACT & ASSETS AFFECTED
- **Primary Assets:** [Pairs like EUR/USD, USD/JPY, etc.]
- **Volatility Outlook:** Analyze the expected pip range expansion (e.g. 30-50 pips, 80-100 pips) and caution traders about liquidity issues, spreads, or slippage.

## 4. TRADER PLAYBOOK & EXECUTION GUIDE
Provide concrete tactical instructions for:
- Momentum trading (first 60 seconds)
- Retracement trading (5-15 minutes post-news)
- Risk management parameters (stop loss placement, take profit levels)

Do not add generic filler. Keep it technical and geared towards professional quantitative traders.
"""
    
    payload = {
        "contents": [
            {
                "parts": [
                    {"text": prompt}
                ]
            }
        ]
    }
    
    try:
        logger.info(f"Sending request to Gemini API for event: {event['event']}...")
        response = requests.post(url, json=payload, headers=headers, timeout=15)
        if response.status_code == 200:
            res_json = response.json()
            # Extract content from response
            parts = res_json.get("contents", [{}])[0].get("parts", [{}])
            if parts and "text" in parts[0]:
                report = parts[0]["text"]
                logger.info("Successfully generated report using Gemini API")
                return nlp_res, report
                
        logger.warning(f"Gemini API returned error code {response.status_code}. Details: {response.text}")
    except Exception as e:
        logger.exception(f"Error calling Gemini API: {e}")
        
    # Fallback to local report if Gemini API fails
    logger.info("Using local template fallback report")
    report = generate_report_fallback(event, nlp_res)
    return nlp_res, report
