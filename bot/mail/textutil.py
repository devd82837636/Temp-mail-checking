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
_NUM = r"(?<!\w)(\d{3}[- ]\d{3}|\d{4,8})(?![\w-])"
_KEY = r"\b(?:code|otp|pin|passcode|password|verification|verify|token)\b"
# (pattern, strict): strict = the text clearly says "this is the code"
_OTP = [
    (re.compile(rf"(?i){_KEY}\s*(?:is\b|:|=|-)\s*{_NUM}"), True),
    (re.compile(rf"(?i){_NUM}\s*(?:is|=)\s*(?:your|the)\s*(?:[\w-]+\s+){{0,2}}?(?:code|otp|pin|passcode)\b"), True),
    (re.compile(rf"(?i){_KEY}[^.\n]{{0,40}}?(?:\bis\b|:)\s*{_NUM}"), True),
    (re.compile(rf"(?i){_KEY}\D{{0,40}}?{_NUM}"), False),
]
_NOT_CODE = re.compile(r"(?i)(?:\b(?:zip|postal|post|area|country|promo|coupon|order|invoice|copyright)\b|©)")


def find_otp(*texts):
    for t in texts:
        if not t:
            continue
        for pat, strict in _OTP:
            pos = 0
            while m := pat.search(t, pos):
                pos = m.start() + 1
                num = re.sub(r"[- ]", "", m.group(1))
                around = t[max(0, m.start(1) - 14): m.start(1)]
                if _NOT_CODE.search(around):
                    continue
                if not strict and re.fullmatch(r"(?:19|20)\d\d", num):  # a year, not a code
                    continue
                return num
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
