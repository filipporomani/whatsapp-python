import asyncio

import pytest

from whatsapp import _http
from whatsapp.errors import Handler, RateLimitException

from _helpers_net import FakeResp, install_fake, make_async, make_client, patch_request, resp

URL = "https://graph.facebook.com/v27.0/x"


@pytest.fixture
def sleeps(monkeypatch):
    s = []
    monkeypatch.setattr(_http.time, "sleep", lambda d: s.append(d))

    async def asleep(d):
        s.append(d)

    monkeypatch.setattr(_http.asyncio, "sleep", asleep)
    return s


def test_default_timeout(monkeypatch):
    calls = patch_request(monkeypatch, resp(200, {}))
    _http.sync_get(make_client(), URL)
    assert calls[0][2]["timeout"] == 30.0


def test_timeout_override(monkeypatch):
    calls = patch_request(monkeypatch, resp(200, {}))
    _http.sync_get(make_client(timeout=5), URL)
    assert calls[0][2]["timeout"] == 5
    _http.sync_get(make_client(timeout=5), URL, timeout=2)
    assert calls[1][2]["timeout"] == 2


def test_retry_429_then_success(monkeypatch, sleeps):
    calls = patch_request(monkeypatch, resp(429, {}, headers={"Retry-After": "3"}), resp(200, {"ok": 1}))
    r = _http.sync_get(make_client(), URL)
    assert r.status_code == 200 and r.json() == {"ok": 1}
    assert len(calls) == 2 and sleeps == [3.0]


def test_retry_backoff_without_header(monkeypatch, sleeps):
    patch_request(monkeypatch, resp(503, {}), resp(200, {}))
    _http.sync_get(make_client(), URL)
    assert sleeps == [0.5]


@pytest.mark.parametrize("status", [500, 502])
def test_no_retry_on_5xx(monkeypatch, sleeps, status):
    calls = patch_request(monkeypatch, resp(status, {}))
    assert _http.sync_get(make_client(), URL).status_code == status
    assert len(calls) == 1 and sleeps == []


def test_max_retries_zero(monkeypatch, sleeps):
    calls = patch_request(monkeypatch, resp(429, {}))
    assert _http.sync_get(make_client(max_retries=0), URL).status_code == 429
    assert len(calls) == 1


def test_retries_exhausted(monkeypatch, sleeps):
    calls = patch_request(monkeypatch, resp(429, {}))
    assert _http.sync_get(make_client(max_retries=2), URL).status_code == 429
    assert len(calls) == 3


def test_no_retry_on_upload(monkeypatch, sleeps):
    calls = patch_request(monkeypatch, resp(429, {}))
    _http.sync_post(make_client(), URL, data={}, files={})
    assert len(calls) == 1


def test_html_502_typed_error_sync(monkeypatch):
    patch_request(monkeypatch, resp(502, None, text="<html>Bad Gateway</html>"))
    c = make_client()
    r = _http.sync_get(c, URL)
    body = r.json()
    assert body["error"]["code"] == 502
    with pytest.raises(Handler):
        from whatsapp.errors import Handle
        Handle(body)


def test_error_code_mapped_sync(monkeypatch):
    patch_request(monkeypatch, resp(400, {"error": {"code": 4, "message": "m"}}))
    with pytest.raises(RateLimitException):
        make_client().delete_media("1")


def test_session_reused(monkeypatch):
    patch_request(monkeypatch, resp(200, {"url": "u"}))
    c = make_client()
    c.query_media_url("1")
    s = c._session
    c.query_media_url("2")
    assert s is not None and c._session is s


def test_async_html_502(monkeypatch, sleeps):
    install_fake(monkeypatch, FakeResp(502, text="<html>x</html>"))
    c = make_async()

    async def go():
        return await c.delete_media("1")

    with pytest.raises(Handler):
        asyncio.run(go())


def test_async_retry_429(monkeypatch, sleeps):
    fs = install_fake(monkeypatch, FakeResp(429, {}, headers={"Retry-After": "2"}), FakeResp(200, {"url": "u"}))
    c = make_async()
    assert asyncio.run(c.query_media_url("1")) == "u"
    assert len(fs.calls) == 2 and sleeps == [2.0]


def test_async_no_retry_500(monkeypatch, sleeps):
    fs = install_fake(monkeypatch, FakeResp(500, {"error": {"code": 131000, "message": "x"}}))
    c = make_async()
    with pytest.raises(Exception):
        asyncio.run(c.query_media_url("1"))
    assert len(fs.calls) == 1 and sleeps == []


def test_async_max_retries_zero(monkeypatch, sleeps):
    fs = install_fake(monkeypatch, FakeResp(429, {"error": {"code": 4, "message": "x"}}))
    c = make_async(max_retries=0)
    with pytest.raises(RateLimitException):
        asyncio.run(c.query_media_url("1"))
    assert len(fs.calls) == 1


def test_async_session_reused_per_loop(monkeypatch):
    fs = install_fake(monkeypatch, FakeResp(200, {"url": "u"}))
    c = make_async()

    async def two():
        await c.query_media_url("1")
        await c.query_media_url("2")

    asyncio.run(two())
    assert len(fs.instances) == 1
    asyncio.run(two())  # new loop -> new session
    assert len(fs.instances) == 2


def test_async_timeout_passed(monkeypatch):
    fs = install_fake(monkeypatch, FakeResp(200, {"url": "u"}))
    asyncio.run(make_async(timeout=7).query_media_url("1"))
    assert fs.instances[0].kwargs["timeout"].total == 7


@pytest.mark.parametrize(
    "url,ok",
    [
        ("https://graph.facebook.com/v1/x", True),
        ("https://lookaside.fbsbx.com/a", True),
        ("https://scontent.xx.fbcdn.net/a", True),
        ("https://facebook.com/a", True),
        ("HTTPS://GRAPH.FACEBOOK.COM/a", True),
        ("http://graph.facebook.com/a", False),
        ("https://evilfacebook.com/a", False),
        ("https://facebook.com.evil.io/a", False),
        ("https://graph.facebook.com@evil.io/a", False),
        ("https://evil.io/?u=graph.facebook.com", False),
        ("https://evil.io#@facebook.com", False),
        ("ftp://graph.facebook.com/a", False),
        ("", False),
        ("not a url", False),
        ("https://[::1/a", False),
    ],
)
def test_is_trusted_host(url, ok):
    assert _http.is_trusted_host(url) is ok


def test_async_session_trusts_proxy_env():
    """aiohttp ignores HTTP(S)_PROXY unless trust_env=True (requests honours it)."""
    import asyncio

    from whatsapp._http import async_session, close_async_session

    client = make_client(AsyncWhatsApp) if "make_client" in globals() else None
    if client is None:
        from whatsapp import AsyncWhatsApp as _A

        client = _A(
            token="t", phone_number_id={"m": "1"}, version="v27.0", logger=False
        )

    async def run():
        async with async_session(client):
            session = client._aio_session[1]
            assert session.trust_env is True
        await close_async_session(client)

    asyncio.run(run())
