import asyncio
import json

import _helpers_net as _hn
import pytest
from _helpers_net import FakeResp, install_fake, patch_request, resp

from whatsapp.async_ext import _flows as af
from whatsapp.errors import (
    FlowValidationError,
    Handler,
    InvalidParameterException,
)
from whatsapp.ext import _flows as sf
from whatsapp.models import Flow, FlowValidationIssue, parse_flows


class _Bound:
    """Binds the module-level flow functions to a client (the lead does this on the classes)."""

    def __init__(self, client, mod):
        self._c, self._m = client, mod

    def __getattr__(self, name):
        fn = getattr(self._m, name)
        return lambda *a, **k: fn(self._c, *a, **k)


def make_client(**kw):
    return _Bound(_hn.make_client(**kw), sf)


def make_async(**kw):
    return _Bound(_hn.make_async(**kw), af)


B = "https://graph.facebook.com/v27.0"
W = "555"
F = "777"
ERR = {"error": {"code": 100, "message": "bad"}}
DOC = {"version": "7.0", "screens": []}
DOC_STR = json.dumps(DOC, separators=(",", ":"))


def sync_call(monkeypatch, fn, body=None, status=200):
    calls = patch_request(monkeypatch, resp(status, {"ok": 1} if body is None else body))
    out = fn(make_client(business_account_id=W))
    return out, calls[0]


def async_call(monkeypatch, fn, body=None, status=200):
    fs = install_fake(monkeypatch, FakeResp(status, {"ok": 1} if body is None else body))
    out = asyncio.run(fn(make_async(business_account_id=W)))
    return out, fs.calls[0]


def fields_of(form):
    return {o["name"]: (o.get("filename"), h.get("Content-Type"), v) for o, h, v in form._fields}


CASES = [
    ("create", lambda c: c.create_flow("n", ["SURVEY"], DOC, publish=True, clone_flow_id="9", endpoint_uri="https://x"),
     "POST", f"{B}/{W}/flows",
     {"json": {"name": "n", "categories": ["SURVEY"], "flow_json": DOC_STR, "publish": True,
               "clone_flow_id": "9", "endpoint_uri": "https://x"}}),
    ("create_default", lambda c: c.create_flow("n"), "POST", f"{B}/{W}/flows",
     {"json": {"name": "n", "categories": ["OTHER"]}}),
    ("meta", lambda c: c.update_flow_metadata(F, name="m", categories=["SIGN_UP"], endpoint_uri="u", application_id="1"),
     "POST", f"{B}/{F}",
     {"json": {"name": "m", "categories": ["SIGN_UP"], "endpoint_uri": "u", "application_id": "1"}}),
    ("list", lambda c: c.list_flows(limit=5, after="a"), "GET", f"{B}/{W}/flows",
     {"params": {"limit": 5, "after": "a"}}),
    ("get", lambda c: c.get_flow(F), "GET", f"{B}/{F}",
     {"params": {"fields": "id,name,status,categories,validation_errors"}}),
    ("get_fields", lambda c: c.get_flow(F, fields="id,json_version", health_phone_number_id="123"), "GET", f"{B}/{F}",
     {"params": {"fields": "id,json_version,health_status.phone_number(123)"}}),
    ("preview", lambda c: c.get_flow_preview(F), "GET", f"{B}/{F}",
     {"params": {"fields": "preview.invalidate(false)"}}),
    ("preview_inv", lambda c: c.get_flow_preview(F, invalidate=True), "GET", f"{B}/{F}",
     {"params": {"fields": "preview.invalidate(true)"}}),
    ("assets", lambda c: c.list_flow_assets(F), "GET", f"{B}/{F}/assets", {}),
    ("publish", lambda c: c.publish_flow(F), "POST", f"{B}/{F}/publish", {}),
    ("deprecate", lambda c: c.deprecate_flow(F), "POST", f"{B}/{F}/deprecate", {}),
    ("delete", lambda c: c.delete_flow(F), "DELETE", f"{B}/{F}", {}),
    ("migrate", lambda c: c.migrate_flows("888", ["a", "b"]), "POST", f"{B}/{W}/migrate_flows",
     {"params": {"source_waba_id": "888", "source_flow_names": '["a","b"]'}}),
    ("migrate_all", lambda c: c.migrate_flows("888"), "POST", f"{B}/{W}/migrate_flows",
     {"params": {"source_waba_id": "888"}}),
]
IDS = [c[0] for c in CASES]


