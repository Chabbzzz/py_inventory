"""Readiness probe for Render; checks the services needed to accept an order."""

import asyncio
import logging
import os

import redis.asyncio as aioredis
from sqlalchemy import text
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

from db import engine

logger = logging.getLogger(__name__)


def _check_database() -> None:
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))


async def readiness(_request):
    try:
        await asyncio.wait_for(asyncio.to_thread(_check_database), timeout=4)
        redis_url = os.getenv("REFLEX_REDIS_URL")
        if redis_url:
            client = aioredis.from_url(redis_url, socket_connect_timeout=2)
            try:
                await asyncio.wait_for(client.ping(), timeout=3)
            finally:
                await client.aclose()
    except Exception:
        logger.exception("Readiness check failed")
        return JSONResponse({"status": "unavailable"}, status_code=503)
    return JSONResponse({"status": "ok"})


health_api = Starlette(routes=[Route("/health/ready", readiness)])
