import json as _json
from unittest.mock import Mock

import requests

from whatsapp import AsyncWhatsApp, WhatsApp


def make_client(**kw):
    kw.setdefault("business_account_id", "waba1")
    return WhatsApp(token="t", phone_number_id={"main": "123"}, version="v27.0", logger=False, **kw)


def make_async(**kw):
    kw.setdefault("business_account_id", "waba1")
    return AsyncWhatsApp(token="t", phone_number_id={"main": "123"}, version="v27.0", logger=False, **kw)


def resp(status=200, body=None, text=None, headers=None, content=b""):
    r = Mock()
    r.status_code = status
    if body is None:
        r.json.side_effect = ValueError("no json")
    else:
        r.json.return_value = body
    r.text = text if text is not None else (_json.dumps(body) if body is not None else "")
    r.headers = headers or {}
    r.content = content
    return r


class FakeResp:
    def __init__(self, status=200, body=None, text=None, headers=None, data=b""):
        self.status = status
        self._text = text if text is not None else (_json.dumps(body) if body is not None else "")
        self.headers = headers or {}
        self._data = data
        self.released = False

    async def text(self):
        return self._text

    async def read(self):
        return self._data

    def release(self):
        self.released = True


class FakeSession:
    instances = []
    queue = []  # responses to return in order; last repeats
    calls = []

    def __init__(self, *a, **kw):
        self.kwargs = kw
        self.closed = False
        FakeSession.instances.append(self)

    async def request(self, method, url, **kw):
        FakeSession.calls.append((method, url, kw))
        q = FakeSession.queue
        return q.pop(0) if len(q) > 1 else q[0]

    async def close(self):
        self.closed = True


def install_fake(monkeypatch, *responses):
    FakeSession.instances = []
    FakeSession.calls = []
    FakeSession.queue = list(responses)
    monkeypatch.setattr("whatsapp._http.aiohttp.ClientSession", FakeSession)
    return FakeSession


def patch_request(monkeypatch, *responses):
    calls = []
    q = list(responses)

    def fake(self, method, url, **kw):
        calls.append((method, url, kw))
        return q.pop(0) if len(q) > 1 else q[0]

    monkeypatch.setattr(requests.Session, "request", fake)
    return calls
