"""Deliver a run: the HTML digest + CSV by email (SMTP), and a short push to the phone (ntfy).

All settings come from the environment (GitHub Secrets in Actions); any that are missing just skip that
channel, so a run never fails because a notification could not be sent.

  SMTP_HOST, SMTP_PORT (465 = SSL, 587 = STARTTLS), SMTP_USER, SMTP_PASSWORD, MAIL_TO (comma-separated),
  MAIL_FROM (default SMTP_USER)
  NTFY_TOPIC (a long random topic name: anyone who knows it can read it), NTFY_SERVER (default https://ntfy.sh),
  NTFY_TOKEN (only for a protected topic or a self-hosted server)
"""
from __future__ import annotations

import os
import smtplib
import ssl
import urllib.request
from email.message import EmailMessage
from pathlib import Path


def send_email(subject: str, html_path: Path, attachments: list[Path]) -> str:
    host, user, pw, to = (os.environ.get(k, "").strip() for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "MAIL_TO"))
    if not (host and user and pw and to):
        return "email: SMTP_HOST/SMTP_USER/SMTP_PASSWORD/MAIL_TO not all set - not sent"
    port = int(os.environ.get("SMTP_PORT", "465") or 465)
    msg = EmailMessage()
    msg["Subject"], msg["From"] = subject, os.environ.get("MAIL_FROM", "").strip() or user
    msg["To"] = ", ".join(a.strip() for a in to.split(",") if a.strip())
    msg.set_content("This digest is HTML. Open it in a mail client that shows HTML, or open the attached CSV.")
    msg.add_alternative(html_path.read_text(encoding="utf-8"), subtype="html")
    for p in attachments:
        if p.exists():
            msg.add_attachment(p.read_bytes(), maintype="text", subtype="csv", filename=p.name)
    try:
        if port == 465:
            with smtplib.SMTP_SSL(host, port, context=ssl.create_default_context(), timeout=60) as s:
                s.login(user, pw)
                s.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=60) as s:
                s.starttls(context=ssl.create_default_context())
                s.login(user, pw)
                s.send_message(msg)
    except Exception as e:  # noqa: BLE001 - report, never crash the run
        return f"email: not sent ({type(e).__name__}: {e})"
    return f"email: sent to {len(msg['To'].split(','))} recipient(s)"


def send_ntfy(title: str, message: str, click: str = "", priority: str = "default", tags: str = "") -> str:
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not topic:
        return "ntfy: NTFY_TOPIC not set - not sent"
    server = (os.environ.get("NTFY_SERVER", "").strip() or "https://ntfy.sh").rstrip("/")
    headers = {"Title": title.encode("utf-8").decode("latin-1", "replace"), "Priority": priority}
    if tags:
        headers["Tags"] = tags
    if click:
        headers["Click"] = click
    if os.environ.get("NTFY_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['NTFY_TOKEN']}"
    try:
        req = urllib.request.Request(f"{server}/{topic}", data=message.encode("utf-8"), headers=headers)
        with urllib.request.urlopen(req, timeout=30) as r:
            return f"ntfy: sent ({r.status})"
    except Exception as e:  # noqa: BLE001
        return f"ntfy: not sent ({e})"
