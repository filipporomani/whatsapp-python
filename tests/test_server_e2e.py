"""End-to-end webhook test against a real uvicorn server on localhost.

Everything Meta does is reproduced faithfully: raw JSON body, HMAC-SHA256
signature header, GET handshake. Only the network hop from Meta is missing.
"""

from __future__ import annotations

import json
import socket
import threading
import time

import httpx
import pytest
import uvicorn

from whatsapp import WhatsApp
from whatsapp._webhook import compute_signature

SECRET = "app-secret-for-tests"


def _payload(msg_id: str, body: str = "hello") -> dict:
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "WABA",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "messaging_product": "whatsapp",
                            "contacts": [{"wa_id": "15551234567", "profile": {"name": "Ada"}}],
                            "messages": [
                                {
                                    "from": "15551234567",
                                    "id": msg_id,
                                    "timestamp": "1700000000",
                                    "type": "text",
                                    "text": {"body": body},
                                }
                            ],
                        },
                    }
                ],
            }
        ],
    }


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture()
def server():
    wa = WhatsApp(
        token="t",
        phone_number_id={"main": "1"},
        verify_token="verify-me",
        app_secret=SECRET,
        version="v27.0",
        logger=False,
    )
    seen: list[str] = []
    threads: set[str] = set()

    @wa.on_text
    def on_text(msg):  # sync handler: must run off the event loop thread
        seen.append(msg.content)
        threads.add(threading.current_thread().name)

    port = _free_port()
    config = uvicorn.Config(wa.app, host="127.0.0.1", port=port, log_level="error")
    srv = uvicorn.Server(config)
    thread = threading.Thread(target=srv.run, daemon=True)
    thread.start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.05)
    else:  # pragma: no cover
        pytest.fail("uvicorn did not start")
    yield f"http://127.0.0.1:{port}", seen, threads
    srv.should_exit = True
    thread.join(timeout=5)


def _post(url: str, payload: dict, secret: str | None = SECRET, **headers):
    body = json.dumps(payload).encode()
    hdrs = {"Content-Type": "application/json", **headers}
    if secret is not None:
        hdrs["X-Hub-Signature-256"] = compute_signature(secret, body)
    return httpx.post(url, content=body, headers=hdrs, timeout=10)


def test_handshake_over_real_http(server):
    url, _, _ = server
    ok = httpx.get(
        url,
        params={"hub.mode": "subscribe", "hub.verify_token": "verify-me", "hub.challenge": "1158201444"},
    )
    assert ok.status_code == 200 and ok.text == "1158201444"
    bad = httpx.get(url, params={"hub.mode": "subscribe", "hub.verify_token": "nope", "hub.challenge": "1"})
    assert bad.status_code == 403


def test_signed_message_is_handled_once_even_if_redelivered(server):
    url, seen, threads = server
    assert _post(url, _payload("wamid.A", "ciao")).status_code == 200
    assert _post(url, _payload("wamid.A", "ciao")).status_code == 200  # Meta retry
    assert seen == ["ciao"]
    assert threads and "MainThread" not in threads


def test_unsigned_or_wrongly_signed_requests_are_rejected(server):
    url, seen, _ = server
    assert _post(url, _payload("wamid.B"), secret=None).status_code == 403
    assert _post(url, _payload("wamid.B"), secret="wrong").status_code == 403
    assert seen == []


def test_batched_delivery_dispatches_every_message(server):
    url, seen, _ = server
    payload = _payload("wamid.C1", "uno")
    extra = _payload("wamid.C2", "due")["entry"][0]["changes"][0]["value"]["messages"][0]
    payload["entry"][0]["changes"][0]["value"]["messages"].append(extra)
    assert _post(url, payload).status_code == 200
    assert sorted(seen) == ["due", "uno"]


def test_garbage_body_is_a_400_not_a_crash(server):
    url, _, _ = server
    body = b"not json"
    r = httpx.post(
        url,
        content=body,
        headers={"X-Hub-Signature-256": compute_signature(SECRET, body)},
        timeout=10,
    )
    assert r.status_code == 400
    # server still alive afterwards
    assert httpx.get(url, params={"hub.verify_token": "x"}).status_code == 403
