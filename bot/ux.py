"""Small helpers that make the bot look polished: friendly errors and retry buttons."""
import re

from aiogram.types import InlineKeyboardButton as Btn
from aiogram.types import InlineKeyboardMarkup as Kb

_TECH = re.compile(r"HTTP \d{3}|\[cloudflare\]|\[caddy\]|\[nginx\]|Cannot connect|timed? ?out|Traceback|ssl|Errno", re.I)


def friendly(text: str) -> str:
    """Raw provider errors (HTTP 403 [cloudflare] ...) are for the admin log, not for users."""
    text = (text or "").strip()
    if not text or _TECH.search(text):
        return "This mail service is busy right now. Please try again, or use ⚡ Auto."
    return text


def retry_kb(provider: str, username: str = "") -> Kb:
    rows = []
    if provider and provider != "auto":
        rows.append([Btn(text="🔄 Try again", callback_data=f"new:{provider}:{username}")])
    rows.append([Btn(text="⚡ Try Auto", callback_data=f"new:auto:{username}")])
    return Kb(inline_keyboard=rows)
  
