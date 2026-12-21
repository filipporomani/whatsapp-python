import asyncio
import threading
import time
from types import SimpleNamespace as NS

import pytest

from whatsapp import filters as f
from whatsapp.listeners import ListenerCancelled, ListenerRegistry, ListenerTimeout


def M(sender="111", text="hi", pid="P1", user_id=None):
    return NS(sender=sender, user_id=user_id, phone_number_id=pid, type="text", content=text)


def test_fifo_and_consume():
    r = ListenerRegistry()
    a = r.register("111")
    b = r.register("111")
    m1, m2 = M(text="1"), M(text="2")
    assert r.dispatch(m1) and r.dispatch(m2)
    assert a.future.result(0) is m1 and b.future.result(0) is m2
    assert not r.dispatch(M()) and len(r) == 0


def test_user_and_number_match():
    r = ListenerRegistry()
    a = r.register("111", phone_number_id="P1")
    assert not r.dispatch(M(sender="222"))
    assert not r.dispatch(M(pid="P2"))
    assert r.dispatch(M(pid="P1"))
    assert a.future.done()
    c = r.register("US.x")
    assert r.dispatch(M(sender=None, user_id="US.x")) and c.future.done()


def test_filter_match_skips():
    r = ListenerRegistry()
    a = r.register("111", filters=f.contains("yes"))
    assert not r.dispatch(M(text="no"))
    assert r.dispatch(M(text="YES"))
    assert a.future.done()
    # a broken filter just doesn't match
    r.register("111", filters=lambda m: 1 / 0)
    assert not r.dispatch(M())


def test_timeout_cleanup_and_late_result():
    r = ListenerRegistry()
    lst = r.register("111")
    with pytest.raises(ListenerTimeout):
        r.wait(lst, 0.05)
    assert len(r) == 0
    assert issubclass(ListenerTimeout, TimeoutError)
    assert not r.dispatch(M())  # late message is not swallowed


def test_dispatch_skips_cancelled_future():
    r = ListenerRegistry()
    dead = r.register("111")
    live = r.register("111")
    dead.future.cancel()
    m = M()
    assert r.dispatch(m)
    assert live.future.result(0) is m


def test_cancel():
    r = ListenerRegistry()
    a, b = r.register("111"), r.register("222")
    assert r.cancel("111") == 1
    with pytest.raises(ListenerCancelled):
        r.wait(a, 1)
    assert len(r) == 1
    assert r.cancel() == 1 and len(r) == 0
    with pytest.raises(ListenerCancelled):
        r.wait(b, 1)


def test_threads():
    r = ListenerRegistry()
    n = 20
    results = {}

    def waiter(i):
        lst = r.register(f"u{i}")
        results[i] = r.wait(lst, 5).content

    ts = [threading.Thread(target=waiter, args=(i,)) for i in range(n)]
    for t in ts:
        t.start()
    deadline = time.time() + 5
    while len(r) < n and time.time() < deadline:
        time.sleep(0.01)
    senders = [threading.Thread(target=r.dispatch, args=(M(sender=f"u{i}", text=str(i)),)) for i in range(n)]
    for t in senders:
        t.start()
    for t in ts + senders:
        t.join(5)
    assert results == {i: str(i) for i in range(n)}
    assert len(r) == 0


def test_async_wait_timeout_cancel_result():
    async def main():
        r = ListenerRegistry()
        lst = r.register("111")
        with pytest.raises(ListenerTimeout):
            await r.await_(lst, 0.05)
        assert len(r) == 0
        lst = r.register("111")
        asyncio.get_running_loop().call_later(0.05, r.dispatch, M(text="ok"))
        assert (await r.await_(lst, 2)).content == "ok"
        lst = r.register("111")
        asyncio.get_running_loop().call_later(0.05, r.cancel, "111")
        with pytest.raises(ListenerCancelled):
            await r.await_(lst, 2)
        # task cancellation leaves no listener behind
        lst = r.register("111")
        t = asyncio.ensure_future(r.await_(lst, 5))
        await asyncio.sleep(0.02)
        t.cancel()
        with pytest.raises(asyncio.CancelledError):
            await t
        assert len(r) == 0 and not r.dispatch(M())

    asyncio.run(main())
