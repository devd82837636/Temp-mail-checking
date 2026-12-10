"""More free providers: GrabMail, Mail123, Inboxes.com, TempMail.plus, MailForSpam, HarakiriMail, Mail.cx (no key),
Mailsac, Testmail.app and TempMailGrab (free key).

Field names are read tolerantly (several possible keys), so a small API difference does not crash the bot.
Every HTTP call goes through P.http, so rate limits + health tracking apply automatically."""
import base64
import hashlib
import os
import random
import re
import secrets
import time

from . import providers as P
from .base import Mail, MailError, Mailbox, Provider
from .textutil import extract_links, html_to_text, rand_str


def _local(username):
    return (username or "").split("@")[0]


def _g(d, *keys, default=""):
    if not isinstance(d, dict):
        return default
    for k in keys:
        v = d.get(k)
        if v not in (None, "", [], {}):
            return v
    return default


def _rows(d, *keys):
    if isinstance(d, list):
        return d
    if isinstance(d, dict):
        for k in keys:
            v = d.get(k)
            if isinstance(v, list):
                return v
    return []


def _sender(d):
    s = _g(d, "from", "from_mail", "sender", "f", "from_addr", "fromAddr")
    if isinstance(s, dict):
        return f"{s.get('name', '')} <{s.get('address') or s.get('email', '')}>".strip()
    name = _g(d, "from_name")
    return f"{name} <{s}>".strip() if name else str(s)


def _bodies(d):
    html = str(_g(d, "html", "body_html", "htmlBody", "html_sanitized"))
    text = str(_g(d, "text", "body_text", "textBody", "text_plain", "body")).strip()
    return (text or html_to_text(html)), html


def _mail(uid, item, detail=None, extra=""):
    d = {**(item or {}), **(detail or {})}
    body, html = _bodies(d)
    if extra:
        body = f"{body}\n\n{extra}".strip()
    return Mail(
        uid=str(uid),
        sender=_sender(d),
        subject=str(_g(d, "subject", "s", "headerSubject")),
        body=body,
        date=str(_g(d, "date", "created_at", "createdAt", "time", "ts", "received")),
        links=extract_links(html or body),
    )


# =====================================================================
# Mail123.fr  (no key, public inbox, 7 days) - GET /mailbox/new works
# =====================================================================
class Mail123(Provider):
    key = "mail123"
    label = "🔢 Mail123"
    BASE = "https://mail123.fr/api/v1"
    DOMAINS = ["mail123.fr", "mail456.fr", "mail789.fr", "mail1mail.com", "mail123.click", "mail123.pro"]

    async def domains(self):
        return list(self.DOMAINS)

    async def create(self, username=None):
        if username:
            return Mailbox(f"{_local(username).lower()}@{random.choice(self.DOMAINS)}", self.key)
        d = await P.http("GET", f"{self.BASE}/mailbox/new")
        addr = (d or {}).get("address")
        if not addr:
            raise MailError("Mail123 did not return an address.")
        return Mailbox(str(addr).lower(), self.key)

    async def fetch(self, box, known, with_files=False):
        d = await P.http("GET", f"{self.BASE}/mailbox/{box.address}/messages", params={"limit": 50})
        out = []
        for item in _rows(d, "messages", "data", "items", "emails"):
            uid = str(_g(item, "id", "uid", "message_id"))
            if not uid or uid in known:
                continue
            detail = None
            if not _g(item, "text", "html", "body_text", "body_html"):
                try:
                    detail = await P.http("GET", f"{self.BASE}/mailbox/{box.address}/messages/{uid}")
                except Exception:
                    pass
            out.append(_mail(uid, item, detail))
        return out


