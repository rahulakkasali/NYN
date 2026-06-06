import smtplib
import os
import datetime
import logging
import re
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

logger = logging.getLogger("nyn.mailer")

def convert_markdown_to_simple_html(md_text):
    """
    Converts basic markdown headers, bold, bullet points, and code blocks
    into simple inline-styled HTML suitable for email client compatibility.
    """
    lines = md_text.split("\n")
    html_lines = []
    in_list = False
    in_code = False
    
    for line in lines:
        line_stripped = line.strip()
        
        # Code block
        if line_stripped.startswith("```"):
            if in_code:
                html_lines.append("</pre>")
                in_code = False
            else:
                html_lines.append("<pre style='background:#1a1d24; padding:12px; border-radius:6px; overflow-x:auto; color:#a5b4fc; border:1px solid #312e81;'>")
                in_code = True
            continue
            
        if in_code:
            html_lines.append(line)
            continue
            
        # Headers
        if line_stripped.startswith("# "):
            html_lines.append(f"<h1 style='color:#ffffff; font-family:sans-serif; border-bottom:1px solid #312e81; padding-bottom:8px; margin-top:24px;'>{line_stripped[2:]}</h1>")
            continue
        elif line_stripped.startswith("## "):
            html_lines.append(f"<h2 style='color:#c084fc; font-family:sans-serif; margin-top:20px; border-bottom:1px solid #1e1b4b; padding-bottom:4px;'>{line_stripped[3:]}</h2>")
            continue
        elif line_stripped.startswith("### "):
            html_lines.append(f"<h3 style='color:#a5b4fc; font-family:sans-serif; margin-top:16px;'>{line_stripped[4:]}</h3>")
            continue
            
        # Bullet points
        if line_stripped.startswith("- ") or line_stripped.startswith("* "):
            if not in_list:
                html_lines.append("<ul style='color:#cbd5e1; font-family:sans-serif; padding-left:20px;'>")
                in_list = True
            # Bold in bullet points
            item_text = line_stripped[2:]
            item_text = re_replace_bold(item_text)
            html_lines.append(f"<li style='margin-bottom:6px;'>{item_text}</li>")
            continue
        else:
            if in_list:
                html_lines.append("</ul>")
                in_list = False
                
        # Numbered list
        match_num = re.match(r"^(\d+)\.\s(.*)", line_stripped)
        if match_num:
            html_lines.append(f"<p style='color:#cbd5e1; font-family:sans-serif; margin:6px 0; padding-left:12px;'><b>{match_num.group(1)}.</b> {re_replace_bold(match_num.group(2))}</p>")
            continue
            
        # Regular paragraph
        if line_stripped == "":
            html_lines.append("<br/>")
        else:
            p_text = re_replace_bold(line_stripped)
            html_lines.append(f"<p style='color:#cbd5e1; font-family:sans-serif; line-height:1.6;'>{p_text}</p>")
            
    if in_list:
        html_lines.append("</ul>")
    if in_code:
        html_lines.append("</pre>")
        
    return "\n".join(html_lines)

