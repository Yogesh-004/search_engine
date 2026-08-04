from __future__ import annotations

import json
from typing import Any

import redis.asyncio as aioredis

from shared.core.config import get_settings


def _client() -> aioredis.Redis:
    settings = get_settings()
    return aioredis.from_url(settings.redis_url, decode_responses=True)


async def get_json(key: str, default: Any = None) -> Any:
    try:
        client = _client()
        raw = await client.get(key)
        await client.aclose()
        return json.loads(raw) if raw else default
    except Exception:
        return default


async def set_json(key: str, value: Any, ttl: int = 300) -> bool:
    try:
        client = _client()
        await client.set(key, json.dumps(value, default=str), ex=ttl)
        await client.aclose()
        return True
    except Exception:
        return False


async def ping_redis() -> bool:
    try:
        client = _client()
        ok = await client.ping()
        await client.aclose()
        return bool(ok)
    except Exception:
        return False


class RedisCache:
    def __init__(self, url: str | None = None):
        settings = get_settings()
        self._url = url or settings.redis_url

    def client(self) -> aioredis.Redis:
        return aioredis.from_url(self._url, decode_responses=True)

    async def get(self, key: str, default: Any = None) -> Any:
        return await get_json(key, default)

    async def set(self, key: str, value: Any, ttl: int = 300) -> bool:
        return await set_json(key, value, ttl)

    async def delete(self, key: str) -> bool:
        try:
            client = self.client()
            await client.delete(key)
            await client.aclose()
            return True
        except Exception:
            return False
