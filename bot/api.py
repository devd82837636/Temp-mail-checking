"""REST API for Pro / Business users (X-API-Key header). Quotas protect the mail providers."""
import time

from aiohttp import web

from . import db, dbx
from .limits import API_QUOTA, for_user, user_tier
from .mail import manager
from .mail.base import MailError

_hits = {}  # user_id -> [timestamps of the last minute]


async def _auth(request):
    key = request.headers.get("X-API-Key", "")
    uid = await dbx.user_by_key(key) if key else None
    if not uid:
        raise web.HTTPUnauthorized(text="invalid api key")
    u = await db.get_user(uid)
    if u and u["banned"]:
        raise web.HTTPForbidden(text="account banned")
    tier = await user_tier(uid)
    if tier not in API_QUOTA:
        raise web.HTTPPaymentRequired(text="API access needs the Pro or Business plan")
    q = API_QUOTA[tier]

    now = time.time()
    hits = [t for t in _hits.get(uid, []) if now - t < 60]
    if len(hits) >= q["per_min"]:
        raise web.HTTPTooManyRequests(text=f"rate limit: {q['per_min']} requests per minute")
    ok, which = await dbx.api_hit(uid, q["daily"], q["monthly"])
    if not ok:
        raise web.HTTPTooManyRequests(text=f"{which} API quota reached")
    hits.append(now)
    _hits[uid] = hits
    return uid, q


async def new_address(request):
    uid, q = await _auth(request)
    lim = for_user(True)
    if await db.count_active(uid) >= lim.max_addresses:
        raise web.HTTPConflict(text="address limit reached")
    made, _ = await db.created_since(uid, time.time() - 3600)
    if made >= q["new_per_hour"]:
        raise web.HTTPTooManyRequests(text=f"max {q['new_per_hour']} new addresses per hour")
    expires = time.time() + lim.expiry
    for _ in range(5):
        try:
            box = await manager.create_mailbox("auto")
        except MailError as e:
            raise web.HTTPServiceUnavailable(text=str(e))
        try:
            aid = await db.add_address(uid, box.address, box.provider, box.secret, expires)
            return web.json_response({"id": aid, "address": box.address, "expires": int(expires)})
        except db.IntegrityError:
            continue
    raise web.HTTPServiceUnavailable(text="could not create address")


async def _owned(uid, address):
    for a in await db.find_active_by_address(address):
        if a["user_id"] == uid:
            return a
    raise web.HTTPNotFound(text="address not found")


async def inbox(request):
    uid, _ = await _auth(request)
    a = await _owned(uid, request.query.get("address", ""))
    msgs = await db.list_messages(a["id"], 50)
    return web.json_response({"address": a["address"], "messages": msgs})


async def message(request):
    uid, _ = await _auth(request)
    try:
        mid = int(request.match_info["id"])
    except ValueError:
        raise web.HTTPBadRequest(text="bad id")
    mm = await db.get_message(mid)
    a = await db.get_address(mm["addr_id"]) if mm else None
    if not mm or not a or a["user_id"] != uid:
        raise web.HTTPNotFound(text="message not found")
    mm.pop("hidden", None)
    return web.json_response(mm)


def add_routes(app: web.Application):
    app.router.add_post("/api/v1/address", new_address)
    app.router.add_get("/api/v1/inbox", inbox)
    app.router.add_get("/api/v1/message/{id}", message)
