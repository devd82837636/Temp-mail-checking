import random
import secrets
import time

import aiohttp

from .. import config
from .base import Mail, MailError, Mailbox, Provider
from .textutil import extract_links, html_to_text, rand_str

MAX_FILE = 5 * 1024 * 1024


class HttpError(MailError):
    def __init__(self, status, text=""):
        super().__init__(f"HTTP {status} {text}")
        self.status = status


async def http(method, url, *, params=None, json=None, headers=None, raw=False, ok=(200,)):
    timeout = aiohttp.ClientTimeout(total=20)
    async with aiohttp.ClientSession(timeout=timeout) as s:
        async with s.request(method, url, params=params, json=json, headers=headers) as r:
            if r.status not in ok:
                raise HttpError(r.status, (await r.text())[:150])
            if raw:
                return await r.read()
            if r.status == 204:
                return None
            return await r.json(content_type=None)


def _local(username):
    return (username or "").split("@")[0]


# =====================================================================
# Mail.tm  (private inbox, needs password - best free API)
# =====================================================================
class MailTm(Provider):
    key = "mailtm"
    label = "📬 Mail.tm"
    BASE = "https://api.mail.tm"

    def __init__(self):
        self._domains = (0, [])
        self._tokens = {}

    async def _domain_list(self):
        ts, d = self._domains
        if d and time.time() - ts < 600:
            return d
        data = await http("GET", f"{self.BASE}/domains")
        d = [x["domain"] for x in data.get("hydra:member", []) if x.get("isActive", True)]
        if not d:
            raise MailError("Mail.tm has no active domain right now")
        self._domains = (time.time(), d)
        return d

    async def domains(self):
        return await self._domain_list()

    async def create(self, username=None):
        domain = random.choice(await self._domain_list())
        addr = f"{_local(username) or rand_str(10)}@{domain}".lower()
        pw = secrets.token_urlsafe(12)
        try:
            await http("POST", f"{self.BASE}/accounts", json={"address": addr, "password": pw}, ok=(200, 201))
        except HttpError as e:
            if e.status == 422:
                raise MailError("That name is already taken on Mail.tm. Try another.")
            raise MailError(f"Mail.tm error ({e.status})")
        return Mailbox(addr, self.key, pw)

    async def _token(self, box, force=False):
        t = self._tokens.get(box.address)
        if t and not force and time.time() - t[1] < 3000:
            return t[0]
        data = await http("POST", f"{self.BASE}/token", json={"address": box.address, "password": box.secret})
        self._tokens[box.address] = (data["token"], time.time())
        return data["token"]

    async def fetch(self, box, known, with_files=False):
        lst = h = None
        for attempt in (0, 1):
            try:
                tok = await self._token(box, force=bool(attempt))
                h = {"Authorization": f"Bearer {tok}"}
                lst = await http("GET", f"{self.BASE}/messages", headers=h)
                break
            except HttpError as e:
                if e.status == 401 and attempt == 0:
                    continue
                raise
        out = []
        for item in (lst or {}).get("hydra:member", []):
            if item["id"] in known:
                continue
            d = await http("GET", f"{self.BASE}/messages/{item['id']}", headers=h)
            html_parts = d.get("html") or []
            html_src = "".join(html_parts) if isinstance(html_parts, list) else str(html_parts)
            body = (d.get("text") or "").strip() or html_to_text(html_src)
            atts = []
            for a in d.get("attachments") or []:
                data = None
                if with_files and a.get("size", 0) <= MAX_FILE and a.get("downloadUrl"):
                    try:
                        data = await http("GET", self.BASE + a["downloadUrl"], headers=h, raw=True)
                    except Exception:
                        pass
                atts.append((a.get("filename", "file"), data))
            frm = d.get("from") or {}
            out.append(
                Mail(
                    uid=item["id"],
                    sender=f"{frm.get('name', '')} <{frm.get('address', '')}>".strip(),
                    subject=d.get("subject", ""),
                    body=body,
                    date=d.get("createdAt", ""),
                    attachments=atts,
                    links=extract_links(html_src or body),
                )
            )
        return out

    async def delete(self, box):
        try:
            tok = await self._token(box)
            h = {"Authorization": f"Bearer {tok}"}
            me = await http("GET", f"{self.BASE}/me", headers=h)
            await http("DELETE", f"{self.BASE}/accounts/{me['id']}", headers=h, ok=(204,))
        except Exception:
            pass
        self._tokens.pop(box.address, None)


