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
SUPPORT_USERNAME = os.getenv("SUPPORT_USERNAME", "")  # e.g. @yourname
FORCE_JOIN = os.getenv("FORCE_JOIN", "").strip()  # e.g. @yourchannel (bot must be admin there)

# ---- payments ----
UPI_ID = os.getenv("UPI_ID", "yourname@upi")
UPI_NAME = os.getenv("UPI_NAME", "Your Name")

# ---- own domain (Cloudflare Email Routing -> Worker -> /inbound) ----
OWN_DOMAINS = [d.lower() for d in _list("OWN_DOMAINS")]
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "")

# ---- free / premium limits ----
FREE_MAX_ADDRESSES = _int("FREE_MAX_ADDRESSES", 3)  # active at the same time
FREE_DAILY_ADDRESSES = _int("FREE_DAILY_ADDRESSES", 3)  # new addresses per 24 hours
FREE_EXPIRY_MIN = _int("FREE_EXPIRY_MIN", 60)
FREE_DAILY_MAILS = _int("FREE_DAILY_MAILS", 10)
FREE_CUSTOM_DAYS = _int("FREE_CUSTOM_DAYS", 30)  # one custom name per this many days
FREE_EXTENDS = _int("FREE_EXTENDS", 1)
FREE_EXTEND_MIN = _int("FREE_EXTEND_MIN", 30)
PREMIUM_MAX_ADDRESSES = _int("PREMIUM_MAX_ADDRESSES", 50)
PREMIUM_EXPIRY_HOURS = _int("PREMIUM_EXPIRY_HOURS", 720)  # 30 days
REF_REWARD_DAYS = _int("REF_REWARD_DAYS", 3)  # 0 disables referral rewards
REF_MAX = _int("REF_MAX", 30)

# ---- extra mail providers ----
# DropMail.me: any token of 8+ characters works ("web_" + random text is the usual form)
DROPMAIL_TOKEN = os.getenv("DROPMAIL_TOKEN", "web_tempmail_bot_free").strip()
# TempMail.lol: free API key from tempmail.lol (empty = provider stays hidden)
TEMPMAIL_LOL_KEY = os.getenv("TEMPMAIL_LOL_KEY", "").strip()

CATCHMAIL_DOMAINS = _list("CATCHMAIL_DOMAINS") or ["catchmail.io"]
# ---- polling / backup ----
POLL_TICK = _int("POLL_TICK", 5)  # seconds; premium polled every tick, free every 3rd
BACKUP_HOURS = _int("BACKUP_HOURS", 6)


# ---- IMAP accounts used for Gmail / Outlook / Hotmail aliases ----
def _acc(prefix, host):
    user = os.getenv(f"{prefix}_USER", "").strip().lower()
    pw = os.getenv(f"{prefix}_PASSWORD", "").strip()
    if prefix == "GMAIL":
        pw = pw.replace(" ", "")  # app passwords are shown with spaces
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