# =====================================================================
# Inboxes.com  (no key, public inbox) - /domain works (field "qdn")
# =====================================================================
class InboxesCom(Provider):
    key = "inboxes"
    label = "📥 Inboxes"
    BASE = "https://inboxes.com/api/v2"

    def __init__(self):
        self._domains = (0, [])

    async def _domain_list(self):
        ts, d = self._domains
        if d and time.time() - ts < 600:
            return d
        data = await P.http("GET", f"{self.BASE}/domain")
        d = [x["qdn"] for x in _rows(data, "domains") if isinstance(x, dict) and x.get("qdn")]
        if not d:
            raise MailError("Inboxes has no domain right now")
        self._domains = (time.time(), d)
        return d

    async def domains(self):
        return await self._domain_list()

    async def create(self, username=None):
        dom = random.choice(await self._domain_list())
        return Mailbox(f"{_local(username) or rand_str(10)}@{dom}".lower(), self.key)

    async def fetch(self, box, known, with_files=False):
        d = await P.http("GET", f"{self.BASE}/inbox/{box.address}")
        out = []
        for item in _rows(d, "msgs", "messages", "data", "items"):
            uid = str(_g(item, "uid", "id"))
            if not uid or uid in known:
                continue
            detail = None
            try:
                detail = await P.http("GET", f"{self.BASE}/message/{uid}")
            except Exception:
                pass
            out.append(_mail(uid, item, detail))
        return out


# =====================================================================
# TempMail.plus  (no key, public inbox; same API on all these domains)
# =====================================================================
class TempMailPlus(Provider):
    key = "tmplus"
    label = "➕ TempMail+"
    BASE = "https://tempmail.plus/api"
    DOMAINS = ["mailto.plus", "fexpost.com", "fexbox.org", "mailbox.in.ua", "rover.info",
               "chitthi.in", "fextemp.com", "any.pink", "merepost.com"]

    async def domains(self):
        return list(self.DOMAINS)

    async def create(self, username=None):
        return Mailbox(f"{_local(username) or rand_str(10)}@{random.choice(self.DOMAINS)}".lower(), self.key)

    async def fetch(self, box, known, with_files=False):
        d = await P.http("GET", f"{self.BASE}/mails", params={"email": box.address, "limit": 20, "epin": ""})
        out = []
        for item in _rows(d, "mail_list", "mails", "data"):
            uid = str(_g(item, "mail_id", "id"))
            if not uid or uid in known:
                continue
            detail = None
            try:
                detail = await P.http("GET", f"{self.BASE}/mails/{uid}", params={"email": box.address, "epin": ""})
            except Exception:
                pass
            out.append(_mail(uid, item, detail))
        return out


# =====================================================================
# MailForSpam.com  (no key, public inbox)
# =====================================================================
class MailForSpam(Provider):
    key = "mailforspam"
    label = "🗑 MailForSpam"
    BASE = "https://mailforspam.com/api"
    DOMAIN = "mailforspam.com"

    async def domains(self):
        return [self.DOMAIN]

    async def create(self, username=None):
        return Mailbox(f"{_local(username) or rand_str(10)}@{self.DOMAIN}".lower(), self.key)

    async def fetch(self, box, known, with_files=False):
        d = await P.http("GET", f"{self.BASE}/mailboxes/{box.address}/emails")
        out = []
        for item in _rows(d, "emails", "messages", "data", "items"):
            uid = str(_g(item, "id", "uid"))
            if not uid or uid in known:
                continue
            detail = None
            try:
                detail = await P.http("GET", f"{self.BASE}/mailboxes/{box.address}/emails/{uid}")
            except Exception:
                pass
            out.append(_mail(uid, item, detail))
        return out


# =====================================================================
# HarakiriMail.com  (no key, public inbox)
# =====================================================================
class HarakiriMail(Provider):
    key = "harakiri"
    label = "🔪 Harakiri"
    BASE = "https://harakirimail.com/api/v1"
    DOMAIN = "harakirimail.com"

    async def domains(self):
        return [self.DOMAIN]

    async def create(self, username=None):
        return Mailbox(f"{_local(username) or rand_str(10)}@{self.DOMAIN}".lower(), self.key)

    async def fetch(self, box, known, with_files=False):
        name = box.address.split("@")[0]
        d = await P.http("GET", f"{self.BASE}/inbox/{name}")
        out = []
        for item in _rows(d, "emails", "messages", "data", "items"):
            uid = str(_g(item, "id", "uid", "_id"))
            if not uid or uid in known:
                continue
            detail = None
            try:
                detail = await P.http("GET", f"{self.BASE}/email/{uid}")
            except Exception:
                pass
            out.append(_mail(uid, item, detail))
        return out


