import html
import time
from email.utils import parseaddr

esc = html.escape


def left(ts) -> str:
    s = int(ts - time.time())
    if s <= 0:
        return "expired"
    d, s = divmod(s, 86400)
    h, s = divmod(s, 3600)
    m = s // 60
    if d:
        return f"{d}d {h}h"
    if h:
        return f"{h}h {m}m"
    return f"{max(m, 1)}m"


def short(s: str, n: int) -> str:
    s = (s or "").replace("\n", " ").strip()
    return s if len(s) <= n else s[: n - 1] + "…"


def sender_name(s: str) -> str:
    name, addr = parseaddr(s or "")
    return name or addr or (s or "unknown")


def fit(header: str, body: str, max_body: int = 3000, limit: int = 3900) -> str:
    """Escape + trim so the final Telegram message never exceeds the 4096 limit."""
    body = (body or "")[:max_body]
    while True:
        text = header + esc(body)
        if len(text) <= limit or not body:
            return text
        body = body[: int(len(body) * 0.8)]


def mail_text(address, sender, subject, date, otp, body, new=False, max_body=3000) -> str:
    title = "📩 <b>New mail</b>" if new else "✉️ <b>Mail</b>"
    header = (
        f"{title}\n<b>{esc(subject or '(no subject)')}</b>\n"
        f"From: {esc(sender_name(sender))}\nTo: <code>{esc(address)}</code>\n"
    )
    if date:
        header += f"🕒 {esc(date[:40])}\n"
    if otp:
        header += f"\n🔑 OTP: <code>{esc(otp)}</code>\n"
    header += "\n"
    return fit(header, body, max_body)
