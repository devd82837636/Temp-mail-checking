from dataclasses import dataclass
from typing import Optional

from . import config
from .payments import TIER_RANK, get_plan, is_premium


@dataclass
class Limits:
    max_addresses: int
    expiry: int  # seconds
    daily_mails: Optional[int]  # None = unlimited
    extends: Optional[int]  # None = unlimited
    daily_addresses: Optional[int] = None  # new addresses per 24h, None = unlimited


FREE = Limits(
    config.FREE_MAX_ADDRESSES,
    config.FREE_EXPIRY_MIN * 60,
    config.FREE_DAILY_MAILS,
    config.FREE_EXTENDS,
    config.FREE_DAILY_ADDRESSES,
)
PREMIUM = Limits(config.PREMIUM_MAX_ADDRESSES, config.PREMIUM_EXPIRY_HOURS * 3600, None, None)

# API access: Pro and Business only (protects the mail providers from abuse)
API_QUOTA = {
    "pro": {"daily": 200, "monthly": 6000, "per_min": 30, "new_per_hour": 30},
    "business": {"daily": 1000, "monthly": None, "per_min": 60, "new_per_hour": 100},
}


def for_user(premium: bool) -> Limits:
    return PREMIUM if premium else FREE


async def is_user_premium(user_id: int) -> bool:
    return user_id in config.ADMIN_IDS or await is_premium(user_id)


async def user_tier(user_id: int):
    """'basic' | 'pro' | 'business' | None (free). Admins count as business."""
    if user_id in config.ADMIN_IDS:
        return "business"
    tier, _ = await get_plan(user_id)
    return tier


async def has_tier(user_id: int, minimum: str) -> bool:
    tier = await user_tier(user_id)
    return bool(tier) and TIER_RANK[tier] >= TIER_RANK[minimum]
