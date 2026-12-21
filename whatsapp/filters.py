"""Composable message filters.

>>> from whatsapp import filters as f
>>> wa.on_message(handler, filters=f.text & f.startswith("/start"))

A :class:`Filter` wraps a predicate ``msg -> bool`` and supports ``&``, ``|``
and ``~``. Predicates never raise: any error counts as "no match".
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

__all__ = [
    "Filter",
    "text",
    "image",
    "video",
    "audio",
    "document",
    "sticker",
    "location",
    "reaction",
    "interactive",
    "button_reply",
    "group",
    "type_",
    "regex",
    "contains",
    "startswith",
    "equals",
    "sender",
    "callback_data",
]


class Filter:
    """A predicate over a message, combinable with ``&``, ``|`` and ``~``."""

    def __init__(self, predicate: Callable[[Any], bool], name: str | None = None):
        self._predicate = predicate
        self.name = name or getattr(predicate, "__name__", "filter")

    def __call__(self, msg: Any) -> bool:
        try:
            return bool(self._predicate(msg))
        except Exception:
            return False

    def __and__(self, other: Callable[[Any], bool]) -> Filter:
        other_f = _as_filter(other)
        return Filter(lambda m: self(m) and other_f(m), f"({self.name} & {other_f.name})")

    def __or__(self, other: Callable[[Any], bool]) -> Filter:
        other_f = _as_filter(other)
        return Filter(lambda m: self(m) or other_f(m), f"({self.name} | {other_f.name})")

    def __rand__(self, other: Callable[[Any], bool]) -> Filter:
        return _as_filter(other) & self

    def __ror__(self, other: Callable[[Any], bool]) -> Filter:
        return _as_filter(other) | self

    def __invert__(self) -> Filter:
        return Filter(lambda m: not self(m), f"~{self.name}")

    def __repr__(self) -> str:
        return f"<Filter {self.name}>"


def _as_filter(obj: Any) -> Filter:
    return obj if isinstance(obj, Filter) else Filter(obj)


def _get(msg: Any, name: str) -> Any:
    return getattr(msg, name, None)


def _text_body(msg: Any) -> str | None:
    if _get(msg, "type") != "text":
        return None
    c = _get(msg, "content")
    return c if isinstance(c, str) else None


def _reply(msg: Any) -> tuple[str | None, str | None]:
    """(id, title) of an interactive button/list reply, else (None, None)."""
    inter = _get(msg, "interactive")
    if not isinstance(inter, dict):
        return None, None
    inner = inter.get(inter.get("type"))
    if not isinstance(inner, dict):
        return None, None
    i, t = inner.get("id"), inner.get("title")
    return (str(i) if i is not None else None, str(t) if t is not None else None)


def type_(*types: str) -> Filter:
    """Match messages whose type is one of ``types``."""
    wanted = set(types)
    return Filter(lambda m: _get(m, "type") in wanted, f"type({', '.join(sorted(wanted))})")


text = Filter(lambda m: _get(m, "type") == "text", "text")
image = type_("image")
video = type_("video")
audio = type_("audio")
document = type_("document")
sticker = type_("sticker")
location = type_("location")
reaction = type_("reaction")
interactive = type_("interactive")
button_reply = Filter(
    lambda m: _get(m, "type") == "interactive"
    and isinstance(_get(m, "interactive"), dict)
    and m.interactive.get("type") in ("button_reply", "list_reply"),
    "button_reply",
)
group = Filter(lambda m: bool(_get(m, "group_id")), "group")


def _candidates(msg: Any) -> list[str]:
    body = _text_body(msg)
    if body is not None:
        return [body]
    i, t = _reply(msg)
    return [s for s in (t, i) if s is not None]


def regex(pattern: str | re.Pattern[str], flags: int = 0) -> Filter:
    """``re.search`` on the text body or interactive reply title/id."""
    rx = re.compile(pattern, flags) if isinstance(pattern, str) else pattern
    return Filter(lambda m: any(rx.search(s) for s in _candidates(m)), f"regex({rx.pattern!r})")


def _cmp(name: str, needle: str, ignore_case: bool, op: Callable[[str, str], bool]) -> Filter:
    n = needle.casefold() if ignore_case else needle

    def pred(m: Any) -> bool:
        return any(op(s.casefold() if ignore_case else s, n) for s in _candidates(m))

    return Filter(pred, f"{name}({needle!r})")


def contains(text: str, ignore_case: bool = True) -> Filter:
    return _cmp("contains", text, ignore_case, lambda s, n: n in s)


def startswith(text: str, ignore_case: bool = True) -> Filter:
    return _cmp("startswith", text, ignore_case, lambda s, n: s.startswith(n))


def equals(text: str, ignore_case: bool = True) -> Filter:
    return _cmp("equals", text, ignore_case, lambda s, n: s == n)


def sender(*ids: str) -> Filter:
    """Match the sender phone number or BSUID."""
    wanted = {str(i) for i in ids}

    def pred(m: Any) -> bool:
        return any(
            v is not None and str(v) in wanted
            for v in (_get(m, "sender"), _get(m, "user_id"), _get(m, "to"))
        )

    return Filter(pred, f"sender({', '.join(sorted(wanted))})")


def callback_data(*ids: str) -> Filter:
    """Match the id of an interactive button/list reply."""
    wanted = {str(i) for i in ids}
    return Filter(lambda m: _reply(m)[0] in wanted, f"callback_data({', '.join(sorted(wanted))})")
