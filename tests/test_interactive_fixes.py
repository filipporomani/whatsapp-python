import asyncio
import warnings

import pytest

from tests._helpers_net import FakeResp, install_fake, make_async, make_client, patch_request, resp

OK = {"messages": [{"id": "wamid.x"}]}
BTNS = {
    "type": "button",
    "body": {"text": "B"},
    "action": {"buttons": [{"type": "reply", "reply": {"id": "a", "title": "A"}}]},
}


def _sync(monkeypatch):
    return make_client(), patch_request(monkeypatch, resp(200, OK))


def _payload(calls):
    return calls[-1][2]["json"]


def _run_async(monkeypatch, name, *a, **kw):
    s = install_fake(monkeypatch, FakeResp(200, OK))
    app = make_async()
    result = asyncio.run(getattr(app, name)(*a, **kw))
    assert result == OK
    return s.calls[-1][2]["json"]


def _async_fail(monkeypatch, name, exc, *a, **kw):
    s = install_fake(monkeypatch, FakeResp(200, OK))
    app = make_async()
    with pytest.raises(exc):
        asyncio.run(getattr(app, name)(*a, **kw))
    assert s.calls == []


def test_send_button_to_and_recipient_type(monkeypatch):
    app, calls = _sync(monkeypatch)
    app.send_button({"body": "b", "action": {"button": "x"}}, "1555", recipient_type="group")
    p = _payload(calls)
    assert p["to"] == "1555" and p["recipient_type"] == "group"
    assert p["interactive"]["type"] == "list"


def test_send_button_bsuid(monkeypatch):
    app, calls = _sync(monkeypatch)
    app.send_button({"body": "b", "action": {"button": "x"}}, recipient="US.1")
    p = _payload(calls)
    assert p["recipient"] == "US.1" and "to" not in p


def test_to_wins_over_recipient(monkeypatch):
    app, calls = _sync(monkeypatch)
    app.send_location_request("where?", "1555", recipient="US.1")
    p = _payload(calls)
    assert p["to"] == "1555" and "recipient" not in p


def test_no_recipient_raises_before_request(monkeypatch):
    app, calls = _sync(monkeypatch)
    with pytest.raises(ValueError):
        app.send_location_request("where?")
    with pytest.raises(ValueError):
        app.send_catalog_message("b")
    assert calls == []


@pytest.mark.parametrize(
    "name,args,kw",
    [
        ("send_reply_button", (BTNS,), {}),
        ("send_cta_url", ("b", "d", "https://x.io"), {}),
        ("send_location_request", ("b",), {}),
        ("send_catalog_message", ("b",), {}),
        ("send_address_message", ("b",), {"country": "IN"}),
        ("send_call_permission_request", (), {}),
    ],
)
def test_bsuid_all_sync(monkeypatch, name, args, kw):
    app, calls = _sync(monkeypatch)
    getattr(app, name)(*args, recipient="US.9", **kw)
    p = _payload(calls)
    assert p["recipient"] == "US.9" and "to" not in p and p["recipient_type"] == "individual"


def test_bsuid_flow_product_productlist(monkeypatch):
    app, calls = _sync(monkeypatch)
    app.send_flow("b", "", "Go", flow_id="1", recipient="US.2")
    assert _payload(calls)["recipient"] == "US.2"
    app.send_product("", "cat", "sku", recipient="US.3")
    assert _payload(calls)["recipient"] == "US.3"
    app.send_product_list("", "cat", "H", "B", [{"title": "t", "product_items": []}], recipient="US.4")
    assert _payload(calls)["recipient"] == "US.4"


def test_bsuid_async_variants(monkeypatch):
    p = _run_async(monkeypatch, "send_location_request", "b", recipient="US.5")
    assert p["recipient"] == "US.5" and "to" not in p
    p = _run_async(monkeypatch, "send_flow", "b", "", "Go", flow_id="1", recipient="US.6", mode="draft")
    assert p["recipient"] == "US.6"
    assert p["interactive"]["action"]["parameters"]["mode"] == "draft"
    p = _run_async(monkeypatch, "send_reply_button", BTNS, "1555", recipient_type="group")
    assert p["recipient_type"] == "group" and p["to"] == "1555"


def test_async_no_recipient_no_request(monkeypatch):
    _async_fail(monkeypatch, "send_cta_url", ValueError, "b", "d", "https://x.io")


