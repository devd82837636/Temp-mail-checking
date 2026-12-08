"""catchmail.io - free open API, no key (1 request/second per IP).

Catchmail has no domain-list endpoint: catchmail.io always works, and any domain of yours whose
MX record points to smtp.catchmail.io works too. Put those in CATCHMAIL_DOMAINS (comma separated)."""
import random

from .. import config
from . import providers as P
from .base import Mail, Mailbox, Provider
from .textutil import extract_links, html_to_text, rand_str


class Catchmail(Provider):
    key = "catchmail"
    label = "📪 Catchmail"
    BASE = "https://api.catchmail.io"

    async def domains(self):
        return list(config.CATCHMAIL_DOMAINS)

    async def create(self, username=None):
        local = (username or "").split("@")[0] or rand_str(10)
        domain = random.choice(config.CATCHMAIL_DOMAINS)
        if username and "@" in username:
            wanted = username.split("@", 1)[1].lower()
            if wanted in config.CATCHMAIL_DOMAINS:
                domain = wanted
        return Mailbox(f"{local}@{domain}".lower(), self.key)

    async def fetch(self, box, known, with_files=False):
        data = await P.http("GET", f"{self.BASE}/api/v1/mailbox", params={"address": box.address})
        out = []
        for item in (data or {}).get("messages") or []:
            uid = str(item.get("id") or "")
            if not uid or uid in known:
                continue
            d = await P.http(
                "GET", f"{self.BASE}/api/v1/message/{uid}", params={"mailbox": box.address}
            )
            body = d.get("body")
            text = html_src = ""
            if isinstance(body, dict):
                text, html_src = body.get("text") or "", body.get("html") or ""
            elif isinstance(body, str):
                text = body
            text = text.strip() or html_to_text(html_src)
            atts = []
            for a in d.get("attachments") or []:
                blob = None
                if with_files and a.get("size", 0) <= P.MAX_FILE and a.get("download_url"):
                    try:
                        blob = await P.http("GET", self.BASE + a["download_url"], raw=True)
                    except Exception:
                        pass
                atts.append((a.get("filename", "file"), blob))
            out.append(
                Mail(
                    uid=uid,
                    sender=str(d.get("from") or item.get("from") or ""),
                    subject=str(d.get("subject") or item.get("subject") or ""),
                    body=text,
                    date=str(d.get("date") or ""),
                    attachments=atts,
                    links=extract_links(html_src or text),
                )
            )
        return out
