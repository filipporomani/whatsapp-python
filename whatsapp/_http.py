"""Shared HTTP layer: timeouts, retries on throttling, safe JSON, session reuse.

Every request builder goes through :func:`sync_request` / :func:`async_session`
so that network behaviour (timeouts, retry policy) is configured in one place
via the ``timeout`` and ``max_retries`` arguments of the client.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any
from urllib.parse import urlparse

import aiohttp
import requests

_log = logging.getLogger("whatsapp")

DEFAULT_TIMEOUT = 30.0
DEFAULT_MAX_RETRIES = 2
# 429 = rate limited, 503 = service unavailable: the request was not processed,
# so retrying cannot duplicate a message. 500/502/504 are NOT retried because
# the message may already have been accepted by Meta.
RETRY_STATUSES = frozenset({429, 503})
_MAX_BACKOFF = 30.0

# Hosts Meta serves Graph API traffic and media from. The access token is only
# ever sent to these hosts.
TRUSTED_HOST_SUFFIXES = (
    "facebook.com",
    "fbcdn.net",
    "whatsapp.net",
    "whatsapp.com",
    "fbsbx.com",
)


def is_trusted_host(url: str) -> bool:
    """Return True when ``url`` is an https URL on a Meta-owned host."""
    try:
        parsed = urlparse(url)
    except ValueError:
        return False
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not host:
        return False
    return any(host == s or host.endswith("." + s) for s in TRUSTED_HOST_SUFFIXES)


def _error_body(status: int, text: str) -> dict:
    return {"error": {"message": (text or "")[:300] or f"HTTP {status}", "code": status}}


DEFAULT_RETRY_BACKOFF = 0.5


def _backoff(
    attempt: int, retry_after: str | None, base: float = DEFAULT_RETRY_BACKOFF
) -> float:
    """Seconds to wait: ``Retry-After`` when valid, else ``base * 2**attempt``."""
    if retry_after:
        try:
            return max(0.0, min(float(retry_after), _MAX_BACKOFF))
        except ValueError:
            pass
    return min(2.0**attempt * base, _MAX_BACKOFF)


def _backoff_base(client) -> float:
    value = getattr(client, "retry_backoff", DEFAULT_RETRY_BACKOFF)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
        return DEFAULT_RETRY_BACKOFF
    return float(value)


def _settings(client) -> tuple[float, int]:
    return (
        getattr(client, "timeout", DEFAULT_TIMEOUT),
        getattr(client, "max_retries", DEFAULT_MAX_RETRIES),
    )


# --------------------------------------------------------------------- sync


class SyncResponse:
    """``requests.Response`` wrapper whose ``json()`` never raises."""

    def __init__(self, response: Any):
        self._response = response
        self.status_code = response.status_code

    def json(self) -> Any:
        try:
            return self._response.json()
        except ValueError:
            return _error_body(self.status_code, getattr(self._response, "text", ""))

    def __getattr__(self, name: str) -> Any:
        return getattr(self._response, name)


def sync_request(client, method: str, url: str, **kwargs: Any) -> SyncResponse:
    """Perform a request with the client's timeout and retry policy."""
    timeout, retries = _settings(client)
    session = getattr(client, "_session", None)
    if session is None:
        session = requests.Session()
        try:
            client._session = session
        except AttributeError:  # pragma: no cover - exotic client objects
            pass
    kwargs.setdefault("headers", client.headers)
    kwargs.setdefault("timeout", timeout)
    can_retry = "data" not in kwargs and "files" not in kwargs
    attempt = 0
    while True:
        response = session.request(method, url, **kwargs)
        if (
            can_retry
            and attempt < retries
            and response.status_code in RETRY_STATUSES
        ):
            delay = _backoff(
                attempt, response.headers.get("Retry-After"), _backoff_base(client)
            )
            _log.warning(
                "HTTP %s from Graph API, retrying in %.1fs", response.status_code, delay
            )
            time.sleep(delay)
            attempt += 1
            continue
        return SyncResponse(response)


def sync_post(client, url: str, **kwargs: Any) -> SyncResponse:
    return sync_request(client, "POST", url, **kwargs)


def sync_get(client, url: str, **kwargs: Any) -> SyncResponse:
    return sync_request(client, "GET", url, **kwargs)


