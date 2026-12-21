"""E2E: conversation listeners over a real uvicorn server with signed webhooks."""

from __future__ import annotations

import asyncio
import json
import socket
import threading
import time

import httpx
import pytest
import uvicorn

from whatsapp import AsyncWhatsApp, ListenerTimeout, WhatsApp, filters
from whatsapp._webhook import compute_signature

SECRET = "app-secret-for-tests"


def _payload(msg_id: str, body: str, user: str = "15551234567") -> dict:
    return {
        "object": "whatsapp_business_account",
        "entry": [{"id": "W", "changes": [{"field": "messages", "value": {
            "messaging_product": "whatsapp",
            "metadata": {"phone_number_id": "1"},
            "contacts": [{"wa_id": user, "profile": {"name": "A"}}],
            "messages": [{"from": user, "id": msg_id, "timestamp": "1",
                          "type": "text", "text": {"body": body}}],
        }}]}],
    }


def _post(port, payload, timeout=5.0):
    raw = json.dumps(payload).encode()
    return httpx.post(
        f"http://127.0.0.1:{port}/", content=raw, timeout=timeout,
        headers={"content-type": "application/json",
                 "x-hub-signature-256": compute_signature(SECRET, raw)},
    )


def _serve(wa):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = uvicorn.Server(uvicorn.Config(wa.app, host="127.0.0.1", port=port, log_level="error"))
    th = threading.Thread(target=srv.run, daemon=True)
    th.start()
    for _ in range(200):
        if srv.started:
            break
        time.sleep(0.02)
    assert srv.started
    return srv, th, port


def _stop(srv, th):
    srv.should_exit = True
    th.join(5)


def _wait(cond, t=3.0):
    end = time.time() + t
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.01)
    return False


def _client(cls, **kw):
    return cls(token="t", phone_number_id={"main": "1"}, app_secret=SECRET,
               version="v27.0", logger=False, **kw)


@pytest.mark.parametrize("bg", [False, True])
def test_async_handler_resumes(bg):
    wa = _client(AsyncWhatsApp, background_handlers=bg)
    out, regular = [], []

    @wa.on_message
    async def handler(msg):
        regular.append(msg.content)
        if msg.content == "start":
            reply = await wa.listen(msg, timeout=5)
            out.append(reply.content)

    srv, th, port = _serve(wa)
    try:
        r1 = {}
        t = threading.Thread(target=lambda: r1.update(r=_post(port, _payload("m1", "start"))))
        t.start()
        assert _wait(lambda: len(wa.listeners) == 1)
        if bg:
            t.join(2)
            assert r1["r"].status_code == 200 and not out  # returned while waiting
        assert _post(port, _payload("m2", "answer")).status_code == 200
        t.join(5)
        assert _wait(lambda: out == ["answer"])
        assert r1["r"].status_code == 200
        assert regular == ["start"]  # consumed message skipped regular handler
        assert len(wa.listeners) == 0
    finally:
        _stop(srv, th)


@pytest.mark.parametrize("bg", [False, True])
def test_sync_handler_resumes(bg):
    wa = _client(WhatsApp, background_handlers=bg)
    out = []

    @wa.on_text
    def handler(msg):
        if msg.content == "start":
            out.append(wa.listen(msg, filters=filters.text, timeout=5).content)

    srv, th, port = _serve(wa)
    try:
        t = threading.Thread(target=lambda: _post(port, _payload("m1", "start")))
        t.start()
        assert _wait(lambda: len(wa.listeners) == 1)
        assert _post(port, _payload("m2", "yo")).status_code == 200
        t.join(5)
        assert _wait(lambda: out == ["yo"])
    finally:
        _stop(srv, th)


