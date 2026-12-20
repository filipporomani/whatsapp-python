"""Pluggable webhook de-duplication stores (Redis-backed, no hard dependency)."""

from __future__ import annotations

import logging
from typing import Any

from ._webhook import MemoryDedupe

__all__ = ["MemoryDedupe", "RedisDedupe", "AsyncRedisDedupe"]

_log = logging.getLogger("whatsapp")


class RedisDedupe:
    """Dedupe store for a synchronous ``redis.Redis`` client."""

    def __init__(self, client: Any, *, prefix: str = "whatsapp:dedupe:", ttl: int = 86400):
        self._client = client
        self._prefix = prefix
        self._ttl = ttl

    def begin(self, key: str) -> bool:
        try:
            return bool(self._client.set(self._prefix + key, "1", nx=True, ex=self._ttl))
        except Exception:
            _log.warning("Redis dedupe unavailable; treating message as new")
            return True

    def discard(self, key: str) -> None:
        try:
            self._client.delete(self._prefix + key)
        except Exception:
            _log.warning("Redis dedupe discard failed")


class AsyncRedisDedupe:
    """Dedupe store for a ``redis.asyncio`` client."""

    def __init__(self, client: Any, *, prefix: str = "whatsapp:dedupe:", ttl: int = 86400):
        self._client = client
        self._prefix = prefix
        self._ttl = ttl

    async def begin(self, key: str) -> bool:
        try:
            return bool(await self._client.set(self._prefix + key, "1", nx=True, ex=self._ttl))
        except Exception:
            _log.warning("Redis dedupe unavailable; treating message as new")
            return True

    async def discard(self, key: str) -> None:
        try:
            await self._client.delete(self._prefix + key)
        except Exception:
            _log.warning("Redis dedupe discard failed")