def sync_delete(client, url: str, **kwargs: Any) -> SyncResponse:
    return sync_request(client, "DELETE", url, **kwargs)


# -------------------------------------------------------------------- async


class AsyncResponse:
    """``aiohttp.ClientResponse`` wrapper whose ``json()`` never raises."""

    def __init__(self, response: aiohttp.ClientResponse):
        self._response = response

    async def json(self) -> Any:
        text = await self._response.text()
        try:
            return json.loads(text)
        except ValueError:
            return _error_body(self._response.status, text)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._response, name)


class _RequestContext:
    def __init__(self, session, method, url, kwargs, retries, backoff=DEFAULT_RETRY_BACKOFF):
        self._session = session
        self._method = method
        self._url = url
        self._kwargs = kwargs
        self._retries = retries
        self._backoff = backoff
        self._response: aiohttp.ClientResponse | None = None

    async def __aenter__(self) -> AsyncResponse:
        can_retry = "data" not in self._kwargs
        attempt = 0
        while True:
            response = await self._session.request(
                self._method, self._url, **self._kwargs
            )
            if (
                can_retry
                and attempt < self._retries
                and response.status in RETRY_STATUSES
            ):
                delay = _backoff(
                    attempt, response.headers.get("Retry-After"), self._backoff
                )
                _log.warning(
                    "HTTP %s from Graph API, retrying in %.1fs", response.status, delay
                )
                response.release()
                await asyncio.sleep(delay)
                attempt += 1
                continue
            self._response = response
            return AsyncResponse(response)

    async def __aexit__(self, *exc_info: Any) -> bool:
        if self._response is not None:
            self._response.release()
        return False


class _RetrySession:
    def __init__(
        self,
        session: aiohttp.ClientSession,
        retries: int,
        backoff: float = DEFAULT_RETRY_BACKOFF,
    ):
        self._session = session
        self._retries = retries
        self._backoff = backoff

    def request(self, method: str, url: str, **kwargs: Any) -> _RequestContext:
        return _RequestContext(
            self._session, method, url, kwargs, self._retries, self._backoff
        )

    def post(self, url: str, **kwargs: Any) -> _RequestContext:
        return self.request("POST", url, **kwargs)

    def get(self, url: str, **kwargs: Any) -> _RequestContext:
        return self.request("GET", url, **kwargs)

    def delete(self, url: str, **kwargs: Any) -> _RequestContext:
        return self.request("DELETE", url, **kwargs)


class _SessionContext:
    """``async with async_session(client) as session`` -- the underlying
    ``aiohttp`` session is shared per client and event loop, so connections are
    reused and the context exit does not close it. Use ``client.aclose()``."""

    def __init__(self, client):
        self._client = client

    async def __aenter__(self) -> _RetrySession:
        client = self._client
        timeout, retries = _settings(client)
        loop = asyncio.get_running_loop()
        holder = getattr(client, "_aio_session", None)
        if holder is None or holder[0] is not loop or holder[1].closed:
            # trust_env=True so HTTP(S)_PROXY / NO_PROXY and netrc are honoured,
            # like they already are for the sync client (requests).
            session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=timeout), trust_env=True
            )
            holder = (loop, session)
            client._aio_session = holder
        return _RetrySession(holder[1], retries, _backoff_base(client))

    async def __aexit__(self, *exc_info: Any) -> bool:
        return False


def async_session(client) -> _SessionContext:
    return _SessionContext(client)


async def close_async_session(client) -> None:
    holder = getattr(client, "_aio_session", None)
    if holder is not None and not holder[1].closed:
        await holder[1].close()
    client._aio_session = None


# ------------------------------------------------- "POST json, raise on error"


def sync_post_json(client, url: str, payload: Any) -> Any:
    """POST ``payload``; return the JSON body, or raise via ``Handle``."""
    from .errors import Handle

    r = sync_post(client, url, json=payload)
    if r.status_code == 200:
        return r.json()
    _log.error("Request failed (status=%s)", r.status_code)
    return Handle(r.json())


async def async_post_json(client, url: str, payload: Any) -> Any:
    """Async twin of :func:`sync_post_json`."""
    from .errors import Handle

    async with async_session(client) as session:
        async with session.post(url, headers=client.headers, json=payload) as r:
            if r.status == 200:
                return await r.json()
            _log.error("Request failed (status=%s)", r.status)
            return Handle(await r.json())