@pytest.mark.parametrize("name,fn,method,url,extra", CASES, ids=IDS)
def test_sync(monkeypatch, name, fn, method, url, extra):
    out, (m, u, kw) = sync_call(monkeypatch, fn)
    assert out == {"ok": 1} and m == method and u == url
    for k, v in extra.items():
        assert kw[k] == v
    if not extra.get("json"):
        assert "json" not in kw


@pytest.mark.parametrize("name,fn,method,url,extra", CASES, ids=IDS)
def test_async(monkeypatch, name, fn, method, url, extra):
    out, (m, u, kw) = async_call(monkeypatch, fn)
    assert out == {"ok": 1} and m == method and u == url
    for k, v in extra.items():
        assert kw[k] == v


def test_update_json_sync_multipart(monkeypatch):
    out, (m, u, kw) = sync_call(monkeypatch, lambda c: c.update_flow_json(F, DOC))
    assert (m, u) == ("POST", f"{B}/{F}/assets")
    assert kw["files"] == {"file": ("flow.json", DOC_STR.encode(), "application/json")}
    assert kw["data"] == {"name": "flow.json", "asset_type": "FLOW_JSON"}
    assert not any(k.lower() == "content-type" for k in kw["headers"])
    assert kw["headers"]["Authorization"] == "Bearer t"


def test_update_json_async_multipart(monkeypatch):
    out, (m, u, kw) = async_call(monkeypatch, lambda c: c.update_flow_json(F, DOC))
    assert (m, u) == ("POST", f"{B}/{F}/assets")
    f = fields_of(kw["data"])
    assert f["file"] == ("flow.json", "application/json", DOC_STR.encode())
    assert f["name"][2] == "flow.json" and f["asset_type"][2] == "FLOW_JSON"
    assert not any(k.lower() == "content-type" for k in kw["headers"])


@pytest.mark.parametrize("src", [DOC, DOC_STR, DOC_STR.encode(), " " + json.dumps(DOC, indent=2)])
def test_json_inputs(monkeypatch, src):
    _, (_, _, kw) = sync_call(monkeypatch, lambda c: c.update_flow_json(F, src))
    assert kw["files"]["file"][1] == DOC_STR.encode()


def test_json_from_path(monkeypatch, tmp_path):
    p = tmp_path / "f.json"
    p.write_text(json.dumps(DOC, indent=2))
    for src in (p, str(p)):
        _, (_, _, kw) = sync_call(monkeypatch, lambda c, s=src: c.update_flow_json(F, s))
        assert kw["files"]["file"][1] == DOC_STR.encode()
    _, (_, _, kw) = async_call(monkeypatch, lambda c: c.update_flow_json(F, p))
    assert fields_of(kw["data"])["file"][2] == DOC_STR.encode()


def test_json_invalid(monkeypatch, tmp_path):
    bad = tmp_path / "missing.json"
    for src in ("{nope", b"\xff\xfe", "[1]", 5, bad, tmp_path / "x"):
        with pytest.raises(ValueError):
            sf.normalize_flow_json(src)
    with pytest.raises(ValueError):
        make_client(business_account_id=W).update_flow_json(F, "{nope")
    with pytest.raises(ValueError):
        asyncio.run(make_async(business_account_id=W).update_flow_json(F, "{nope"))


def test_json_too_big(monkeypatch, tmp_path):
    big = {"x": "a" * (10 * 1024 * 1024)}
    with pytest.raises(ValueError, match="10 MB"):
        sf.normalize_flow_json(big)
    with pytest.raises(ValueError, match="10 MB"):
        sf.normalize_flow_json(json.dumps(big))
    p = tmp_path / "big.json"
    p.write_text(json.dumps(big))
    with pytest.raises(ValueError, match="10 MB"):
        sf.normalize_flow_json(p)
    calls = patch_request(monkeypatch, resp(200, {}))
    with pytest.raises(ValueError):
        make_client(business_account_id=W).create_flow("n", flow_json=big)
    assert calls == []


