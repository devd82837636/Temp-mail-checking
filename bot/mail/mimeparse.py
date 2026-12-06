"""Parse raw RFC822 mail (from IMAP or the Cloudflare webhook) into a Mail object."""
import email
import hashlib
from email import policy
from email.utils import getaddresses

from .base import Mail
from .textutil import extract_links, html_to_text

MAX_ATT = 5 * 1024 * 1024
RCPT_HEADERS = (
    "To", "Cc", "Delivered-To", "X-Original-To", "X-Forwarded-To", "X-Envelope-To", "Envelope-To",
)


def _content(part) -> str:
    try:
        return part.get_content()
    except Exception:
        return (part.get_payload(decode=True) or b"").decode("utf-8", "replace")


def parse_mime(raw: bytes) -> Mail:
    msg = email.message_from_bytes(raw, policy=policy.default)
    plain = msg.get_body(preferencelist=("plain",))
    htmlp = msg.get_body(preferencelist=("html",))
    html_src = _content(htmlp) if htmlp is not None else ""
    body = _content(plain) if plain is not None else ""
    if not body.strip():
        body = html_to_text(html_src)

    atts = []
    for part in msg.iter_attachments():
        data = part.get_payload(decode=True) or b""
        atts.append((part.get_filename() or "file", data if len(data) <= MAX_ATT else None))

    rcpts = []
    for h in RCPT_HEADERS:
        try:
            vals = [str(v) for v in msg.get_all(h, [])]
            for _, addr in getaddresses(vals):
                addr = addr.strip().lower()
                if addr and addr not in rcpts:
                    rcpts.append(addr)
        except Exception:
            continue

    uid = str(msg.get("Message-ID") or "").strip() or hashlib.md5(raw).hexdigest()
    return Mail(
        uid=uid[:200],
        sender=str(msg.get("From", "")),
        subject=str(msg.get("Subject", "")),
        body=body.strip(),
        date=str(msg.get("Date", "")),
        attachments=atts,
        links=extract_links(html_src or body),
        recipients=rcpts,
    )
