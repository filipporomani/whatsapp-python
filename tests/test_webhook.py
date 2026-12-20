import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from whatsapp import WhatsApp
from whatsapp._webhook import (
    MemoryDedupe,
    compute_signature,
    split_events,
    tokens_match,
    verify_signature,
)
from whatsapp.models import StatusUpdate


def make(**kw):
    args = dict(token="t", phone_number_id={1: "123"}, update_check=False,
                version="v27.0", verify_token="verify-me", logger=False, debug=False)
    args.update(kw)
    return WhatsApp(**args)


def msg_payload(*ids, contacts=None):
    msgs = [{"from": f"1555000{i}", "id": mid, "timestamp": "1", "type": "text",
             "text": {"body": f"b{mid}"}} for i, mid in enumerate(ids)]
    cons = contacts or [{"wa_id": f"1555000{i}", "profile": {"name": f"N{i}"}}
                        for i in range(len(ids))]
    return {"entry": [{"id": "e", "changes": [{"field": "messages", "value": {
        "contacts": cons, "messages": msgs}}]}]}


def post(c, payload, **kw):
    return c.post("/", content=json.dumps(payload), **kw)


def test_verify_ok_and_bad():
    c = TestClient(make().app)
    r = c.get("/", params={"hub.mode": "subscribe", "hub.verify_token": "verify-me", "hub.challenge": "42"})
    assert (r.status_code, r.text) == (200, "42")
    r = c.get("/", params={"hub.mode": "subscribe", "hub.verify_token": "no", "hub.challenge": "42"})
    assert (r.status_code, r.text) == (403, "Verification failed")


def test_empty_verify_token_rejected():
    c = TestClient(make(verify_token="").app)
    r = c.get("/", params={"hub.mode": "subscribe", "hub.verify_token": "", "hub.challenge": "1"})
    assert r.status_code == 403


def test_wrong_mode_rejected():
    c = TestClient(make().app)
    r = c.get("/", params={"hub.mode": "unsubscribe", "hub.verify_token": "verify-me", "hub.challenge": "1"})
    assert r.status_code == 403


def test_signature_checks():
    wa = make(app_secret="s3")
    got = []
    wa.on_message(lambda m: got.append(m))
    c = TestClient(wa.app)
    body = json.dumps(msg_payload("a1")).encode()
    assert c.post("/", content=body).status_code == 403
    assert c.post("/", content=body, headers={"X-Hub-Signature-256": "sha256=bad"}).status_code == 403
    r = c.post("/", content=body, headers={"X-Hub-Signature-256": compute_signature("s3", body)})
    assert r.status_code == 200
    assert len(got) == 1


def test_invalid_json():
    c = TestClient(make().app)
    assert c.post("/", content=b"{not json").status_code == 400
    assert c.post("/", content=b"[1]").status_code == 400


def test_batched_messages_per_message_contacts():
    wa = make()
    got = []
    wa.on_message(lambda m: got.append((m.id, m.sender, m.name)))
    c = TestClient(wa.app)
    assert post(c, msg_payload("m1", "m2")).status_code == 200
    assert got == [("m1", "15550000", "N0"), ("m2", "15550001", "N1")]


def test_duplicate_handled_once():
    wa = make()
    got = []
    wa.on_message(lambda m: got.append(m.id))
    c = TestClient(wa.app)
    post(c, msg_payload("d1"))
    post(c, msg_payload("d1"))
    assert got == ["d1"]


def test_handler_error_500_and_retry_reprocessed():
    wa = make()
    state = {"n": 0}

    async def h(m):
        state["n"] += 1
        if state["n"] == 1:
            raise RuntimeError("secret-boom")

    wa.on_message(h)
    c = TestClient(wa.app)
    r = post(c, msg_payload("e1"))
    assert r.status_code == 500
    assert "secret-boom" not in r.text
    assert post(c, msg_payload("e1")).status_code == 200
    assert state["n"] == 2


def test_on_text_dispatch_and_message_handler():
    wa = make()
    texts, allm = [], []
    wa.on_text(lambda m: texts.append(m.id))
    wa.on_message(lambda m: allm.append(m.id))
    c = TestClient(wa.app)
    post(c, msg_payload("t1"))
    img = msg_payload("i1")
    m = img["entry"][0]["changes"][0]["value"]["messages"][0]
    m["type"] = "image"; m["image"] = {"id": "x", "mime_type": "image/jpeg"}; del m["text"]
    post(c, img)
    assert texts == ["t1"]
    assert allm == ["t1", "i1"]


def test_on_status():
    wa = make()
    got = []
    wa.on_status(lambda s: got.append(s))
    c = TestClient(wa.app)
    p = {"entry": [{"changes": [{"field": "messages", "value": {"statuses": [
        {"id": "w1", "status": "delivered", "timestamp": "1", "recipient_id": "1555"}]}}]}]}
    assert post(c, p).status_code == 200
    assert len(got) == 1 and isinstance(got[0], StatusUpdate)


def test_custom_webhook_path():
    wa = make(webhook_path="/hook")
    c = TestClient(wa.app)
    r = c.get("/hook", params={"hub.mode": "subscribe", "hub.verify_token": "verify-me", "hub.challenge": "9"})
    assert r.text == "9"
    assert c.get("/", params={"hub.verify_token": "verify-me"}).status_code == 404


def test_router_mounted_in_user_app():
    wa = make()
    got = []
    wa.on_message(lambda m: got.append(m.id))
    app = FastAPI()
    app.include_router(wa.router, prefix="/wa")
    c = TestClient(app)
    assert c.post("/wa/", content=json.dumps(msg_payload("r1"))).status_code == 200
    assert got == ["r1"]


def test_split_events_shapes():
    out = list(split_events(msg_payload("a", "b")))
    assert [k for k, _ in out] == ["message", "message"]
    assert list(split_events({"entry": "x"})) == []
    assert list(split_events([])) == []
    other = {"entry": [{"changes": [{"field": "x", "value": {"k": 1}}]}]}
    assert list(split_events(other))[0][0] == "other"


def test_signature_and_token_units():
    sig = compute_signature("k", b"body")
    assert sig.startswith("sha256=")
    assert verify_signature("k", b"body", sig)
    assert not verify_signature("k", b"body2", sig)
    assert not verify_signature("", b"body", sig)
    assert not verify_signature("k", b"body", None)
    assert tokens_match("a", "a")
    assert not tokens_match("a", "b")
    assert not tokens_match("", "")
    assert not tokens_match("a", None)


def test_memory_dedupe_eviction():
    d = MemoryDedupe(2)
    assert d.begin("a") and d.begin("b")
    assert not d.begin("a")  # refreshes a
    assert d.begin("c")      # evicts b
    assert d.begin("b")
    d.discard("a")
    assert d.begin("a")
