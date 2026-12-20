"""Pure webhook helpers: signature check, payload splitting, de-duplication."""

from __future__ import annotations

import hashlib
import hmac
import threading
from collections import OrderedDict
from collections.abc import Iterator
from typing import Any

SIGNATURE_HEADER = "x-hub-signature-256"


def compute_signature(app_secret: str, body: bytes) -> str:
    digest = hmac.new(app_secret.encode(), body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def verify_signature(app_secret: str, body: bytes, header: str | None) -> bool:
    """Constant-time check of Meta's ``X-Hub-Signature-256`` header."""
    if not app_secret or not header:
        return False
    return hmac.compare_digest(compute_signature(app_secret, body), header.strip())


def tokens_match(expected: str, received: str | None) -> bool:
    """Constant-time verify-token comparison; an empty token never matches."""
    if not expected or received is None:
        return False
    return hmac.compare_digest(expected.encode(), received.encode())


def _match_contacts(message: Any, contacts: list[Any]) -> list[Any]:
    """Contacts of ``message``: by phone (wa_id == from), else by BSUID."""
    if not isinstance(message, dict):
        return []
    sender = message.get("from")
    bsuid = message.get("from_user_id")
    found: list[Any] = []
    if sender:
        found = [c for c in contacts if isinstance(c, dict) and c.get("wa_id") == sender]
    if not found and bsuid:
        found = [c for c in contacts if isinstance(c, dict) and c.get("user_id") == bsuid]
    return found if len(found) == 1 else []


def split_events(data: dict[str, Any]) -> Iterator[tuple[str, dict[str, Any]]]:
    """Explode a webhook delivery into one normalised payload per event.

    Meta batches several messages/statuses/changes in one request. Each yielded
    payload keeps the usual ``entry[0].changes[0].value`` shape with exactly one
    message (or status), so all the ``get_*`` parsers work unchanged.

    Yields ``(kind, payload)`` where kind is ``"message"``, ``"status"`` or
    ``"other"``.
    """
    entries = data.get("entry") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        return
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        entry_base = {k: v for k, v in entry.items() if k != "changes"}
        for change in entry.get("changes") or []:
            if not isinstance(change, dict):
                continue
            value = change.get("value") or {}
            field_name = change.get("field")

            def wrap(new_value: dict[str, Any]) -> dict[str, Any]:
                return {
                    **{k: v for k, v in data.items() if k != "entry"},
                    "entry": [
                        {
                            **entry_base,  # noqa: B023 - wrap() is called within the same iteration
                            "changes": [{"field": field_name, "value": new_value}],  # noqa: B023,
                        }
                    ],
                }

            messages: list[dict[str, Any]] = (
                value.get("messages") if isinstance(value, dict) else None
            ) or []
            statuses: list[dict[str, Any]] = (
                value.get("statuses") if isinstance(value, dict) else None
            ) or []
            if not messages and not statuses:
                yield "other", wrap(value)
                continue
            base = {k: v for k, v in value.items() if k not in ("messages", "statuses")}
            contacts = value.get("contacts") or []
            for message in messages:
                if not isinstance(message, dict):
                    continue
                matching = _match_contacts(message, contacts)
                yield "message", wrap(
                    {**base, "contacts": matching or contacts, "messages": [message]}
                )
            for status in statuses:
                if not isinstance(status, dict):
                    continue
                yield "status", wrap({**base, "statuses": [status]})


class MemoryDedupe:
    """Bounded in-memory set of recently handled message ids.

    Meta retries a webhook delivery when it does not get a 2xx quickly, so the
    same message can arrive more than once. Implement ``begin``/``discard`` on
    your own class (e.g. backed by Redis) and pass it as ``dedupe_store``.
    """

    def __init__(self, size: int = 2048):
        self._size = max(1, size)
        self._seen: OrderedDict[str, None] = OrderedDict()
        self._lock = threading.Lock()

    def begin(self, key: str) -> bool:
        """Mark ``key`` as handled. Returns False when it was already seen."""
        with self._lock:
            if key in self._seen:
                self._seen.move_to_end(key)
                return False
            self._seen[key] = None
            while len(self._seen) > self._size:
                self._seen.popitem(last=False)
            return True

    def discard(self, key: str) -> None:
        """Forget ``key`` (called when handling failed so a retry can run)."""
        with self._lock:
            self._seen.pop(key, None)
