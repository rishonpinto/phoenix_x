import os
import smtplib
from email.message import EmailMessage


def send_alert(station, message):
    """Uses SMTP if SMTP_HOST is set, otherwise prints to the console."""
    host = os.getenv("SMTP_HOST")
    if not host:
        print(f"[ALERT to {station['name']} {station['phone']}] {message}")
        return
    msg = EmailMessage()
    msg["Subject"] = f"Wildfire alert: {station['name']}"
    msg["From"] = os.getenv("ALERT_FROM", "alerts@example.com")
    msg["To"] = os.getenv("ALERT_TO_" + station["name"].replace(" ", "_").upper(), "")
    msg.set_content(message)
    with smtplib.SMTP(host, int(os.getenv("SMTP_PORT", "587"))) as server:
        server.starttls()
        server.login(os.getenv("SMTP_USER", ""), os.getenv("SMTP_PASS", ""))
        server.send_message(msg)
