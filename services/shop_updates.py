"""Best-effort cross-session notifications after committed shop changes."""

import logging
import os

import redis

logger = logging.getLogger(__name__)


def publish_shop_update(shop_id: int) -> None:
    url = os.getenv("REFLEX_REDIS_URL")
    if not url:
        return  # Local development uses the dashboard's periodic refresh.
    try:
        client = redis.Redis.from_url(url, socket_connect_timeout=2, socket_timeout=2)
        try:
            client.publish(f"shop-updates:{shop_id}", "changed")
        finally:
            client.close()
    except redis.RedisError:
        logger.exception("Could not notify shop %s; periodic refresh remains active", shop_id)
