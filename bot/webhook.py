"""Tiny web server: health check for hosting + /inbound for Cloudflare Email Routing."""
import hmac
import logging

from aiohttp import web

from . import config, db
from .delivery import deliver
from .limits import is_user_premium
from .mail.mimeparse import parse_mime

log = logging.getLogger(__name__)


async def health(request):
    return web.Response(text="ok")


async def inbound(request: web.Request):
    secret = request.headers.get("X-Secret", "")
    if not config.WEBHOOK_SECRET or not hmac.compare_digest(secret, config.WEBHOOK_SECRET):
        return web.Response(status=403, text="forbidden")
    raw = await request.read()
    mail = parse_mime(raw)
    rcpt = request.headers.get("X-Rcpt", "").strip().lower()
    targets = [rcpt] if rcpt else mail.recipients
    bot = request.app["bot"]
    for t in targets:
        for a in await db.find_active_by_address(t):
            if a["provider"] == "own":
                try:
                    await deliver(bot, a, mail, await is_user_premium(a["user_id"]))
                except Exception:
                    log.exception("inbound deliver failed")
    return web.Response(text="ok")


def make_app(bot) -> web.Application:
    app = web.Application(client_max_size=30 * 1024 * 1024)
    app["bot"] = bot
    app.router.add_get("/", health)
    app.router.add_get("/health", health)
    app.router.add_post("/inbound", inbound)
    return app
