import asyncio

import pytest
from _helpers_net import FakeResp, install_fake, make_async, make_client, patch_request, resp
from test_audit_fixes import err

from whatsapp import AsyncWhatsApp, WhatsApp, _http

KW = dict(token="t", phone_number_id={"main": "1"}, logger=False)


@pytest.mark.parametrize("cls", [WhatsApp, AsyncWhatsApp])
def test_retry_backoff_option(cls):
    assert cls(**KW).retry_backoff == 0.5
    assert cls(retry_backoff=0, **KW).retry_backoff == 0
    assert cls(retry_backoff=1.5, **KW).retry_backoff == 1.5
    for bad in (-1, "x", None, True, float("nan")):
        with pytest.raises(ValueError):
            cls(retry_backoff=bad, **KW)


@pytest.mark.parametrize("given", ["v27.0", "27.0", 27.0, " 27.0 "])
def test_version_normalised(given):
    assert WhatsApp(version=given, **KW).LATEST == "v27.0"
    assert AsyncWhatsApp(version=given, **KW).base_url.endswith("/v27.0")


@pytest.mark.parametrize("bad", ["abc", "", "v", "27", None])
def test_version_rejected(bad):
    with pytest.raises(ValueError):
        WhatsApp(version=bad, **KW)


def test_sync_sleep_uses_ctor_backoff(monkeypatch):
    sleeps = []
    monkeypatch.setattr(_http.time, "sleep", sleeps.append)
    patch_request(monkeypatch, resp(503, err(2)), resp(503, err(2)), resp(200, {"ok": 1}))
    make_client(retry_backoff=2).get_business_profile()
    assert sleeps == [2.0, 4.0]


def test_async_sleep_uses_ctor_backoff(monkeypatch):
    sleeps = []

    async def fake_sleep(d):
        sleeps.append(d)

    monkeypatch.setattr(_http.asyncio, "sleep", fake_sleep)
    install_fake(monkeypatch, FakeResp(503, err(2)), FakeResp(200, {"data": []}))
    asyncio.run(make_async(retry_backoff=3).list_templates())
    assert sleeps == [3.0]