# =====================================================================
# 1secmail  (public inbox - anyone who knows the name can read it)
# =====================================================================
class OneSecMail(Provider):
    key = "onesec"
    label = "📮 1secmail"
    BASE = "https://www.1secmail.com/api/v1/"

    def __init__(self):
        self._domains = (0, [])

    async def _domain_list(self):
        ts, d = self._domains
        if d and time.time() - ts < 600:
            return d
        d = await http("GET", self.BASE, params={"action": "getDomainList"})
        if not d:
            raise MailError("1secmail has no domains right now")
        self._domains = (time.time(), d)
        return d

    async def domains(self):
        return await self._domain_list()

    async def create(self, username=None):
        domain = random.choice(await self._domain_list())
        return Mailbox(f"{_local(username) or rand_str(10)}@{domain}".lower(), self.key)

    async def fetch(self, box, known, with_files=False):
        login, domain = box.address.split("@")
        lst = await http("GET", self.BASE, params={"action": "getMessages", "login": login, "domain": domain})
        out = []
        for item in lst or []:
            uid = str(item["id"])
            if uid in known:
                continue
            d = await http(
                "GET", self.BASE,
                params={"action": "readMessage", "login": login, "domain": domain, "id": uid},
            )
            html_src = d.get("htmlBody") or ""
            body = (d.get("textBody") or "").strip() or html_to_text(html_src or d.get("body", ""))
            atts = []
            for a in d.get("attachments") or []:
                data = None
                if with_files and a.get("size", 0) <= MAX_FILE:
                    try:
                        data = await http(
                            "GET", self.BASE, raw=True,
                            params={"action": "download", "login": login, "domain": domain,
                                    "id": uid, "file": a["filename"]},
                        )
                    except Exception:
                        pass
                atts.append((a.get("filename", "file"), data))
            out.append(
                Mail(uid=uid, sender=d.get("from", ""), subject=d.get("subject", ""), body=body,
                     date=d.get("date", ""), attachments=atts, links=extract_links(html_src or body))
            )
        return out


# =====================================================================
# GuerrillaMail  (session token based)
# =====================================================================
class Guerrilla(Provider):
    key = "guerrilla"
    label = "🛡 Guerrilla"
    API = "https://api.guerrillamail.com/ajax.php"
    _base = {"ip": "127.0.0.1", "agent": "tempmailbot"}

    async def create(self, username=None):
        d = await http("GET", self.API, params={"f": "get_email_address", **self._base})
        tok, addr = d["sid_token"], d["email_addr"]
        if username:
            d2 = await http(
                "GET", self.API,
                params={"f": "set_email_user", "email_user": _local(username), "lang": "en", "sid_token": tok},
            )
            addr = d2.get("email_addr", addr)
            tok = d2.get("sid_token", tok)
        return Mailbox(addr.lower(), self.key, tok)

    async def fetch(self, box, known, with_files=False):
        d = await http("GET", self.API, params={"f": "check_email", "seq": 0, "sid_token": box.secret})
        out = []
        for item in d.get("list", []) or []:
            uid = str(item["mail_id"])
            if uid in known or item.get("mail_from") == "no-reply@guerrillamail.com":
                continue
            full = await http(
                "GET", self.API,
                params={"f": "fetch_email", "email_id": uid, "sid_token": box.secret},
            )
            html_src = full.get("mail_body", "")
            body = html_to_text(html_src) or item.get("mail_excerpt", "")
            out.append(
                Mail(uid=uid, sender=item.get("mail_from", ""), subject=item.get("mail_subject", ""),
                     body=body, date=str(item.get("mail_timestamp", "")), links=extract_links(html_src))
            )
        return out


# =====================================================================
# Your own domain  (Cloudflare Email Routing -> Worker -> /inbound webhook)
# =====================================================================
class OwnDomain(Provider):
    key = "own"
    label = "🌐 Own domain"
    kind = "push"

    def available(self):
        return bool(config.OWN_DOMAINS and config.WEBHOOK_SECRET)

    async def domains(self):
        return list(config.OWN_DOMAINS)

    async def create(self, username=None):
        if username and "@" in username:
            local, dom = username.split("@", 1)
            if dom.lower() not in config.OWN_DOMAINS:
                raise MailError("That domain is not available.")
        else:
            local, dom = username or rand_str(9), random.choice(config.OWN_DOMAINS)
        return Mailbox(f"{local}@{dom}".lower(), self.key)


# =====================================================================
# Gmail / Outlook / Hotmail aliases  (one real inbox, read by IMAP)
# =====================================================================
class AliasProvider(Provider):
    kind = "imap"
    premium_only = True

    def __init__(self, key, label):
        self.key, self.label = key, label

    def available(self):
        return self.key in config.ALIAS_ACCOUNTS

    async def create(self, username=None):
        local, domain = config.ALIAS_ACCOUNTS[self.key]["user"].split("@")
        tag = _local(username).replace(".", "") if username else None
        if self.key == "gmail":
            base = local.replace(".", "")
            # Gmail ignores dots: j.ohn@gmail.com == john@gmail.com
            if not tag and len(base) > 3 and secrets.randbelow(2):
                out = base[0]
                for ch in base[1:]:
                    if secrets.randbelow(2):
                        out += "."
                    out += ch
                if "." in out:
                    return Mailbox(f"{out}@{domain}", self.key)
        else:
            base = local
        return Mailbox(f"{base}+{tag or rand_str(8)}@{domain}".lower(), self.key)
