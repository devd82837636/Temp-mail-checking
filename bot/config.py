"""All settings come from environment variables (see .env.example)."""
import os

try:
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # dotenv is optional
    pass


def _list(name):
    return [x.strip() for x in os.getenv(name, "").split(",") if x.strip()]


def _int(name, default):
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


# ---- core ----
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_IDS = [int(x) for x in _list("ADMIN_IDS") if x.lstrip("-").isdigit()]
DB_PATH = os.getenv("DB_PATH", "data/bot.db")
PORT = _int("PORT", 8080)
SUPPORT_USERNAME = os.getenv("SUPPORT_USERNAME", "")
FORCE_JOIN = os.getenv("FORCE_JOIN", "").strip()

# ---- payments ----
UPI_ID = os.getenv("UPI_ID", "yourname@upi")
UPI_NAME = os.getenv("UPI_NAME", "Your Name")

# ---- own domain (Cloudflare Email Routing -> Worker -> /inbound) ----
OWN_DOMAINS = [d.lower() for d in _list("OWN_DOMAINS")]
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "")

# ---- free / premium limits ----
FREE_MAX_ADDRESSES = _int("FREE_MAX_ADDRESSES", 3)
FREE_EXPIRY_MIN = _int("FREE_EXPIRY_MIN", 60)
FREE_DAILY_MAILS = _int("FREE_DAILY_MAILS", 20)
FREE_EXTENDS = _int("FREE_EXTENDS", 1)
FREE_EXTEND_MIN = _int("FREE_EXTEND_MIN", 30)
FREE_CREATE_PER_HOUR = _int("FREE_CREATE_PER_HOUR", 10)
PREMIUM_MAX_ADDRESSES = _int("PREMIUM_MAX_ADDRESSES", 50)
PREMIUM_EXPIRY_HOURS = _int("PREMIUM_EXPIRY_HOURS", 720)
REF_REWARD_DAYS = _int("REF_REWARD_DAYS", 1)
REF_MAX = _int("REF_MAX", 30)

# ---- polling / backup ----
POLL_TICK = _int("POLL_TICK", 5)
BACKUP_HOURS = _int("BACKUP_HOURS", 6)


# ---- IMAP accounts used for Gmail / Outlook / Hotmail aliases ----
def _acc(prefix, host):
    user = os.getenv(f"{prefix}_USER", "").strip().lower()
    pw = os.getenv(f"{prefix}_PASSWORD", "").strip()
    if prefix == "GMAIL":
        pw = pw.replace(" ", "")
    if user and pw and "@" in user:
        return {"user": user, "password": pw, "host": os.getenv(f"{prefix}_IMAP_HOST", host)}
    return None


ALIAS_ACCOUNTS = {
    k: v
    for k, v in {
        "gmail": _acc("GMAIL", "imap.gmail.com"),
        "outlook": _acc("OUTLOOK", "outlook.office365.com"),
        "hotmail": _acc("HOTMAIL", "outlook.office365.com"),
    }.items()
    if v
}