# =====================================================================
# Mail.cx  (no key: Mail.tm-style API under /api; account + bearer token; mail kept 1 hour)
# =====================================================================
class MailCx(Provider):
    key = "mailcx"
    label = "✖️ Mail.cx"
    BASE = "https://api.mail.cx/api"

    def __init__(self):
        self._domains = (0, [])

    async def _domain_list(self):
        ts, d = self._domains
        if d and time.time() - ts < 600:
            return d
        data = await P.http("GET", f"{self.BASE}/domains")
        d = []
        for x in _rows(data, "domains", "data", "items"):
            name = x if isinstance(x, str) else _g(x, "domain", "name")
            if name:
                d.append(str(name))
        if not d:
            raise MailError("Mail.cx has no domain right now")
        self._domains = (time.time(), d)
        return d

    async def domains(self):
        return await self._domain_list()

    async def create(self, username=None):
        dom = random.choice(await self._domain_list())
        addr = f"{_local(username) or rand_str(10)}@{dom}".lower()
        pw = secrets.token_urlsafe(12)
        try:
            d = await P.http("POST", f"{self.BASE}/accounts",
                             json={"address": addr, "password": pw}, ok=(200, 201))
        except P.HttpError as e:
            if e.status in (409, 422):
                raise MailError("That name is already taken on Mail.cx. Try another.")
            raise MailError(f"Mail.cx error ({e.status})")
        token = _g(d, "token", "access_token")
        if not token:
            raise MailError("Mail.cx did not return a token.")
        return Mailbox(addr, self.key, str(token))

    async def fetch(self, box, known, with_files=False):
        h = {"Authorization": f"Bearer {box.secret}"}
        d = await P.http("GET", f"{self.BASE}/messages", headers=h)
        out = []
        for item in _rows(d, "messages", "data", "items"):
            uid = str(_g(item, "id"))
            if not uid or uid in known:
                continue
            detail = None
            try:
                detail = await P.http("GET", f"{self.BASE}/messages/{uid}", headers=h)
            except Exception:
                pass
            out.append(_mail(uid, item, detail))
        return out


# =====================================================================
# Testmail.app  (free key + namespace; 100 mails/month; 1000 API calls/hour per key)
# address = <namespace>.<tag>@inbox.testmail.app
# env: TESTMAIL_API_KEY, TESTMAIL_NAMESPACE
# =====================================================================
class Testmail(Provider):
    key = "testmail"
    label = "🧪 Testmail"
    URL = "https://api.testmail.app/api/json"
    DOMAIN = "inbox.testmail.app"

    def available(self):
        return bool(os.getenv("TESTMAIL_API_KEY", "").strip() and os.getenv("TESTMAIL_NAMESPACE", "").strip())

    async def domains(self):
        return [self.DOMAIN]

    async def create(self, username=None):
        ns = os.getenv("TESTMAIL_NAMESPACE", "").strip()
        tag = (_local(username) or rand_str(10)).lower().replace(".", "-")
        return Mailbox(f"{ns}.{tag}@{self.DOMAIN}", self.key)

    async def fetch(self, box, known, with_files=False):
        ns = os.getenv("TESTMAIL_NAMESPACE", "").strip()
        tag = box.address.split("@")[0][len(ns) + 1:]
        d = await P.http("GET", self.URL, params={
            "apikey": os.getenv("TESTMAIL_API_KEY", "").strip(), "namespace": ns, "tag": tag})
        out = []
        for item in _rows(d, "emails"):
            raw = f"{item.get('timestamp', '')}|{item.get('from', '')}|{item.get('subject', '')}"
            uid = str(_g(item, "id", "messageId")) or hashlib.md5(raw.encode()).hexdigest()
            if uid in known:
                continue
            out.append(_mail(uid, {**item, "date": item.get("timestamp", "")}))
        return out


