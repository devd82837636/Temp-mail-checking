"""Extra free providers: Mail.gw, DropMail.me, Maildrop.cc and TempMail.lol (needs a free account key: TEMPMAIL_LOL_KEY).

Every HTTP call goes through P.http, so rate limits + health tracking apply automatically."""
import hashlib
import json
import random
import time

from .. import config
from . import providers as P
from .base import Mail, MailError, Mailbox, Provider
from .providers import MailTm
from .textutil import extract_links, html_to_text, rand_str


def _local(username):
    return (username or "").split("@")[0]


def _q(value) -> str:
    """Safe GraphQL string literal."""
    return json.dumps(str(value))


# =====================================================================
# Mail.gw  (same API as Mail.tm, different servers + different domains)
# =====================================================================
class MailGw(MailTm):
    key = "mailgw"
    label = "📫 Mail.gw"
    BASE = "https://api.mail.gw"


# =====================================================================
# DropMail.me  (GraphQL, any 8+ char token, random addresses only)
# The session id is stored as the mailbox secret. A session lives 10 min
# after its last access - our poller touches it every few seconds.
# =====================================================================
class DropMail(Provider):
    key = "dropmail"
    label = "💧 DropMail"
    custom_names = False  # DropMail only hands out random names

    def __init__(self):
        self._domains = (0, [])

    @property
    def _url(self):
        return f"https://dropmail.me/api/graphql/{config.DROPMAIL_TOKEN}"

    async def _gql(self, query):
        res = await P.http("POST", self._url, json={"query": query})
        if not isinstance(res, dict) or (res.get("errors") and not res.get("data")):
            msg = ""
            try:
                msg = res["errors"][0]["message"]
            except Exception:
                pass
            raise MailError(f"DropMail error: {msg}"[:140])
        return res.get("data") or {}

    async def _domain_rows(self):
        ts, rows = self._domains
        if rows and time.time() - ts < 600:
            return rows
        data = await self._gql("query { domains { id name } }")
        rows = [x for x in data.get("domains") or [] if x.get("id") and x.get("name")]
        if not rows:
            raise MailError("DropMail has no domains right now")
        self._domains = (time.time(), rows)
        return rows

    async def domains(self):
        return [x["name"] for x in await self._domain_rows()]

    async def create(self, username=None):
        if username:
            raise MailError(
                "DropMail gives random addresses only. Use /new without a name, or pick another provider."
            )
        dom = random.choice(await self._domain_rows())
        data = await self._gql(
            "mutation { introduceSession(input: {withAddress: true, domainId: %s}) "
            "{ id addresses { address } } }" % _q(dom["id"])
        )
        s = data.get("introduceSession") or {}
        addrs = s.get("addresses") or []
        if not s.get("id") or not addrs:
            raise MailError("DropMail could not create an address. Try again.")
        return Mailbox(str(addrs[0]["address"]).lower(), self.key, s["id"])

    async def fetch(self, box, known, with_files=False):
        data = await self._gql(
            "query { session(id: %s) { mails { id fromAddr headerFrom headerSubject receivedAt text html } } }"
            % _q(box.secret)
        )
        s = data.get("session")
        if not s:
            raise MailError("DropMail session expired")
        out = []
        for m in s.get("mails") or []:
            uid = str(m.get("id") or "")
            if not uid or uid in known:
                continue
            html_src = m.get("html") or ""
            body = (m.get("text") or "").strip() or html_to_text(html_src)
            out.append(
                Mail(
                    uid=uid,
                    sender=str(m.get("headerFrom") or m.get("fromAddr") or ""),
                    subject=str(m.get("headerSubject") or ""),
                    body=body,
                    date=str(m.get("receivedAt") or ""),
                    links=extract_links(html_src or body),
                )
            )
        return out


# =====================================================================
# Maildrop.cc  (GraphQL, no key, PUBLIC inbox - anyone can read it)
# =====================================================================
class Maildrop(Provider):
    key = "maildrop"
    label = "📭 Maildrop"
    URL = "https://api.maildrop.cc/graphql"
    DOMAIN = "maildrop.cc"

    async def domains(self):
        return [self.DOMAIN]

    async def create(self, username=None):
        local = (_local(username) or rand_str(10)).lower()
        return Mailbox(f"{local}@{self.DOMAIN}", self.key)

    async def _gql(self, query):
        res = await P.http("POST", self.URL, json={"query": query})
        if not isinstance(res, dict) or (res.get("errors") and not res.get("data")):
            raise MailError("Maildrop error")
        return res.get("data") or {}

    async def fetch(self, box, known, with_files=False):
        mb = box.address.split("@")[0]
        data = await self._gql(
            "query { inbox(mailbox: %s) { id headerfrom mailfrom subject date } }" % _q(mb)
        )
        out = []
        for item in data.get("inbox") or []:
            uid = str(item.get("id") or "")
            if not uid or uid in known:
                continue
            full = (
                await self._gql("query { message(mailbox: %s, id: %s) { id data html } }" % (_q(mb), _q(uid)))
            ).get("message") or {}
            html_src = full.get("html") or ""
            body = (full.get("data") or "").strip() or html_to_text(html_src)
            out.append(
                Mail(
                    uid=uid,
                    sender=str(item.get("headerfrom") or item.get("mailfrom") or ""),
                    subject=str(item.get("subject") or ""),
                    body=body,
                    date=str(item.get("date") or ""),
                    links=extract_links(html_src or body),
                )
            )
        return out


# =====================================================================
# TempMail.lol  (since 26 Nov an account key is required -> set TEMPMAIL_LOL_KEY to enable)
# =====================================================================
class TempMailLol(Provider):
    key = "tempmaillol"
    label = "🗳 TempMail.lol"
    BASE = "https://api.tempmail.lol/v2"

    def available(self):
        return bool((config.TEMPMAIL_LOL_KEY or "").strip())

    def _headers(self):
        return {"Authorization": f"Bearer {(config.TEMPMAIL_LOL_KEY or '').strip()}"}

    async def create(self, username=None):
        body = {"prefix": _local(username)} if username else {}
        try:
            d = await P.http(
                "POST", f"{self.BASE}/inbox/create", json=body, headers=self._headers(), ok=(200, 201)
            )
        except P.HttpError as e:
            if e.status in (401, 403):
                raise MailError("TempMail.lol refused the request (key invalid, or a custom name needs a paid key).")
            if e.status == 429:
                raise MailError("TempMail.lol is busy. Try again in a minute.")
            raise MailError(f"TempMail.lol error ({e.status})")
        addr, tok = (d or {}).get("address"), (d or {}).get("token")
        if not addr or not tok:
            raise MailError("TempMail.lol did not return an address.")
        return Mailbox(str(addr).lower(), self.key, tok)

    async def fetch(self, box, known, with_files=False):
        d = await P.http(
            "GET", f"{self.BASE}/inbox", params={"token": box.secret}, headers=self._headers()
        )
        out = []
        for m in (d or {}).get("emails") or []:
            sender = str(m.get("from") or m.get("sender") or "")
            subject = str(m.get("subject") or "")
            date = str(m.get("date") or "")
            uid = hashlib.md5(f"{date}|{sender}|{subject}".encode()).hexdigest()
            if uid in known:
                continue
            html_src = m.get("html") or ""
            body = (m.get("body") or "").strip() or html_to_text(html_src)
            out.append(
                Mail(uid=uid, sender=sender, subject=subject, body=body, date=date,
                     links=extract_links(html_src or body))
            )
        return out
