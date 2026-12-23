import asyncio

import pytest
from _helpers_net import FakeResp, install_fake, make_async, make_client, patch_request, resp

from whatsapp import AsyncWhatsApp, WhatsApp
from whatsapp.async_ext import _flow_keys as async_keys
from whatsapp.ext import _flow_keys as sync_keys
from whatsapp.ext._flow_keys import validate_public_key_pem


@pytest.fixture(autouse=True)
def _bind(monkeypatch):
    """Bind like the client does (a no-op override when the lead already bound them)."""
    for name in ("set_business_public_key", "get_business_public_key"):
        monkeypatch.setattr(WhatsApp, name, getattr(sync_keys, name), raising=False)
        monkeypatch.setattr(AsyncWhatsApp, name, getattr(async_keys, name), raising=False)


PUB = "-----BEGIN PUBLIC KEY-----\nMIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8A\n-----END PUBLIC KEY-----\n"
PRIV = "-----BEGIN PRIVATE KEY-----\nMIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8A\n-----END PRIVATE KEY-----\n"
URL = "https://graph.facebook.com/v27.0/123/whatsapp_business_encryption"


def test_sync_set_and_get(monkeypatch):
    calls = patch_request(monkeypatch, resp(200, {"success": True}))
    assert make_client().set_business_public_key(PUB) == {"success": True}
    m, u, kw = calls[0]
    assert (m, u) == ("POST", URL) and kw["data"] == {"business_public_key": PUB.strip()}
    assert "Content-Type" not in kw["headers"] and "Authorization" in kw["headers"]
    calls = patch_request(monkeypatch, resp(200, {"data": [{"business_public_key": "k"}]}))
    assert make_client().get_business_public_key("999")["data"][0]["business_public_key"] == "k"
    assert calls[0][:2] == ("GET", URL.replace("123", "999"))


def test_async_set_and_get(monkeypatch):
    fs = install_fake(monkeypatch, FakeResp(200, {"success": True}))
    assert asyncio.run(make_async().set_business_public_key(PUB)) == {"success": True}
    m, u, kw = fs.calls[0]
    assert (m, u) == ("POST", URL) and kw["data"] == {"business_public_key": PUB.strip()}
    fs = install_fake(monkeypatch, FakeResp(200, {"data": []}))
    assert asyncio.run(make_async().get_business_public_key()) == {"data": []}
    assert fs.calls[0][:2] == ("GET", URL)


def test_api_error_is_handled(monkeypatch):
    from whatsapp.errors import InvalidParameterException

    patch_request(monkeypatch, resp(400, {"error": {"code": 100, "message": "bad"}}))
    with pytest.raises(InvalidParameterException):
        make_client().set_business_public_key(PUB)


@pytest.mark.parametrize("bad", [PRIV, "", "hello", PUB.replace("MIIB", "@@@@"),
                                 PUB + PRIV, 5, "-----BEGIN RSA PRIVATE KEY-----\nAAAA\n-----END RSA PRIVATE KEY-----"])
def test_pem_validation(monkeypatch, bad):
    calls = patch_request(monkeypatch, resp(200, {}))
    with pytest.raises(ValueError):
        make_client().set_business_public_key(bad)
    with pytest.raises(ValueError):
        asyncio.run(make_async().set_business_public_key(bad))
    assert not calls


def test_bytes_accepted_and_ids_validated():
    assert validate_public_key_pem(PUB.encode()) == PUB.strip()
    with pytest.raises(ValueError):
        make_client().get_business_public_key("12/../3")
    with pytest.raises(ValueError):
        asyncio.run(make_async().set_business_public_key(PUB, "abc"))