# =====================================================================
# TempMailGrab  (free key; free plan = 1 inbox at a time, 24h TTL)
# env: TEMPMAILGRAB_KEY
# =====================================================================
class TempMailGrab(Provider):
    key = "tmgrab"
    label = "🎯 TempMailGrab"
    BASE = "https://tempmailgrab.com/api/v1"

    def available(self):
        return bool(os.getenv("TEMPMAILGRAB_KEY", "").strip())

    def _h(self):
        return {"Authorization": f"Bearer {os.getenv('TEMPMAILGRAB_KEY', '').strip()}"}

    async def create(self, username=None):
        try:
            d = await P.http("POST", f"{self.BASE}/inbox", json={}, headers=self._h(), ok=(200, 201))
        except P.HttpError as e:
            if e.status in (401, 403):
                raise MailError("TempMailGrab key is invalid.")
            if e.status in (402, 429):
                raise MailError("TempMailGrab limit reached (free plan = 1 inbox at a time).")
            raise MailError(f"TempMailGrab error ({e.status})")
        addr = _g(d, "address", "email", "inbox_address", "emailAddress")
        if not addr:
            raise MailError("TempMailGrab did not return an address.")
        iid = _g(d, "id", "inbox_id") or addr
        return Mailbox(str(addr).lower(), self.key, str(iid))

    async def fetch(self, box, known, with_files=False):
        d = await P.http("GET", f"{self.BASE}/inbox/{box.secret}/messages", headers=self._h())
        out = []
        for item in _rows(d, "messages", "data"):
            uid = str(_g(item, "id"))
            if not uid or uid in known:
                continue
            detail = None
            if not (item.get("text_body") or item.get("html_body")):
                try:
                    detail = await P.http("GET", f"{self.BASE}/messages/{uid}",
                                          params={"inbox": box.secret}, headers=self._h())
                except Exception:
                    pass
            d2 = {**item, **(detail or {})}
            d2["from"] = d2.get("sender", "")
            d2["text"] = d2.get("text_body", "")
            d2["html"] = d2.get("html_body", "")
            d2["date"] = d2.get("timestamp", "")
            otp = d2.get("extracted_otp")
            out.append(_mail(uid, d2, extra=f"OTP: {otp}" if otp else ""))
        return out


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
        for item in _rows(lst, "messages"):
            uid = str(_g(item, "id"))
            if not uid or uid in known:
                continue
            detail = None
            try:
                detail = await P.http("GET", f"{self.BASE}/message/{uid}", params={"mailbox": box.address})
            except Exception:
                pass
            out.append(_mail(uid, item, detail))
        return out


# =====================================================================
# Mailsac  (free key = only 1,500 operations / month, public inbox)
# env: MAILSAC_KEY. Each poll = 1 op, each mail body = 1 more op -> use by hand, not in Auto.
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
            raw = await P.http("GET", f"{self.BASE}/text/{box.address}/{uid}", headers=self._h(), raw=True)
            body = (raw or b"").decode("utf-8", "replace").strip()
            frm = m.get("from") or []
            if isinstance(frm, list) and frm and isinstance(frm[0], dict):
                sender = f"{frm[0].get('name', '')} <{frm[0].get('address', '')}>".strip()
            else:
                sender = str(frm)
            out.append(Mail(uid=uid, sender=sender, subject=str(m.get("subject") or ""), body=body,
                            date=str(m.get("received") or ""), links=extract_links(body)))
        return out


def _addr(x):
    if isinstance(x, list) and x:
        x = x[0]
    if isinstance(x, dict):
        return f"{x.get('name', '')} <{x.get('email') or x.get('address', '')}>".strip()
    return str(x or "")


