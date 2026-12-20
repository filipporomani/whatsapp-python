import asyncio
import logging

import pytest
from fastapi.testclient import TestClient

from tests.test_webhook import make, msg_payload, post
from whatsapp.dedupe import AsyncRedisDedupe, MemoryDedupe, RedisDedupe


class FakeRedis:
    def __init__(self, fail=False):
        self.data = {}
        self.calls = []
        self.fail = fail

    def set(self, name, value, nx=False, ex=None):
        self.calls.append((name, value, nx, ex))
        if self.fail:
            raise RuntimeError("down")
        if nx and name in self.data:
            return None
        self.data[name] = value
        return True

    def delete(self, name):
        if self.fail:
            raise RuntimeError("down")
        self.data.pop(name, None)


class FakeAsyncRedis(FakeRedis):
    async def set(self, name, value, nx=False, ex=None):
        return FakeRedis.set(self, name, value, nx=nx, ex=ex)

    async def delete(self, name):
        return FakeRedis.delete(self, name)


def test_reexport():
    assert MemoryDedupe().begin("a") is True


def test_sync_new_and_duplicate():
    d = RedisDedupe(FakeRedis())
    assert d.begin("a") is True
    assert d.begin("a") is False
    assert d.begin("b") is True


def test_sync_discard():
    d = RedisDedupe(FakeRedis())
    d.begin("a")
    d.discard("a")
    assert d.begin("a") is True


def test_sync_prefix_and_ttl():
    r = FakeRedis()
    RedisDedupe(r, prefix="p:", ttl=55).begin("k")
    assert r.calls == [("p:k", "1", True, 55)]


def test_sync_defaults():
    r = FakeRedis()
    RedisDedupe(r).begin("k")
    assert r.calls[0] == ("whatsapp:dedupe:k", "1", True, 86400)


def test_sync_fail_open(caplog):
    d = RedisDedupe(FakeRedis(fail=True))
    with caplog.at_level(logging.WARNING, logger="whatsapp"):
        assert d.begin("secret-id") is True
        d.discard("secret-id")
    assert "secret-id" not in caplog.text
    assert "unavailable" in caplog.text


def test_async_new_dup_discard():
    async def run():
        d = AsyncRedisDedupe(FakeAsyncRedis())
        assert await d.begin("a") is True
        assert await d.begin("a") is False
        await d.discard("a")
        assert await d.begin("a") is True

    asyncio.run(run())


def test_async_prefix_ttl():
    async def run():
        r = FakeAsyncRedis()
        await AsyncRedisDedupe(r, prefix="x:", ttl=7).begin("k")
        assert r.calls == [("x:k", "1", True, 7)]

    asyncio.run(run())


def test_async_fail_open():
    async def run():
        d = AsyncRedisDedupe(FakeAsyncRedis(fail=True))
        assert await d.begin("a") is True
        await d.discard("a")

    asyncio.run(run())


@pytest.mark.parametrize("store_cls", [
    lambda: RedisDedupe(FakeRedis()),
    lambda: AsyncRedisDedupe(FakeAsyncRedis()),
])
def test_e2e_duplicate_handled_once(store_cls):
    got = []
    wa = make(dedupe_store=store_cls())
    wa.on_message(lambda m: got.append(m.id))
    c = TestClient(wa.app)
    assert post(c, msg_payload("m1")).status_code == 200
    assert post(c, msg_payload("m1")).status_code == 200
    assert got == ["m1"]


@pytest.mark.parametrize("store_cls", [
    lambda: RedisDedupe(FakeRedis()),
    lambda: AsyncRedisDedupe(FakeAsyncRedis()),
])
def test_e2e_failed_handler_discards(store_cls):
    got = []
    state = {"n": 0}

    def handler(m):
        state["n"] += 1
        if state["n"] == 1:
            raise RuntimeError("boom")
        got.append(m.id)

    wa = make(dedupe_store=store_cls())
    wa.on_message(handler)
    c = TestClient(wa.app)
    assert post(c, msg_payload("m1")).status_code == 500
    assert post(c, msg_payload("m1")).status_code == 200
    assert got == ["m1"]
