"""Conversation listeners: wait for a user's next message inside a handler."""

from __future__ import annotations

import asyncio
import itertools
import threading
from concurrent.futures import CancelledError as _FutCancelled
from concurrent.futures import Future
from concurrent.futures import TimeoutError as _FutTimeout
from typing import Any

from .filters import Filter

__all__ = ["ListenerRegistry", "ListenerTimeout", "ListenerCancelled"]


class ListenerTimeout(TimeoutError):
    """No matching message arrived before the timeout."""


class ListenerCancelled(Exception):
    """The listener was cancelled."""


def _norm(value: Any) -> str | None:
    if value is None or value == "":
        return None
    return str(value)


def _digits(value: Any) -> str | None:
    s = _norm(value)
    if s is None:
        return None
    d = "".join(c for c in s if c.isdigit())
    return d if d and d == s.lstrip("+").replace(" ", "") else s


class _Listener:
    __slots__ = ("id", "user", "phone_number_id", "filter", "future")

    def __init__(self, id, user, phone_number_id, flt):
        self.id = id
        self.user = user
        self.phone_number_id = phone_number_id
        self.filter = flt
        self.future: Future = Future()

    def matches(self, msg: Any) -> bool:
        if self.user is not None:
            ids = {_digits(getattr(msg, "sender", None)), _digits(getattr(msg, "user_id", None))}
            if self.user not in ids:
                return False
        if self.phone_number_id is not None and _norm(getattr(msg, "phone_number_id", None)) not in (
            None,
            self.phone_number_id,
        ):
            return False
        if self.filter is not None:
            try:
                return bool(self.filter(msg))
            except Exception:
                return False
        return True


class ListenerRegistry:
    """Thread-safe registry of pending listeners (oldest match wins)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._items: list[_Listener] = []
        self._ids = itertools.count()

    def __len__(self) -> int:
        with self._lock:
            return len(self._items)

    def register(
        self,
        user: str | None = None,
        *,
        filters: Filter | None = None,
        phone_number_id: str | None = None,
    ) -> _Listener:
        lst = _Listener(next(self._ids), _digits(user), _norm(phone_number_id), filters)
        with self._lock:
            self._items.append(lst)
        return lst

    def _remove(self, lst: _Listener) -> None:
        with self._lock:
            try:
                self._items.remove(lst)
            except ValueError:
                pass

    def dispatch(self, msg: Any) -> bool:
        """Resolve the oldest matching listener; True if the message was consumed."""
        while True:
            with self._lock:
                found = next(
                    (
                        x
                        for x in self._items
                        if not x.future.done() and x.matches(msg)
                    ),
                    None,
                )
                if found is None:
                    # prune dead futures
                    self._items = [x for x in self._items if not x.future.done()]
                    return False
                self._items.remove(found)
            try:
                found.future.set_result(msg)
            except Exception:  # cancelled between check and set: try the next one
                continue
            return True

    def cancel(self, user: str | None = None) -> int:
        """Cancel listeners of ``user`` (all when None). Returns how many."""
        u = _digits(user)
        with self._lock:
            hit = [x for x in self._items if u is None or x.user == u]
            self._items = [x for x in self._items if x not in hit]
        n = 0
        for x in hit:
            if not x.future.done():
                x.future.set_exception(ListenerCancelled())
                n += 1
        return n

    # -- waiting ---------------------------------------------------------
    def wait(self, lst: _Listener, timeout: float | None):
        try:
            return lst.future.result(timeout)
        except _FutTimeout:
            return self._expire(lst)
        except _FutCancelled:
            raise ListenerCancelled() from None
        finally:
            self._remove(lst)

    def _expire(self, lst: _Listener):
        """Timeout: drop the listener; keep a result that raced in just now."""
        self._remove(lst)
        if lst.future.cancel():
            raise ListenerTimeout("no matching message received")
        return lst.future.result()

    async def await_(self, lst: _Listener, timeout: float | None):
        try:
            return await asyncio.wait_for(asyncio.wrap_future(lst.future), timeout)
        except asyncio.TimeoutError:
            return self._expire(lst)
        except asyncio.CancelledError:
            self._remove(lst)
            lst.future.cancel()
            raise
        finally:
            self._remove(lst)