# =====================================================================
# Mailosaur  (needs account: API key + server id; address = anything@<server>.mailosaur.net)
# env: MAILOSAUR_API_KEY, MAILOSAUR_SERVER
# The list call returns every mail of the server, so mails are filtered by the address here.
# =====================================================================
class Mailosaur(Provider):
    key = "mailosaur"
    label = "🦖 Mailosaur"
    URL = "https://mailosaur.com/api"

    def _server(self):
        return os.getenv("MAILOSAUR_SERVER", "").strip()

    def available(self):
        return bool(os.getenv("MAILOSAUR_API_KEY", "").strip() and self._server())

    def _h(self):
        raw = base64.b64encode(f"api:{os.getenv('MAILOSAUR_API_KEY', '').strip()}".encode()).decode()
        return {"Authorization": f"Basic {raw}"}

    async def domains(self):
        return [f"{self._server()}.mailosaur.net"]

    async def create(self, username=None):
        local = (_local(username) or rand_str(10)).lower()
        return Mailbox(f"{local}@{self._server()}.mailosaur.net", self.key)

    async def fetch(self, box, known, with_files=False):
        d = await P.http("GET", f"{self.URL}/messages",
                         params={"server": self._server(), "itemsPerPage": 50}, headers=self._h())
        want = box.address.lower()
        out = []
        for item in _rows(d, "items"):
            if want not in str(item.get("to", "")).lower():
                continue
            uid = str(_g(item, "id"))
            if not uid or uid in known:
                continue
            detail = None
            try:
                detail = await P.http("GET", f"{self.URL}/messages/{uid}", headers=self._h())
            except Exception:
                pass
            d2 = {**item, **(detail or {})}
            d2["from"] = _addr(d2.get("from"))
            d2["html"] = (d2.get("html") or {}).get("body", "") if isinstance(d2.get("html"), dict) else ""
            d2["text"] = (d2.get("text") or {}).get("body", "") if isinstance(d2.get("text"), dict) else ""
            d2["date"] = d2.get("received", "")
            out.append(_mail(uid, d2))
        return out


# =====================================================================
# MailSlurp  (needs account + API key; random addresses only; free plan has small limits)
# env: MAILSLURP_API_KEY
# =====================================================================
class MailSlurp(Provider):
    key = "mailslurp"
    label = "🍔 MailSlurp"
    BASE = "https://api.mailslurp.com"
    custom_names = False  # random addresses only

    def available(self):
        return bool(os.getenv("MAILSLURP_API_KEY", "").strip())

    def _h(self):
        return {"x-api-key": os.getenv("MAILSLURP_API_KEY", "").strip()}

    async def create(self, username=None):
        if username:
            raise MailError("MailSlurp gives random addresses only. Use /new without a name.")
        try:
            d = await P.http("POST", f"{self.BASE}/inboxes", json={}, headers=self._h(), ok=(200, 201))
        except P.HttpError as e:
            if e.status in (401, 403):
                raise MailError("MailSlurp key is invalid or the plan limit is reached.")
            if e.status in (402, 429):
                raise MailError("MailSlurp limit reached. Try again later.")
            raise MailError(f"MailSlurp error ({e.status})")
        addr, iid = _g(d, "emailAddress", "email", "address"), _g(d, "id")
        if not addr or not iid:
            raise MailError("MailSlurp did not return an address.")
        return Mailbox(str(addr).lower(), self.key, str(iid))

    async def fetch(self, box, known, with_files=False):
        d = await P.http("GET", f"{self.BASE}/inboxes/{box.secret}/emails", headers=self._h())
        out = []
        for item in _rows(d, "content", "emails", "items"):
            uid = str(_g(item, "id"))
            if not uid or uid in known:
                continue
            detail = None
            try:
                detail = await P.http("GET", f"{self.BASE}/emails/{uid}", headers=self._h())
            except Exception:
                pass
            d2 = {**item, **(detail or {})}
            body = str(d2.get("body") or "")
            if "<" in body and ">" in body:  # the body is html
                d2["html"], d2["body"] = body, ""
            d2["from"] = _addr(d2.get("from"))
            d2["date"] = d2.get("createdAt", "")
            out.append(_mail(uid, d2))
        return out

    async def delete(self, box):
        try:
            await P.http("DELETE", f"{self.BASE}/inboxes/{box.secret}", headers=self._h(), ok=(200, 204))
        except Exception:
            pass


