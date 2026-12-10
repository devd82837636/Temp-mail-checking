"""Per-provider rate limits, health tracking and optional proxy / relay for every provider HTTP call.

install() replaces providers.http, so no provider code needs to change.

Optional env vars:
  PROVIDER_USER_AGENT=...                  User-Agent sent to the mail APIs (default: Mozilla/5.0 compatible TempMailBot)
  PROXY_URL=http://user:pass@host:port     normal HTTP proxy for provider calls
  PROXY_FOR=mailtm,mailgw                  only these providers use PROXY_URL (empty = all)
  RELAY_URL=https://x.workers.dev          Cloudflare Worker / Vercel relay (the call is sent through it)
  RELAY_KEY=...                            secret the relay checks (PROXY_KEY on the relay side)
  RELAY_FOR=mailtm,mailgw                  only these providers use the relay (default: mailtm,mailgw)"""
import asyncio
import os
import time
from urllib.parse import urlparse

import aiohttp

from .. import config  # noqa: F401  (makes sure .env is loaded)
from . import health

# host -> (provider key, minimum seconds between two calls)
HOSTS = {
    "api.mail.tm": ("mailtm", 0.15),  # Mail.tm allows 8 requests/second per IP
    "api.mail.gw": ("mailgw", 0.15),
    "api.catchmail.io": ("catchmail", 1.1),  # Catchmail allows 1 request/second per IP
    "api.guerrillamail.com": ("guerrilla", 0.6),
    "dropmail.me": ("dropmail", 0.5),
    "api.maildrop.cc": ("maildrop", 0.8),
    "api.tempmail.lol": ("tempmaillol", 1.0),
    "grabmail.io": ("grabmail", 1.1),  # 60 requests/minute, 1000/day per IP
    "mailsac.com": ("mailsac", 1.5),  # free key = 1,500 operations / month
    "mail123.fr": ("mail123", 0.8),
    "inboxes.com": ("inboxes", 0.8),
    "tempmail.plus": ("tmplus", 1.0),
    "mailforspam.com": ("mailforspam", 1.0),
    "harakirimail.com": ("harakiri", 1.0),
    "api.mail.cx": ("mailcx", 0.6),
    "api.testmail.app": ("testmail", 1.5),  # free key = 1000 requests / hour
    "tempmailgrab.com": ("tmgrab", 1.0),
    "api.mailslurp.com": ("mailslurp", 1.0),
    "mailosaur.com": ("mailosaur", 0.7),
    "api.meowmail.in": ("meowmail", 1.5),
    "dev-mail.com": ("devmail", 1.2),  # 60 requests/minute, 20 new inboxes/hour per IP
    "catchthis.email": ("catchthis", 1.0),
    "api.tempmailportal.com": ("tmportal", 1.0),
    "uncorreotemporal.com": ("uncorreo", 1.0),
    "api.duckmail.sbs": ("duckmail", 0.1),
}

# connection refused / DNS / SSL / timeout: the host is unreachable, not just unhappy
_HARD = (aiohttp.ClientConnectionError, asyncio.TimeoutError)

# Some APIs sit behind Cloudflare, which refuses the default "Python/aiohttp" User-Agent.
DEFAULT_HEADERS = {
    "User-Agent": os.getenv("PROVIDER_USER_AGENT", "Mozilla/5.0 (compatible; TempMailBot/1.0)"),
    "Accept": "application/json, text/plain, */*",
}


def _csv(name, default=""):
    return {x.strip() for x in os.getenv(name, default).split(",") if x.strip()}


def _proxy_for(key):
    url = os.getenv("PROXY_URL", "").strip()
    if not url:
        return None
    only = _csv("PROXY_FOR")
    return url if (not only or key in only) else None


def _relay_for(key):
    base = os.getenv("RELAY_URL", "").strip().rstrip("/")
    if not base:
        return None
    return base if key in _csv("RELAY_FOR", "mailtm,mailgw") else None


class Limiter:
    def __init__(self, interval):
        self.interval = interval
        self._next = 0.0
        self._lock = asyncio.Lock()

    async def wait(self):
        async with self._lock:
            now = time.monotonic()
            delay = self._next - now
            if delay > 0:
                await asyncio.sleep(delay)
                now = time.monotonic()
            self._next = now + self.interval


_limiters = {host: Limiter(iv) for host, (_, iv) in HOSTS.items()}


def install(providers_module):
    original = providers_module.http
    if getattr(original, "_wrapped", False):
        return
    HttpError = providers_module.HttpError

    async def _request(method, url, *, proxy=None, params=None, json=None, headers=None, raw=False, ok=(200,)):
        timeout = aiohttp.ClientTimeout(total=20, connect=8)
        merged = {**DEFAULT_HEADERS, **(headers or {})}
        async with aiohttp.ClientSession(timeout=timeout) as s:
            async with s.request(method, url, params=params, json=json, headers=merged, proxy=proxy) as r:
                if r.status not in ok:
                    # who answered? ("cloudflare" = a bot/IP block page, not the mail API itself)
                    who = r.headers.get("Server", "")
                    body = (await r.text())[:100].replace("\n", " ")
                    raise HttpError(r.status, f"[{who}] {body}")
                if raw:
                    return await r.read()
                if r.status == 204:
                    return None
                return await r.json(content_type=None)

    async def wrapped(method, url, **kw):
        parsed = urlparse(url)
        host = parsed.netloc
        info = HOSTS.get(host)
        if not info:
            return await original(method, url, **kw)
        key = info[0]
        await _limiters[host].wait()

        proxy = _proxy_for(key)
        relay = _relay_for(key)
        target = url
        if relay:
            # send the call through the relay: RELAY_URL/<host>/<path>
            target = f"{relay}/{host}{parsed.path}" + (f"?{parsed.query}" if parsed.query else "")
            kw = dict(kw)
            kw["headers"] = {**(kw.get("headers") or {}), "x-proxy-key": os.getenv("RELAY_KEY", "")}
            proxy = None

        try:
            res = await _request(method, target, proxy=proxy, **kw)
        except Exception as e:
            status = getattr(e, "status", None)
            # other 4xx (name taken, not found...) is not the provider's fault
            if status is None or status >= 500 or status in (429, 403):
                # 403 = our server IP is blocked: it will not fix itself in 5 minutes, so pause
                # with growing delays (1m, 2m, 4m ... 15m) instead of retrying again and again
                health.fail(key, e, hard=isinstance(e, _HARD) or status == 403)
            raise
        health.ok(key)
        return res

    wrapped._wrapped = True
    providers_module.http = wrapped
