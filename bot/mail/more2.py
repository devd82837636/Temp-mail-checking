"""GrabMail (no key) and Mailsac (free key, only 1,500 ops/month)."""
import os
import random

from . import providers as P
from .base import Mail, MailError, Mailbox, Provider
from .textutil import extract_links, html_to_text, rand_str


def _local(username):
    return (username or "").split("@")[0]


# =====================================================================
# GrabMail.io  (no key, public inbox, 60 req/min + 1000/day per IP)
# =====================================================================
class GrabMail(Provider):
    key = "grabmail"
    label = "🪝 GrabMail"
    BASE = "https://grabmail.io/api/v1"
    DOMAINS = ["grabmail.io", "mixozia.com", "linqmail.com"]

    async def domains(self):
        return list(self.DOMAINS)

    async def create(self, username=None):
        local = (_local(username) or rand_str(10)).lower()
        return Mailbox(f"{local}@{random.choice(self.DOMAINS)}", self.key)

    async def fetch(self, box, known, with_files=False):
        lst = await P.http("GET", f"{self.BASE}/mailbox", params={"address": box.address})
        out = []
        for item in (lst or {}).get("messages") or []:
            uid = str(item.get("id") or "")
            if not uid or uid in known:
                continue
            d = await P.http("GET", f"{self.BASE}/message/{uid}", params={"mailbox": box.address})
            html_src = d.get("html") or ""
            body = (d.get("text") or "").strip() or html_to_text(html_src)
            out.append(
                Mail(
                    uid=uid,
                    sender=str(d.get("from") or item.get("from") or ""),
                    subject=str(d.get("subject") or item.get("subject") or ""),
                    body=body,
                    date=str(d.get("date") or item.get("date") or ""),
                    links=extract_links(html_src or body),
                )
            )
        return out


# =====================================================================
# Mailsac  (free key = only 1,500 operations / month, public inbox)
# Each poll = 1 op, each mail body = 1 more op. Use it by hand, not in Auto.
# =====================================================================
class Mailsac(Provider):
    key = "mailsac"
    label = "📮 Mailsac"
    BASE = "https://mailsac.com/api"
    DOMAIN = "mailsac.com"

    def available(self):
        return bool(os.getenv("MAILSAC_KEY", "").strip())

    def _h(self):
        return {"Mailsac-Key": os.getenv("MAILSAC_KEY", "").strip()}

    async def domains(self):
        return [self.DOMAIN]

    async def create(self, username=None):
        local = (_local(username) or rand_str(10)).lower()
        return Mailbox(f"{local}@{self.DOMAIN}", self.key)

    async def fetch(self, box, known, with_files=False):
        lst = await P.http("GET", f"{self.BASE}/addresses/{box.address}/messages", headers=self._h())
        out = []
        for m in lst or []:
            uid = str(m.get("_id") or "")
            if not uid or uid in known:
                continue
            raw = await P.http(
                "GET", f"{self.BASE}/text/{box.address}/{uid}", headers=self._h(), raw=True
            )
            body = (raw or b"").decode("utf-8", "replace").strip()
            frm = m.get("from") or []
            if isinstance(frm, list) and frm and isinstance(frm[0], dict):
                sender = f"{frm[0].get('name', '')} <{frm[0].get('address', '')}>".strip()
            else:
                sender = str(frm)
            out.append(
                Mail(
                    uid=uid,
                    sender=sender,
                    subject=str(m.get("subject") or ""),
                    body=body,
                    date=str(m.get("received") or ""),
                    links=extract_links(body),
                )
            )
        return out