# =====================================================================
# MeowMail.in  (no key needed; free key via POST /keys is optional; public inboxes, mail kept ~1 hour)
# =====================================================================
class MeowMail(Provider):
    key = "meowmail"
    label = "🐱 MeowMail"
    BASE = "https://api.meowmail.in/api/v1"

    def __init__(self):
        self._domains = (0, [])

    def _h(self):
        k = os.getenv("MEOWMAIL_KEY", "").strip()
        return {"Authorization": f"Bearer {k}"} if k else {}

    async def _domain_list(self):
        ts, d = self._domains
        if d and time.time() - ts < 600:
            return d
        data = await P.http("GET", f"{self.BASE}/domains", headers=self._h())
        d = [str(x["domain"]) for x in _rows(data, "data") if isinstance(x, dict) and x.get("domain")]
        if not d:
            raise MailError("MeowMail has no domain right now")
        self._domains = (time.time(), d)
        return d

    async def domains(self):
        return await self._domain_list()

    async def create(self, username=None):
        body = {"domain": random.choice(await self._domain_list())}
        if username:
            lp = re.sub(r"[^a-z0-9._+-]", "", _local(username).lower())[:64].lstrip("._+-")
            if lp:
                body["local_part"] = lp
        try:
            d = await P.http("POST", f"{self.BASE}/inboxes", json=body, headers=self._h(), ok=(200, 201))
        except P.HttpError as e:
            if e.status == 409:
                raise MailError("That name is already taken on MeowMail. Try another.")
            if e.status == 429:
                raise MailError("MeowMail is busy. Try again in a minute.")
            raise MailError(f"MeowMail error ({e.status})")
        addr = _g(d.get("data") if isinstance(d, dict) and isinstance(d.get("data"), dict) else d, "address")
        if not addr:
            raise MailError("MeowMail did not return an address.")
        return Mailbox(str(addr).lower(), self.key)

    async def fetch(self, box, known, with_files=False):
        d = await P.http("GET", f"{self.BASE}/inboxes/{box.address}/emails",
                         params={"limit": 50}, headers=self._h())
        out = []
        for item in _rows(d, "data"):
            uid = str(_g(item, "id"))
            if not uid or uid in known:
                continue
            detail = None
            try:
                dd = await P.http("GET", f"{self.BASE}/emails/{uid}", headers=self._h())
                detail = dd.get("data") if isinstance(dd, dict) and isinstance(dd.get("data"), dict) else dd
            except Exception:
                pass
            d2 = {**item, **(detail or {})}
            d2["from"] = d2.get("sender", "")
            d2["text"] = d2.get("text_body") or ""
            d2["html"] = d2.get("html_body") or ""
            d2["date"] = d2.get("received_at", "")
            out.append(_mail(uid, d2))
        return out