def re_replace_bold(text):
    """
    Replaces **text** with <b>text</b>
    """
    import re
    # Simple regex bold replacement
    text = re.sub(r"\*\*(.*?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"`(.*?)`", r"<code style='background:#1e293b; color:#38bdf8; padding:2px 4px; border-radius:4px;'>\1</code>", text)
    return text

def send_trader_email(settings, event, report_md):
    """
    Sends news analysis report via email to the trader.
    If details are mock or fail, logs the output to a local text file and succeeds.
    Returns a dict with 'status' and 'detail'.
    """
    smtp_server = settings.get("smtp_server", "")
    smtp_port = settings.get("smtp_port", 587)
    username = settings.get("smtp_username", "")
    password = settings.get("smtp_password", "")
    sender_email = settings.get("sender_email", "")
    receiver_email = settings.get("receiver_email", "")
    
    # Validation checks
    is_mock = (
        not smtp_server or 
        not username or 
        not password or 
        password.lower() == "mock" or 
        "example.com" in receiver_email
    )
    
    subject = f"[NYN ALERT] {event.get('currency')} - {event.get('event')} ({event.get('impact')} Impact)"
    
    html_report = convert_markdown_to_simple_html(report_md)
    
    # Beautiful responsive wrapper template
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>{subject}</title>
    </head>
    <body style="background-color:#0b0d19; color:#cbd5e1; font-family:'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; padding:20px; margin:0;">
        <table align="center" border="0" cellpadding="0" cellspacing="0" width="100%" style="max-width:650px; background:#0f172a; border-radius:12px; border:1px solid #1e1b4b; overflow:hidden; box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.5);">
            <!-- Header -->
            <tr>
                <td style="background:linear-gradient(135deg, #1e1b4b, #311042); padding:24px 30px; text-align:center; border-bottom:2px solid #818cf8;">
                    <h1 style="color:#ffffff; font-size:24px; margin:0; letter-spacing:2px; font-weight:700;">NYN // KNOW YOUR NEWS</h1>
                    <p style="color:#cbd5e1; font-size:12px; margin:5px 0 0 0; letter-spacing:1px; text-transform:uppercase;">Agentic Quantitative AI News Engine</p>
                </td>
            </tr>
            <!-- Content -->
            <tr>
                <td style="padding:30px 40px;">
                    {html_report}
                </td>
            </tr>
            <!-- Footer -->
            <tr>
                <td style="background-color:#090d16; padding:20px; text-align:center; border-top:1px solid #1e293b;">
                    <p style="color:#64748b; font-size:11px; margin:0;">
                        This economic calendar alert was automatically generated by the NYN AI Agent.<br>
                        Forex Factory scraper active. Target address: {receiver_email}
                    </p>
                    <p style="color:#64748b; font-size:10px; margin:10px 0 0 0;">
                        © {datetime.datetime.now().year} NYN Intelligence. All Rights Reserved.
                    </p>
                </td>
            </tr>
        </table>
    </body>
    </html>
    """
    
    # If using simulation
    if is_mock:
        log_email_to_file(receiver_email, subject, html_content)
        return {
            "status": "simulated",
            "detail": "Logged brief to email_logs.txt (credentials not configured or mock password used)."
        }
        
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = f"NYN AI Agent <{sender_email}>" if sender_email else f"NYN AI Agent <{username}>"
        msg["To"] = receiver_email
        
        # Attach text and html versions
        part1 = MIMEText(report_md, "plain")
        part2 = MIMEText(html_content, "html")
        msg.attach(part1)
        msg.attach(part2)
        
        # Port selection
        port = int(smtp_port)
        if port == 465:
            server = smtplib.SMTP_SSL(smtp_server, port, timeout=10)
        else:
            server = smtplib.SMTP(smtp_server, port, timeout=10)
            server.starttls()
            
        server.login(username, password)
        server.sendmail(username, receiver_email, msg.as_string())
        server.quit()
        
        logger.info(f"Successfully sent news alert email to {receiver_email}")
        
        # Log to email_logs anyway so the user can verify in logs
        log_email_to_file(receiver_email, subject, html_content)
        
        return {
            "status": "sent",
            "detail": f"Email successfully sent via SMTP to {receiver_email}."
        }
    except Exception as e:
        logger.exception(f"SMTP error sending email: {e}")
        # Log to file as emergency fallback
        log_email_to_file(receiver_email, f"[FAILED SEND] {subject}", html_content)
        return {
            "status": "simulated",
            "detail": f"SMTP connection failed: {str(e)}. Fallback: email saved to email_logs.txt."
        }

def log_email_to_file(receiver, subject, html_content):
    """
    Appends the email contents to a local text log file.
    """
    log_path = "/Users/apple/Desktop/NYN/email_logs.txt"
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    # Strip HTML tags for clean text preview in log
    import re
    clean_text = re.sub(r"<[^>]+>", "", html_content)
    clean_text = re.sub(r"\n\s*\n+", "\n\n", clean_text) # remove excess blank lines
    
    log_entry = f"""
================================================================================
TIMESTAMP: {timestamp}
TO: {receiver}
SUBJECT: {subject}
================================================================================
{clean_text.strip()}
================================================================================
"""
    try:
        with open(log_path, "a") as f:
            f.write(log_entry)
        logger.info(f"Email content appended to {log_path}")
    except Exception as e:
        logger.error(f"Failed to log email to file: {e}")