def test_background_returns_immediately_and_other_user_ignored():
    wa = _client(AsyncWhatsApp, background_handlers=True)
    out, regular = [], []

    @wa.on_message
    async def handler(msg):
        regular.append((msg.sender, msg.content))
        if msg.content == "start":
            out.append((await wa.listen(msg, timeout=5)).content)

    srv, th, port = _serve(wa)
    try:
        t0 = time.time()
        assert _post(port, _payload("m1", "start")).status_code == 200
        assert time.time() - t0 < 2 and not out
        assert _wait(lambda: len(wa.listeners) == 1)
        _post(port, _payload("m2", "intruder", user="19998887777"))
        assert _wait(lambda: ("19998887777", "intruder") in regular)
        assert not out and len(wa.listeners) == 1
        _post(port, _payload("m3", "mine"))
        assert _wait(lambda: out == ["mine"])
        assert ("15551234567", "mine") not in regular
    finally:
        _stop(srv, th)


def test_timeout_raises():
    wa = _client(AsyncWhatsApp, background_handlers=True)
    errs = []

    @wa.on_message
    async def handler(msg):
        try:
            await wa.listen(msg, timeout=0.2)
        except ListenerTimeout as e:
            errs.append(e)

    srv, th, port = _serve(wa)
    try:
        assert _post(port, _payload("m1", "start")).status_code == 200
        assert _wait(lambda: len(errs) == 1)
        assert len(wa.listeners) == 0
    finally:
        _stop(srv, th)


def test_listener_consume_false_runs_handlers_too():
    wa = _client(AsyncWhatsApp, listener_consume=False, background_handlers=True)
    seen, got = [], []

    @wa.on_message
    async def handler(msg):
        seen.append(msg.content)
        if msg.content == "start":
            got.append((await wa.listen(msg, timeout=5)).content)

    srv, th, port = _serve(wa)
    try:
        _post(port, _payload("m1", "start"))
        assert _wait(lambda: len(wa.listeners) == 1)
        _post(port, _payload("m2", "next"))
        assert _wait(lambda: got == ["next"] and seen == ["start", "next"])
    finally:
        _stop(srv, th)


def test_default_mode_unchanged_and_filtered_handlers():
    wa = _client(WhatsApp)
    seen = []
    wa.on_message(lambda m: seen.append(("start", m.content)), filters=filters.startswith("/start"))
    wa.on_message(lambda m: seen.append(("other", m.content)), filters=filters.regex("^o"))
    wa.on_message(lambda m: seen.append(("general", m.content)))

    boom = []

    srv, th, port = _serve(wa)
    try:
        assert _post(port, _payload("a", "/start x")).status_code == 200
        assert _post(port, _payload("b", "ok")).status_code == 200
        assert _post(port, _payload("c", "zzz")).status_code == 200
        assert _post(port, _payload("c", "zzz")).status_code == 200  # duplicate
        assert seen == [("start", "/start x"), ("other", "ok"), ("general", "zzz")]

        wa.on_message(lambda m: 1 / 0, filters=filters.equals("boom"))
        assert _post(port, _payload("d", "boom")).status_code == 500
        assert _post(port, _payload("d", "boom")).status_code == 500  # retry reprocessed
        assert boom == []
    finally:
        _stop(srv, th)


def test_background_error_releases_dedupe():
    wa = _client(AsyncWhatsApp, background_handlers=True)
    calls = []

    @wa.on_message
    async def handler(msg):
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("boom")

    srv, th, port = _serve(wa)
    try:
        assert _post(port, _payload("m1", "x")).status_code == 200
        assert _wait(lambda: len(calls) == 1 and not wa._bg_tasks)
        assert _post(port, _payload("m1", "x")).status_code == 200  # retry processed
        assert _wait(lambda: len(calls) == 2)
    finally:
        _stop(srv, th)


def test_shutdown_cancels_pending_tasks():
    wa = _client(AsyncWhatsApp, background_handlers=True)

    @wa.on_message
    async def handler(msg):
        await asyncio.sleep(60)

    srv, th, port = _serve(wa)
    _post(port, _payload("m1", "x"))
    assert _wait(lambda: len(wa._bg_tasks) == 1)
    t0 = time.time()
    _stop(srv, th)
    assert not th.is_alive() and time.time() - t0 < 4