# =====================================================================
# Dev-Mail.com  (no key; per-inbox token; free domains only; 60 req/min + 20 new inboxes/hour per IP)
# =====================================================================
class DevMail(Provider):
    key = "devmail"
    label = "🧑‍💻 Dev-Mail"
    BASE = "https://dev-mail.com/v1"
    DOMAINS = ["diyapn.com", "mailcom.top", "i-os.top", "nicepl.com"]  # the other domains are paid

    async def domains(self):
        return list(self.DOMAINS)

    async def create(self, username=None):
        if username:
            raise MailError("Dev-Mail gives random addresses only. Use /new without a name.")
        try:
            d = await P.http("POST", f"{self.BASE}/inboxes",
                             json={"domain": random.choice(self.DOMAINS)}, ok=(200, 201))
        except P.HttpError as e:
            if e.status in (402, 429, 503):
                raise MailError("Dev-Mail hourly limit reached. Try again later.")
            raise MailError(f"Dev-Mail error ({e.status})")
        addr, tok = _g(d, "address"), _g(d, "token")
        if not addr or not tok:
            raise MailError("Dev-Mail did not return an address.")
        return Mailbox(str(addr).lower(), self.key, str(tok))

    async def fetch(self, box, known, with_files=False):
        d = await P.http("GET", f"{self.BASE}/inboxes/{box.address}/messages",
                         headers={"Authorization": f"Bearer {box.secret}"})
        out = []
        for item in _rows(d, "messages", "data", "items"):
            uid = str(_g(item, "id"))
            if not uid or uid in known:
                continue
            d2 = {**item, "from": item.get("from") or item.get("from_address", ""),
                  "text": item.get("body_text") or item.get("body") or "", "date": item.get("received_at", "")}
            code = item.get("code")
            out.append(_mail(uid, d2, extra=f"Code: {code}" if code and str(code) not in str(d2["text"]) else ""))
        return out


# =====================================================================
# CatchThis.email  (free API key: sign in at catchthis.email and create a key; random addresses)
# env: CATCHTHIS_KEY
# =====================================================================
class CatchThis(Provider):
    key = "catchthis"
    label = "🪤 CatchThis"
    BASE = "https://catchthis.email/api/v1"
    custom_names = False

    def available(self):
        return bool(os.getenv("CATCHTHIS_KEY", "").strip())

    def _h(self):
        return {"Authorization": f"Bearer {os.getenv('CATCHTHIS_KEY', '').strip()}"}

    async def create(self, username=None):
        if username:
            raise MailError("CatchThis gives random addresses only. Use /new without a name.")
        try:
            d = await P.http("POST", f"{self.BASE}/inboxes/create", json={}, headers=self._h(), ok=(200, 201))
        except P.HttpError as e:
            if e.status in (401, 403):
                raise MailError("CatchThis key is invalid.")
            if e.status in (402, 429):
                raise MailError("CatchThis limit reached. Try again later.")
            raise MailError(f"CatchThis error ({e.status})")
        addr = _g(d, "address")
        if not addr:
            raise MailError("CatchThis did not return an address.")
        return Mailbox(str(addr).lower(), self.key)

    async def fetch(self, box, known, with_files=False):
        d = await P.http("GET", f"{self.BASE}/inboxes/{box.address}/emails", headers=self._h())
        out = []
        for item in _rows(d, "data"):
            uid = str(_g(item, "id"))
            if not uid or uid in known:
                continue
            out.append(_mail(uid, {**item, "date": item.get("received_at", "")}))
        return out


# =====================================================================
# TempMailPortal  (no key; token per inbox; one domain that rotates; mail kept ~24h)
# A small hobby service: if it is gone, health pauses it by itself.
# =====================================================================
class TempMailPortal(Provider):
    key = "tmportal"
    label = "🚪 TempMailPortal"
    BASE = "https://api.tempmailportal.com/api"
    custom_names = False

    async def create(self, username=None):
        if username:
            raise MailError("TempMailPortal gives random addresses only. Use /new without a name.")
        d = await P.http("POST", f"{self.BASE}/inbox", json={}, ok=(200, 201))
        addr, tok = _g(d, "address"), _g(d, "token")
        if not addr or not tok:
            raise MailError("TempMailPortal did not return an address.")
        return Mailbox(str(addr).lower(), self.key, str(tok))

    async def fetch(self, box, known, with_files=False):
        h = {"Authorization": f"Bearer {box.secret}"}
        d = await P.http("GET", f"{self.BASE}/messages", headers=h)
        out = []
        for item in _rows(d, "messages", "data", "items"):
            uid = str(_g(item, "id"))
            if not uid or uid in known:
                continue
            detail = None
            try:
                detail = await P.http("GET", f"{self.BASE}/messages/{uid}", headers=h)
            except Exception:
                pass
            out.append(_mail(uid, item, detail))
        return out