@pytest.mark.parametrize("fn", [
    lambda c: c.create_flow("n", ["BOGUS"]),
    lambda c: c.create_flow("n", []),
    lambda c: c.create_flow("n", publish=True),
    lambda c: c.create_flow("n", clone_flow_id="../x"),
    lambda c: c.update_flow_metadata(F),
    lambda c: c.update_flow_metadata(F, categories=["nope"]),
    lambda c: c.update_flow_metadata("1/2", name="x"),
    lambda c: c.update_flow_json("abc", DOC),
    lambda c: c.list_flows(),  # placeholder replaced below
    lambda c: c.get_flow("../1"),
    lambda c: c.get_flow(F, fields="bogus"),
    lambda c: c.get_flow(F, health_phone_number_id="x"),
    lambda c: c.get_flow_preview("a"),
    lambda c: c.list_flow_assets("a"),
    lambda c: c.download_flow_json("a"),
    lambda c: c.publish_flow("1?x"),
    lambda c: c.deprecate_flow(""),
    lambda c: c.delete_flow("a"),
    lambda c: c.migrate_flows("abc"),
    lambda c: c.migrate_flows("1", []),
    lambda c: c.migrate_flows("1", ["n"] * 101),
])
def test_validation_before_request(monkeypatch, fn):
    calls = patch_request(monkeypatch, resp(200, {}))
    c = make_client(business_account_id=W)
    if fn.__code__.co_consts and "list_flows" in fn.__code__.co_names:
        c = make_client(business_account_id="not-digits")
    with pytest.raises(ValueError):
        fn(c)
    fs = install_fake(monkeypatch, FakeResp(200, {}))
    ac = make_async(business_account_id="not-digits" if "list_flows" in fn.__code__.co_names else W)
    with pytest.raises(ValueError):
        asyncio.run(fn(ac))
    assert calls == [] and fs.calls == []


def test_requires_waba():
    for fn in (lambda c: c.list_flows(), lambda c: c.create_flow("n"), lambda c: c.migrate_flows("1")):
        with pytest.raises(ValueError):
            fn(make_client(business_account_id=None))
        with pytest.raises(ValueError):
            asyncio.run(fn(make_async(business_account_id=None)))


def test_multiple_categories_ok(monkeypatch):
    _, (_, _, kw) = sync_call(monkeypatch, lambda c: c.create_flow("n", ("SIGN_IN", "OTHER")))
    assert kw["json"]["categories"] == ["SIGN_IN", "OTHER"]


# ------------------------------------------------------------- strict mode

VE = [{"error": "INVALID_PROPERTY", "message": "bad prop", "path": "$.screens[0]", "line_start": 3}]


def test_strict_create_and_update(monkeypatch):
    body = {"id": F, "success": True, "validation_errors": VE}
    out, _ = sync_call(monkeypatch, lambda c: c.create_flow("n", flow_json=DOC), body)
    assert out == body  # default: untouched
    with pytest.raises(FlowValidationError) as ei:
        sync_call(monkeypatch, lambda c: c.create_flow("n", flow_json=DOC, strict=True), body)
    e = ei.value
    assert e.errors == VE and e.flow_id == F
    assert "bad prop" in str(e) and "$.screens[0]" in str(e)
    assert isinstance(e, Handler)
    with pytest.raises(FlowValidationError) as ei:
        sync_call(monkeypatch, lambda c: c.update_flow_json(F, DOC, strict=True), {"success": True, "validation_errors": VE})
    assert ei.value.flow_id == F
    with pytest.raises(FlowValidationError):
        async_call(monkeypatch, lambda c: c.create_flow("n", flow_json=DOC, strict=True), body)
    with pytest.raises(FlowValidationError):
        async_call(monkeypatch, lambda c: c.update_flow_json(F, DOC, strict=True), body)
    out, _ = sync_call(monkeypatch, lambda c: c.update_flow_json(F, DOC, strict=True), {"success": True, "validation_errors": []})
    assert out["success"]


# ------------------------------------------------------------ typed errors


@pytest.mark.parametrize("fn", [c[1] for c in CASES], ids=IDS)
def test_meta_errors(monkeypatch, fn):
    with pytest.raises(InvalidParameterException):
        sync_call(monkeypatch, fn, ERR, 400)
    with pytest.raises(InvalidParameterException):
        async_call(monkeypatch, fn, ERR, 400)


