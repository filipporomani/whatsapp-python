import asyncio
import time

import pytest
import requests
from _helpers_net import FakeResp, install_fake, make_async, make_client, patch_request, resp

from whatsapp._message import AsyncMessage, Message
from whatsapp.errors import InvalidParameterException

DATA = {
    "entry": [{"changes": [{"value": {
        "contacts": [{"profile": {"name": "Bob"}, "wa_id": "39333"}],
        "messages": [{"from": "39333", "id": "wamid.1", "type": "text", "text": {"body": "hello"}}],
    }}]}]
}
OK = {"messages": [{"id": "wamid.2"}]}


def sync_msg(**kw):
    c = make_client()
    return Message(data=DATA, instance=c, **kw), c


def async_msg(**kw):
    c = make_async()
    return AsyncMessage(data=DATA, instance=c, **kw), c


def test_parsing():
    m, _ = sync_msg()
    assert (m.id, m.type, m.to, m.content, m.name) == ("wamid.1", "text", "39333", "hello", "Bob")


@pytest.mark.parametrize("data", [None, {}, {"x": 1}, {"entry": "bad"}, {"entry": [{"changes": [{"value": {"messages": [{"type": "image"}]}}]}]}])
def test_unknown_data_no_crash(data):
    Message(data=data, instance=make_client(), content="c", to="t")
    AsyncMessage(data=data, instance=make_async(), content="c", to="t")


def test_reply_sync(monkeypatch):
    calls = patch_request(monkeypatch, resp(200, OK))
    m, c = sync_msg()
    assert m.reply("yo", preview_url=False) == OK
    meth, url, kw = calls[0]
    assert (meth, url) == ("POST", c.url)
    assert kw["json"] == {
        "messaging_product": "whatsapp", "recipient_type": "individual", "to": "39333", "type": "text",
        "context": {"message_id": "wamid.1"}, "text": {"preview_url": False, "body": "yo"},
    }


def test_reply_no_data(monkeypatch):
    calls = patch_request(monkeypatch, resp(200, OK))
    m = Message(data={}, instance=make_client())
    assert m.reply("x") == {"error": "No data provided"} and calls == []


def test_react_sync(monkeypatch):
    calls = patch_request(monkeypatch, resp(200, OK))
    m, _ = sync_msg()
    m.react("👍")
    assert calls[0][2]["json"]["reaction"] == {"message_id": "wamid.1", "emoji": "👍"}
    assert calls[0][2]["json"]["type"] == "reaction"


def test_mark_read_and_typing_sync(monkeypatch):
    calls = patch_request(monkeypatch, resp(200, {"success": True}))
    m, _ = sync_msg()
    m.mark_as_read()
    assert calls[0][2]["json"] == {"messaging_product": "whatsapp", "status": "read", "message_id": "wamid.1"}
    m.mark_as_read(typing=True)
    assert calls[1][2]["json"]["typing_indicator"] == {"type": "text"}
    m.show_typing()
    assert calls[2][2]["json"]["typing_indicator"] == {"type": "text"}


def test_send_sync(monkeypatch):
    calls = patch_request(monkeypatch, resp(200, OK))
    m = Message(instance=make_client(), content="hi", to="555", data={})
    m.send(sender="main")
    _, url, kw = calls[0]
    assert url.endswith("/v27.0/123/messages")
    assert kw["json"]["to"] == "555" and kw["json"]["text"] == {"preview_url": True, "body": "hi"}


def test_error_typed_sync(monkeypatch):
    patch_request(monkeypatch, resp(400, {"error": {"code": 100, "message": "m"}}))
    m, _ = sync_msg()
    with pytest.raises(InvalidParameterException):
        m.react("x")


def test_async_flows(monkeypatch):
    fs = install_fake(monkeypatch, FakeResp(200, OK))
    m, c = async_msg()

    async def go():
        await m.reply("yo")
        await m.react("x")
        await m.mark_as_read(typing=True)
        await m.show_typing()
        await AsyncMessage(instance=c, content="hi", to="555", data={}).send()

    asyncio.run(go())
    j = [kw["json"] for _, _, kw in fs.calls]
    assert j[0]["context"] == {"message_id": "wamid.1"} and j[0]["text"]["body"] == "yo"
    assert j[1]["reaction"]["emoji"] == "x"
    assert j[2]["typing_indicator"] == {"type": "text"} and j[3]["status"] == "read"
    assert j[4]["to"] == "555" and fs.calls[4][1].endswith("/123/messages")
    assert fs.calls[0][2]["headers"]["Authorization"] == "Bearer t"


def test_async_reply_no_data():
    m = AsyncMessage(data={}, instance=make_async())
    assert asyncio.run(m.reply("x")) == {"error": "No data provided"}


def test_async_error_typed(monkeypatch):
    install_fake(monkeypatch, FakeResp(400, {"error": {"code": 100, "message": "m"}}))
    m, _ = async_msg()
    with pytest.raises(InvalidParameterException):
        asyncio.run(m.react("x"))


def test_authorized_false_on_request_exception(monkeypatch):
    def boom(self, *a, **k):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(requests.Session, "request", boom)
    assert make_client().authorized is False


def test_authorized_401_and_cache(monkeypatch):
    calls = patch_request(monkeypatch, resp(401, {}))
    c = make_client()
    assert c.authorized is False and c.authorized is False
    assert len(calls) == 1


def test_authorized_cache_expires(monkeypatch):
    calls = patch_request(monkeypatch, resp(200, {}))
    c = make_client()
    assert c.authorized is True
    t = time.monotonic()
    monkeypatch.setattr("whatsapp.ext._property.time.monotonic", lambda: t + 61)
    assert c.authorized is True
    assert len(calls) == 2


def test_authorized_failure_not_cached(monkeypatch):
    c = make_client()
    monkeypatch.setattr(requests.Session, "request", lambda *a, **k: (_ for _ in ()).throw(requests.Timeout()))
    assert c.authorized is False
    patch_request(monkeypatch, resp(200, {}))
    assert c.authorized is True


def test_send_custom_json_does_not_mutate_callers_dict():
    from whatsapp._payloads_media import build_custom_json

    original = {"messaging_product": "whatsapp", "type": "audio"}
    built = build_custom_json(original, "15550001111")
    assert built["to"] == "15550001111"
    assert "to" not in original
    # data wins when it already has a recipient
    assert build_custom_json({"to": "1"}, "2")["to"] == "1"


def test_addressing_helper():
    import pytest

    from whatsapp._payloads_common import addressing

    assert addressing("15550001111") == {"to": "15550001111", "recipient_type": "individual"}
    assert addressing("", "US.123") == {"recipient": "US.123", "recipient_type": "individual"}
    # `to` wins when both are given (as in Meta's docs)
    assert "recipient" not in addressing("1", "US.123")
    assert addressing("group-id", recipient_type="group")["recipient_type"] == "group"
    with pytest.raises(ValueError):
        addressing("", None)
