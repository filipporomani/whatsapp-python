import asyncio

import pytest

from whatsapp.errors import InvalidParameterException

from _helpers_net import FakeResp, install_fake, make_async, make_client, patch_request, resp

B = "https://graph.facebook.com/v27.0"
ERR = {"error": {"code": 100, "message": "bad"}}


def run_sync(monkeypatch, fn, body=None, status=200):
    calls = patch_request(monkeypatch, resp(status, body if body is not None else {"ok": 1}))
    out = fn(make_client())
    return out, calls[0]


def run_async(monkeypatch, fn, body=None, status=200):
    fs = install_fake(monkeypatch, FakeResp(status, body if body is not None else {"ok": 1}))
    out = asyncio.run(fn(make_async()))
    return out, fs.calls[0]


CASES = [
    ("list", lambda c: c.list_templates(limit=5, status="APPROVED", name="n"), "GET", f"{B}/waba1/message_templates",
     {"params": {"limit": 5, "status": "APPROVED", "name": "n"}}),
    ("list_default", lambda c: c.list_templates(), "GET", f"{B}/waba1/message_templates", {"params": {"limit": 100}}),
    ("create", lambda c: c.create_template("n", "UTILITY", "en", [{"type": "BODY", "text": "x"}], allow_category_change=True),
     "POST", f"{B}/waba1/message_templates",
     {"json": {"name": "n", "category": "UTILITY", "language": "en", "components": [{"type": "BODY", "text": "x"}], "allow_category_change": True}}),
    ("delete", lambda c: c.delete_template("n", hsm_id="h"), "DELETE", f"{B}/waba1/message_templates",
     {"params": {"name": "n", "hsm_id": "h"}}),
    ("get_profile", lambda c: c.get_business_profile(fields="about"), "GET", f"{B}/123/whatsapp_business_profile",
     {"params": {"fields": "about"}}),
    ("update_profile", lambda c: c.update_business_profile(about="hi"), "POST", f"{B}/123/whatsapp_business_profile",
     {"json": {"messaging_product": "whatsapp", "about": "hi"}}),
]


@pytest.mark.parametrize("name,fn,method,url,extra", CASES, ids=[c[0] for c in CASES])
def test_sync(monkeypatch, name, fn, method, url, extra):
    out, (m, u, kw) = run_sync(monkeypatch, fn)
    assert out == {"ok": 1} and m == method and u == url
    for k, v in extra.items():
        assert kw[k] == v


@pytest.mark.parametrize("name,fn,method,url,extra", CASES, ids=[c[0] for c in CASES])
def test_async(monkeypatch, name, fn, method, url, extra):
    out, (m, u, kw) = run_async(monkeypatch, fn)
    assert out == {"ok": 1} and m == method and u == url
    for k, v in extra.items():
        assert kw[k if k != "params" else "params"] == v


def test_default_profile_fields(monkeypatch):
    _, (_, _, kw) = run_sync(monkeypatch, lambda c: c.get_business_profile())
    assert "about" in kw["params"]["fields"]


def test_sender_resolution(monkeypatch):
    _, (_, u, _) = run_sync(monkeypatch, lambda c: c.get_business_profile(sender="main"))
    assert "/123/" in u
    _, (_, u, _) = run_sync(monkeypatch, lambda c: c.get_business_profile(sender="999"))
    assert "/999/" in u


@pytest.mark.parametrize("fn", [
    lambda c: c.list_templates(),
    lambda c: c.create_template("n", "UTILITY", "en", []),
    lambda c: c.delete_template("n"),
])
def test_requires_waba(fn):
    with pytest.raises(ValueError):
        fn(make_client(business_account_id=None))
    with pytest.raises(ValueError):
        asyncio.run(fn(make_async(business_account_id=None)))


def test_empty_update_profile():
    with pytest.raises(ValueError):
        make_client().update_business_profile()
    with pytest.raises(ValueError):
        asyncio.run(make_async().update_business_profile())


@pytest.mark.parametrize("name,fn,method,url,extra", CASES, ids=[c[0] for c in CASES])
def test_api_error_typed(monkeypatch, name, fn, method, url, extra):
    with pytest.raises(InvalidParameterException):
        run_sync(monkeypatch, fn, ERR, 400)
    with pytest.raises(InvalidParameterException):
        run_async(monkeypatch, fn, ERR, 400)