def test_meta_error_on_json_upload(monkeypatch):
    with pytest.raises(InvalidParameterException):
        sync_call(monkeypatch, lambda c: c.update_flow_json(F, DOC), ERR, 400)
    with pytest.raises(InvalidParameterException):
        async_call(monkeypatch, lambda c: c.update_flow_json(F, DOC), ERR, 400)


# ----------------------------------------------------------- download json

URL = "https://scontent.xx.fbcdn.net/flow.json?sig=abc"
ASSETS = {"data": [{"name": "x", "asset_type": "OTHER", "download_url": "https://o/x"},
                   {"name": "flow.json", "asset_type": "FLOW_JSON", "download_url": URL}]}


def test_download_sync(monkeypatch):
    dl = resp(200, None)
    dl.content = DOC_STR.encode()
    dl.json.side_effect = ValueError
    calls = patch_request(monkeypatch, resp(200, ASSETS), dl)
    out = make_client(business_account_id=W).download_flow_json(F)
    assert out == DOC
    assert calls[0][1] == f"{B}/{F}/assets"
    m, u, kw = calls[1]
    assert (m, u) == ("GET", URL)
    assert not any(k.lower() == "authorization" for k in kw["headers"])
    assert "Authorization" in calls[0][2]["headers"]


def test_download_async(monkeypatch):
    fs = install_fake(monkeypatch, FakeResp(200, ASSETS), FakeResp(200, text=DOC_STR))
    out = asyncio.run(make_async(business_account_id=W).download_flow_json(F))
    assert out == DOC
    assert fs.calls[0][1] == f"{B}/{F}/assets"
    m, u, kw = fs.calls[1]
    assert (m, u) == ("GET", URL)
    assert not any(k.lower() == "authorization" for k in kw["headers"])


@pytest.mark.parametrize("assets", [
    {"data": [{"asset_type": "FLOW_JSON", "download_url": "http://insecure/x"}]},
    {"data": [{"asset_type": "FLOW_JSON"}]},
    {"data": []},
    {},
])
def test_download_rejects(monkeypatch, assets):
    calls = patch_request(monkeypatch, resp(200, assets))
    with pytest.raises(ValueError):
        make_client(business_account_id=W).download_flow_json(F)
    assert len(calls) == 1
    install_fake(monkeypatch, FakeResp(200, assets))
    with pytest.raises(ValueError):
        asyncio.run(make_async(business_account_id=W).download_flow_json(F))


def test_download_bad_content(monkeypatch):
    fs = install_fake(monkeypatch, FakeResp(200, ASSETS), FakeResp(200, text="[1]"))
    with pytest.raises(ValueError):
        asyncio.run(make_async(business_account_id=W).download_flow_json(F))
    fs = install_fake(monkeypatch, FakeResp(200, ASSETS), FakeResp(403, ERR))
    with pytest.raises(InvalidParameterException):
        asyncio.run(make_async(business_account_id=W).download_flow_json(F))
    assert len(fs.calls) == 2


# ------------------------------------------------------------------ models


def test_models():
    flows = parse_flows({"data": [
        {"id": "1", "name": "a", "status": "DRAFT", "categories": ["OTHER"],
         "validation_errors": [VE[0], "junk"], "json_version": "7.0",
         "preview": {"preview_url": "https://p", "expires_at": "t"},
         "health_status": {"can_send_message": "AVAILABLE"}},
        {"id": "2", "health_status": {"can_send_message": 7}},
        "junk", None,
    ]})
    assert len(flows) == 2
    f = flows[0]
    assert isinstance(f, Flow) and f.status == "DRAFT" and f.categories == ["OTHER"]
    assert f.validation_errors == [FlowValidationIssue(
        error="INVALID_PROPERTY", message="bad prop", path="$.screens[0]", line_start=3)]
    assert f.preview_url == "https://p" and f.preview_expires_at == "t"
    assert f.can_send_message == "AVAILABLE" and flows[1].can_send_message is None
    assert f.raw["id"] == "1"


@pytest.mark.parametrize("bad", [None, [], "x", {"data": None}, {"data": "x"}, {"data": [{"categories": "A", "validation_errors": 3, "preview": 1}]}])
def test_models_tolerant(bad):
    out = parse_flows(bad)
    assert isinstance(out, list)
    for f in out:
        assert f.categories == [] and f.validation_errors == []
    assert Flow.from_dict(None).id is None
    assert FlowValidationIssue.from_dict({"line_start": "x"}).line_start is None
