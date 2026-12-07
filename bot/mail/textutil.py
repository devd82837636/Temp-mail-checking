import html
import re
import secrets
import string

_ALPHA = string.ascii_lowercase
_ALNUM = string.ascii_lowercase + string.digits


def rand_str(n: int = 10) -> str:
    return secrets.choice(_ALPHA) + "".join(secrets.choice(_ALNUM) for _ in range(n - 1))


_INVISIBLE = re.compile(r"[\u200b-\u200f\u2028\u2029\u202a-\u202e\u2060-\u2064\ufeff\u034f\u00ad]")
_HTML_HINT = re.compile(
    r"(?i)<\s*/?\s*(?:!doctype|html|head|body|div|table|tr|td|p|br|span|style|a|img|center|font|"
    r"h[1-6]|ul|li|meta|title|strong|b)\b"
)


def html_to_text(s: str) -> str:
    if not s:
        return ""
    s = re.sub(r"(?s)<!--.*?-->", "", s)
    s = re.sub(r"(?is)<(script|style|head|title)\b[^>]*>.*?</\1>", "", s)
    s = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>|</h\d>|</li>", "\n", s)
    s = re.sub(r"(?s)<[^>]+>", "", s)
    s = html.unescape(s)
    s = re.sub(r"[ \t\xa0]+", " ", s)
    s = re.sub(r"\n\s*\n+", "\n\n", s)
    return s.strip()


def clean_body(s: str) -> str:
    """Always return readable plain text: converts HTML source, removes invisible junk."""
    s = s or ""
    if _HTML_HINT.search(s):
        s = html_to_text(s)
    s = _INVISIBLE.sub("", s)
    s = re.sub(r"[ \t\xa0]+\n", "\n", s)
    s = re.sub(r"\n\s*\n\s*\n+", "\n\n", s)
    return s.strip()


# ---------- OTP detection ----------
_OTP = [
    re.compile(
        r"(?i)(?:code|otp|pin|passcode|verification|verify|token)\D{0,40}?\b(\d{3}[- ]\d{3}|\d{4,8})\b"
    ),
    re.compile(
        r"(?i)\b(\d{4,8})\b\s*(?:is|=)\s*(?:your|the)\s*(?:[\w-]+\s+){0,2}?(?:code|otp|pin)\b"
    ),
]


def find_otp(*texts):
    for t in texts:
        if not t:
            continue
        for pat in _OTP:
            m = pat.search(t)
            if m:
                return re.sub(r"[- ]", "", m.group(1))
    return None


# ---------- verification links ----------
_URL = re.compile(r"https?://[^\s\"'<>)\]]+", re.I)
_GOOD = (
    "verify", "confirm", "activate", "activation", "reset", "token", "magic",
    "signin", "sign-in", "login", "auth", "validate",
)
_BAD = (
    "unsubscribe", "privacy", "terms", ".png", ".jpg", ".jpeg", ".gif", ".svg",
    "facebook.com", "twitter.com", "instagram.com", "linkedin.com", "youtube.com",
)


def extract_links(text: str, limit: int = 3):
    out = []
    for u in _URL.findall(html.unescape(text or "")):
        u = u.rstrip(".,;")
        low = u.lower()
        if len(u) > 500 or any(b in low for b in _BAD):
            continue
        if any(g in low for g in _GOOD) and u not in out:
            out.append(u)
        if len(out) >= limit:
            break
    return out