@pytest.mark.parametrize("mode", ["draft", "published"])
def test_flow_mode_values(monkeypatch, mode):
    app, calls = _sync(monkeypatch)
    app.send_flow("b", "1555", "Go", flow_id="1", mode=mode)
    assert _payload(calls)["interactive"]["action"]["parameters"]["mode"] == mode


def test_flow_mode_omitted_and_invalid(monkeypatch):
    app, calls = _sync(monkeypatch)
    app.send_flow("b", "1555", "Go", flow_id="1")
    assert "mode" not in _payload(calls)["interactive"]["action"]["parameters"]
    n = len(calls)
    with pytest.raises(ValueError):
        app.send_flow("b", "1555", "Go", flow_id="1", mode="beta")
    assert len(calls) == n


def test_cta_media_header_passthrough(monkeypatch):
    app, calls = _sync(monkeypatch)
    hdr = {"type": "image", "image": {"link": "https://x.io/a.png"}}
    app.send_cta_url("b", "d", "https://x.io", "1555", header=hdr, footer="f")
    i = _payload(calls)["interactive"]
    assert i["header"] == hdr and i["footer"] == {"text": "f"}


def test_cta_string_header_unchanged(monkeypatch):
    app, calls = _sync(monkeypatch)
    app.send_cta_url("b", "d", "https://x.io", "1555", "H", "F")
    i = _payload(calls)["interactive"]
    assert i["header"] == {"type": "text", "text": "H"}


def test_cta_async_video_header(monkeypatch):
    hdr = {"type": "video", "video": {"link": "https://x.io/v.mp4"}}
    p = _run_async(monkeypatch, "send_cta_url", "b", "d", "https://x.io", "1555", header=hdr)
    assert p["interactive"]["header"] == hdr


def test_call_permission_header_footer_dropped_with_warning(monkeypatch):
    app, calls = _sync(monkeypatch)
    with pytest.warns(DeprecationWarning, match="header/footer") as w:
        app.send_call_permission_request("1555", body="b", header="H", footer="F")
    assert w[0].filename == __file__
    i = _payload(calls)["interactive"]
    assert "header" not in i and "footer" not in i and i["body"] == {"text": "b"}


def test_call_permission_no_warning_without_header(monkeypatch):
    app, calls = _sync(monkeypatch)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        app.send_call_permission_request("1555", body="b")
    assert _payload(calls)["interactive"]["action"] == {"name": "call_permission_request"}


def test_call_permission_async_warning(monkeypatch):
    with pytest.warns(DeprecationWarning):
        p = _run_async(monkeypatch, "send_call_permission_request", "1555", footer="F")
    assert "footer" not in p["interactive"]


def test_create_button_requires_action():
    app = make_client()
    with pytest.raises(ValueError, match="action"):
        app.create_button({"body": "b"})


def test_create_button_type_validation():
    app = make_client()
    assert app.create_button({"type": "button", "action": {"x": 1}})["type"] == "button"
    with pytest.raises(ValueError, match="unknown interactive type"):
        app.create_button({"type": "bogus", "action": {"x": 1}})
    assert "action" in app.create_button({"action": {"x": 1}})


def _btn(*pairs):
    return {
        "type": "button",
        "body": {"text": "B"},
        "action": {
            "buttons": [{"type": "reply", "reply": {"id": i, "title": t}} for i, t in pairs]
        },
    }


@pytest.mark.parametrize(
    "button",
    [
        _btn(),
        _btn(("1", "a"), ("2", "b"), ("3", "c"), ("4", "d")),
        _btn(("1", "x" * 21)),
        _btn(("1", "a"), ("2", "a")),
        _btn(("1", "a"), ("1", "b")),
        {"type": "button", "body": {"text": "B"}},
    ],
)
def test_reply_button_limits_no_request(monkeypatch, button):
    app, calls = _sync(monkeypatch)
    with pytest.raises(ValueError):
        app.send_reply_button(button, "1555")
    assert calls == []
    _async_fail(monkeypatch, "send_reply_button", ValueError, button, "1555")


def test_reply_button_valid_three(monkeypatch):
    app, calls = _sync(monkeypatch)
    app.send_reply_button(_btn(("1", "a" * 20), ("2", "b"), ("3", "c")), "1555")
    assert _payload(calls)["to"] == "1555"
