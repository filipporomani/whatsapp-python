"""WhatsApp Flows endpoint: Meta is simulated exactly as the docs describe."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import logging
import os
import socket
import threading
import time

import pytest

pytest.importorskip("cryptography")

import httpx  # noqa: E402
import uvicorn  # noqa: E402
from cryptography.hazmat.primitives import hashes, serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import padding  # noqa: E402
from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # noqa: E402
from fastapi import FastAPI  # noqa: E402

from whatsapp._webhook import compute_signature  # noqa: E402
from whatsapp.flows_endpoint import (  # noqa: E402
    FlowDecryptionError,
    FlowEndpoint,
    FlowRequest,
    FlowTokenInvalid,
    complete,
    generate_key_pair,
    next_screen,
)

SECRET = "app-secret-for-tests"
PRIVATE, PUBLIC = generate_key_pair()


def meta_request(payload: dict, public_pem: str = PUBLIC):
    """Build the encrypted body Meta sends; returns (body_dict, aes_key, iv)."""
    pub = serialization.load_pem_public_key(public_pem.encode())
    aes_key, iv = os.urandom(16), os.urandom(16)
    enc_key = pub.encrypt(
        aes_key,
        padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None),
    )
    data = AESGCM(aes_key).encrypt(iv, json.dumps(payload).encode(), None)  # tag appended
    body = {
        "encrypted_flow_data": base64.b64encode(data).decode(),
        "encrypted_aes_key": base64.b64encode(enc_key).decode(),
        "initial_vector": base64.b64encode(iv).decode(),
    }
    return body, aes_key, iv


def client_decrypt(text: str, aes_key: bytes, iv: bytes) -> dict:
    flipped = bytes(b ^ 0xFF for b in iv)
    return json.loads(AESGCM(aes_key).decrypt(flipped, base64.b64decode(text), None))


def call(ep, payload, *, sign=True, headers=None, raw=None):
    body, key, iv = meta_request(payload)
    raw_body = raw if raw is not None else json.dumps(body).encode()
    hdrs = dict(headers or {})
    if sign and ep.app_secret:
        hdrs["X-Hub-Signature-256"] = compute_signature(ep.app_secret, raw_body)
    status, text, ctype = asyncio.run(ep.handle(raw_body, hdrs))
    return status, text, ctype, key, iv


def make_ep(**kw):
    ep = FlowEndpoint(PRIVATE, **kw)

    @ep.on_init
    def init(req: FlowRequest):
        return next_screen("WELCOME", {"token": req.flow_token})

    @ep.on_back
    async def back(req):
        return next_screen("PREV")

    @ep.on_data_exchange
    def fallback(req):
        return next_screen("OTHER", {"echo": req.data})

    @ep.on_data_exchange(screen="PICK")
    async def pick(req):
        return complete(req.flow_token, choice=req.data["choice"])

    return ep


def ok(ep, payload):
    status, text, ctype, key, iv = call(ep, payload)
    assert status == 200 and ctype == "text/plain"
    return client_decrypt(text, key, iv)


BASE = {"version": "3.0", "flow_token": "tok-1"}


def test_routing_and_helpers():
    ep = make_ep()
    assert ok(ep, {**BASE, "action": "INIT"}) == {"screen": "WELCOME", "data": {"token": "tok-1"}}
    assert ok(ep, {**BASE, "action": "BACK", "screen": "S"}) == {"screen": "PREV", "data": {}}
    assert ok(ep, {**BASE, "action": "data_exchange", "screen": "X", "data": {"a": 1}}) == {
        "screen": "OTHER",
        "data": {"echo": {"a": 1}},
    }
    done = ok(ep, {**BASE, "action": "data_exchange", "screen": "PICK", "data": {"choice": "b"}})
    assert done == {
        "screen": "SUCCESS",
        "data": {"extension_message_response": {"params": {"flow_token": "tok-1", "choice": "b"}}},
    }
    assert next_screen("A", error_message="no")["data"]["error_message"] == "no"


def test_ping_and_error_ack():
    ep = FlowEndpoint(PRIVATE)
    assert ok(ep, {"version": "3.0", "action": "ping"}) == {"data": {"status": "active"}}
    seen = []
    ep.on_error(lambda req: seen.append(req.data["error"]))
    err = {**BASE, "action": "data_exchange", "screen": "S",
           "data": {"error": "invalid-screen", "error_message": "m"}}
    assert ok(ep, err) == {"data": {"acknowledged": True}}
    assert seen == ["invalid-screen"]
    # without a handler it is still acknowledged
    assert ok(FlowEndpoint(PRIVATE), err) == {"data": {"acknowledged": True}}


def test_undecryptable_is_421():
    ep = make_ep()
    body, _, _ = meta_request({**BASE, "action": "INIT"})
    raw = json.loads(json.dumps(body))
    ct = bytearray(base64.b64decode(raw["encrypted_flow_data"]))
    ct[0] ^= 1
    tampered = {**raw, "encrypted_flow_data": base64.b64encode(bytes(ct)).decode()}
    assert asyncio.run(ep.handle(json.dumps(tampered).encode(), {}))[0] == 421
    other_pub = generate_key_pair()[1]
    wrong, _, _ = meta_request({**BASE, "action": "INIT"}, other_pub)
    assert asyncio.run(ep.handle(json.dumps(wrong).encode(), {}))[0] == 421
    for bad in ({}, {**raw, "initial_vector": "!!"}, {**raw, "initial_vector": "AAAA"},
                {**raw, "encrypted_flow_data": "AAAA"}, {**raw, "encrypted_aes_key": 5}):
        assert asyncio.run(ep.handle(json.dumps(bad).encode(), {}))[0] == 421
    with pytest.raises(FlowDecryptionError):
        ep.decrypt_request({})


def test_bad_json_is_400():
    ep = make_ep()
    assert asyncio.run(ep.handle(b"not json", {}))[0] == 400
    assert asyncio.run(ep.handle(b"[1]", {}))[0] == 400


def test_signature():
    ep = make_ep(app_secret=SECRET)
    assert call(ep, {**BASE, "action": "INIT"})[0] == 200
    assert call(ep, {**BASE, "action": "INIT"}, sign=False)[0] == 432
    assert call(ep, {**BASE, "action": "INIT"}, sign=False,
                headers={"X-Hub-Signature-256": "sha256=00"})[0] == 432
    # header lookup is case-insensitive
    body, _, _ = meta_request({**BASE, "action": "INIT"})
    raw = json.dumps(body).encode()
    h = {"x-hub-signature-256": compute_signature(SECRET, raw)}
    assert asyncio.run(ep.handle(raw, h))[0] == 200
    assert ep.verify_signature(raw, h["x-hub-signature-256"]) and not ep.verify_signature(raw, None)


def _jwt(secret, claims, alg="HS256"):
    def enc(o):
        return base64.urlsafe_b64encode(json.dumps(o).encode()).rstrip(b"=").decode()

    head, body = enc({"alg": alg, "typ": "JWT"}), enc(claims)
    sig = hmac.new(secret.encode(), f"{head}.{body}".encode(), hashlib.sha256).digest()
    return f"{head}.{body}.{base64.urlsafe_b64encode(sig).rstrip(b'=').decode()}"


def test_flow_token_signature():
    ep = make_ep(app_secret=SECRET)
    good = {**BASE, "action": "INIT", "flow_token_signature": _jwt(SECRET, {"flow_token": "tok-1"})}
    assert call(ep, good)[0] == 200
    for sig in (_jwt("other", {"flow_token": "tok-1"}), _jwt(SECRET, {"flow_token": "evil"}),
                _jwt(SECRET, {"flow_token": "tok-1"}, alg="none"), "a.b", "x.y.z", 5):
        assert call(ep, {**good, "flow_token_signature": sig})[0] == 432
    assert call(ep, {**BASE, "action": "INIT"})[0] == 200  # absent: optional
    strict = make_ep(app_secret=SECRET, require_flow_token_signature=True)
    assert call(strict, {**BASE, "action": "INIT"})[0] == 432
    assert call(strict, good)[0] == 200


def test_flow_token_invalid_427():
    ep = make_ep(verify_flow_token=lambda t: t != "tok-1")
    status, text, ctype, _, _ = call(ep, {**BASE, "action": "INIT"})
    assert status == 427 and json.loads(text) == {"error_msg": "Flow token is no longer valid"}
    assert call(ep, {**BASE, "flow_token": "fresh", "action": "INIT"})[0] == 200
    ep2 = FlowEndpoint(PRIVATE)

    @ep2.on_init
    async def init(req):
        raise FlowTokenInvalid("already placed")

    assert json.loads(call(ep2, {**BASE, "action": "INIT"})[1]) == {"error_msg": "already placed"}


def test_handler_exception_does_not_leak(caplog):
    ep = FlowEndpoint(PRIVATE)

    @ep.on_data_exchange
    def boom(req):
        raise RuntimeError(f"secret {req.data['phone']} {req.flow_token}")

    caplog.set_level(logging.DEBUG)
    status, text, ctype, _, _ = call(
        ep, {**BASE, "flow_token": "TOKEN-XYZ", "action": "data_exchange", "screen": "S",
             "data": {"phone": "15551234567"}}
    )
    assert status == 500
    for leaked in ("15551234567", "TOKEN-XYZ", "secret"):
        assert leaked not in text and leaked not in caplog.text
    # no handler / non-dict result are generic 500s too
    assert call(ep, {**BASE, "action": "INIT"})[0] == 500
    ep.on_init(lambda req: "nope")
    assert call(ep, {**BASE, "action": "INIT"})[0] == 500


def test_handlers_run_off_loop_for_sync():
    ep = FlowEndpoint(PRIVATE)
    names = []

    @ep.on_init
    def init(req):
        names.append(threading.current_thread().name)
        return next_screen("A")

    assert call(ep, {**BASE, "action": "INIT"})[0] == 200
    assert names and names[0] != threading.main_thread().name


def test_generate_key_pair_passphrase_roundtrip():
    priv, pub = generate_key_pair(passphrase="pw")
    assert "ENCRYPTED PRIVATE KEY" in priv and "PUBLIC KEY" in pub and "PRIVATE" not in pub
    ep = FlowEndpoint(priv, "pw")
    ep.on_init(lambda r: next_screen("A"))
    body, key, iv = meta_request({**BASE, "action": "INIT"}, pub)
    status, text, _ = asyncio.run(ep.handle(json.dumps(body).encode(), {}))
    assert status == 200 and client_decrypt(text, key, iv)["screen"] == "A"
    with pytest.raises(ValueError):
        FlowEndpoint(priv, "wrong")
    with pytest.raises(ValueError):
        FlowEndpoint(priv)
    with pytest.raises(ValueError):
        FlowEndpoint("garbage")


def test_private_key_from_path(tmp_path):
    p = tmp_path / "k.pem"
    p.write_text(PRIVATE)
    assert FlowEndpoint(p).decrypt_request(meta_request({"action": "ping"})[0])[0] == {"action": "ping"}
    assert FlowEndpoint(PRIVATE.encode()) is not None


# ------------------------------------------------------------- real uvicorn


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture()
def server():
    ep = make_ep(app_secret=SECRET)
    app = FastAPI()
    app.include_router(ep.router("/flow"))
    port = _free_port()
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    t = threading.Thread(target=srv.run, daemon=True)
    t.start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.05)
    else:  # pragma: no cover
        pytest.fail("uvicorn did not start")
    yield f"http://127.0.0.1:{port}/flow"
    srv.should_exit = True
    t.join(timeout=5)


def test_router_over_real_http(server):
    body, key, iv = meta_request({**BASE, "action": "INIT"})
    raw = json.dumps(body).encode()
    sig = {"X-Hub-Signature-256": compute_signature(SECRET, raw), "Content-Type": "application/json"}
    r = httpx.post(server, content=raw, headers=sig, timeout=10)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/plain")
    assert client_decrypt(r.text, key, iv)["screen"] == "WELCOME"
    assert httpx.post(server, content=raw, timeout=10).status_code == 432
    assert httpx.post(server, content=b"x", headers=sig, timeout=10).status_code == 432
    bad = b"{}"
    bad_sig = {"X-Hub-Signature-256": compute_signature(SECRET, bad)}
    assert httpx.post(server, content=bad, headers=bad_sig, timeout=10).status_code == 421


def test_back_falls_back_to_data_exchange_handlers():
    ep = FlowEndpoint(PRIVATE)

    @ep.on_data_exchange(screen="PICK")
    def scoped(req):
        return next_screen("FROM_SCOPED")

    @ep.on_data_exchange
    def generic(req):
        return next_screen("FROM_GENERIC")

    assert ok(ep, {**BASE, "action": "BACK", "screen": "PICK"})["screen"] == "FROM_SCOPED"
    assert ok(ep, {**BASE, "action": "BACK", "screen": "OTHER"})["screen"] == "FROM_GENERIC"
    # nothing registered at all: still a generic 500, never a leak
    status, text, _, _, _ = call(FlowEndpoint(PRIVATE), {**BASE, "action": "BACK", "screen": "S"})
    assert status == 500 and text == "{}"