class UnCorreoTemporal(Provider):
    """uncorreotemporal.com - no key needed. Field names are read tolerantly (API docs are thin)."""
    key = "uncorreo"
    label = "🇪🇸 UnCorreo"
    BASE = "https://uncorreotemporal.com/api/v1"
    custom_names = False

    async def create(self, username=None):
        if username:
            raise MailError("UnCorreo gives random addresses only. Use /new without a name.")
        d = await P.http("POST", f"{self.BASE}/mailboxes?ttl_minutes=1440", json={}, ok=(200, 201))
        addr = _g(d, "address", "email")
        tok = _g(d, "session_token", "token")
        if not addr or not tok:
            raise MailError("UnCorreo did not return an address.")
        return Mailbox(str(addr).lower(), self.key, str(tok))

    async def fetch(self, box, known, with_files=False):
        h = {"X-Session-Token": box.secret}
        d = await P.http("GET", f"{self.BASE}/mailboxes/{box.address}/messages", headers=h)
        out = []
        for item in _rows(d, "messages", "data", "items"):
            uid = str(_g(item, "id"))
            if not uid or uid in known:
                continue
            detail = None
            try:
                detail = await P.http("GET", f"{self.BASE}/mailboxes/{box.address}/messages/{uid}", headers=h)
            except Exception:
                pass
            out.append(_mail(uid, item, detail))
        return out


# =====================================================================
# DuckMail (api.duckmail.sbs) - free, no key, Mail.tm-style API, several public domains.
# Accounts made through the API are deleted after 24 h. Limits are very high (1000 req/s per IP).
# =====================================================================
class DuckMail(Provider):
    key = "duckmail"
    label = "🦆 DuckMail"
    BASE = "https://api.duckmail.sbs"

    def __init__(self):
        self._domains = (0, [])

    async def _domain_list(self):
        ts, d = self._domains
        if d and time.time() - ts < 600:
            return d
        data = await P.http("GET", f"{self.BASE}/domains")
        d = []
        for x in _rows(data, "hydra:member", "domains", "data", "items"):
            name = x if isinstance(x, str) else _g(x, "domain", "name")
            if name:
                d.append(str(name))
        if not d:
            raise MailError("DuckMail has no domain right now")
        self._domains = (time.time(), d)
        return d

    async def domains(self):
        return await self._domain_list()

    async def create(self, username=None):
        doms = await self._domain_list()
        user = _local(username) or rand_str(10)
        if len(user) < 3:
            user = user + rand_str(3)
        addr = f"{user}@{random.choice(doms)}".lower()
        pw = secrets.token_urlsafe(12)
        try:
            await P.http("POST", f"{self.BASE}/accounts",
                         json={"address": addr, "password": pw, "expiresIn": 86400}, ok=(200, 201))
        except P.HttpError as e:
            if e.status in (409, 422):
                raise MailError("That name is already taken on DuckMail. Try another.")
            raise MailError(f"DuckMail error ({e.status})")
        d = await P.http("POST", f"{self.BASE}/token", json={"address": addr, "password": pw}, ok=(200, 201))
        token = _g(d, "token")
        if not token:
            raise MailError("DuckMail did not return a token.")
        return Mailbox(addr, self.key, str(token))

    async def fetch(self, box, known, with_files=False):
        h = {"Authorization": f"Bearer {box.secret}"}
        d = await P.http("GET", f"{self.BASE}/messages", headers=h)
        out = []
        for item in _rows(d, "hydra:member", "messages", "data", "items"):
            uid = str(_g(item, "id"))
            if not uid or uid in known:
                continue
            detail = None
            try:
                detail = await P.http("GET", f"{self.BASE}/messages/{uid}", headers=h)
                if isinstance(detail, dict) and isinstance(detail.get("html"), list):
                    detail = {**detail, "html": "\n".join(str(x) for x in detail["html"])}
            except Exception:
                pass
            out.append(_mail(uid, item, detail))
        return out
