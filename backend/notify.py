"""Email / Google Chat helpers. Falls back to files / console so demos work offline."""
import os
import smtplib
import json
import time
import urllib.request
from email.mime.text import MIMEText
import config


def send_email(to, subject, html):
    if config.SMTP_HOST:
        msg = MIMEText(html, "html")
        msg["Subject"], msg["From"], msg["To"] = subject, config.MAIL_FROM, to
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=15) as s:
            s.starttls()
            if config.SMTP_USER:
                s.login(config.SMTP_USER, config.SMTP_PASSWORD)
            s.sendmail(config.MAIL_FROM, [to], msg.as_string())
        return "smtp"
    os.makedirs(config.OUTBOX_DIR, exist_ok=True)
    safe = "".join(c if c.isalnum() else "_" for c in to)
    path = os.path.join(config.OUTBOX_DIR, f"{int(time.time()*1000)}_{safe}.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"<!-- To: {to} | Subject: {subject} -->\n{html}")
    print(f"[mail:outbox] {subject} -> {to} ({os.path.basename(path)})")
    return "outbox"


def send_chat(text):
    if not config.GCHAT_WEBHOOK_URL:
        print(f"[gchat:console] {text}")
        return "console"
    req = urllib.request.Request(config.GCHAT_WEBHOOK_URL, data=json.dumps({"text": text}).encode(),
                                 headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=15).read()
    return "gchat"


def add_notification(db, user_id, message, kind="info"):
    db.execute("INSERT INTO notifications(user_id,message,kind) VALUES(?,?,?)", (user_id, message, kind))
