"""Inbound/outbound ``Message`` objects (sync and async flavours)."""

from __future__ import annotations

import logging
from functools import cached_property
from typing import Any

from ._http import async_session, sync_post
from ._payloads_common import addressing
from .errors import Handle

_log = logging.getLogger("whatsapp")

_MEDIA_TYPES = {
    "image": "get_image",
    "sticker": "get_sticker",
    "video": "get_video",
    "audio": "get_audio",
    "document": "get_document",
    "location": "get_location",
    "interactive": "get_interactive_response",
    "reaction": "get_reaction",
}


class _MessageBase:
    def __init__(
        self,
        id: str | None = None,
        data: dict | None = None,
        instance: Any = None,
        content: str = "",
        to: str = "",
        rec_type: str = "individual",
        recipient: str | None = None,
    ):
        data = data or {}
        self.instance = instance
        self.url = instance.url
        self.headers = instance.headers
        self.data = data
        self.rec = rec_type

        try:
            self.id = instance.get_message_id(data)
        except Exception:
            self.id = id
        try:
            self.type = instance.get_message_type(data)
        except Exception:
            self.type = "text"
        try:
            self.to = (to if to != "" else instance.get_mobile(data)) or ""
        except Exception:
            self.to = to
        try:
            self.sender = instance.get_author(data) or self.to
        except Exception:
            self.sender = self.to
        try:
            self.content = (content if content != "" else instance.get_message(data)) or ""
        except Exception:
            self.content = content
        try:
            self.name = instance.get_name(data)
        except Exception:
            self.name = None

        self.user_id = self._safe("get_user_id")
        self.username = self._safe("get_username")
        self.group_id = self._safe("get_group_id")
        self.phone_number_id = self._safe("get_phone_number_id")
        self.recipient = recipient or None

        getter = _MEDIA_TYPES.get(self.type)
        if getter:
            try:
                setattr(self, self.type, getattr(instance, getter)(data))
            except Exception:
                setattr(self, self.type, None)

    def _safe(self, name: str):
        try:
            return getattr(self.instance, name)(self.data)
        except Exception:
            return None

    def _inbound_url(self) -> str:
        """Messages endpoint of the number that received this message."""
        if self.phone_number_id:
            return (
                f"https://graph.facebook.com/{self.instance.LATEST}"
                f"/{self.phone_number_id}/messages"
            )
        return self.url

    def _addr(self, phone: str | None) -> dict:
        """``to`` / ``recipient`` fields; group replies go to the group id."""
        if self.group_id:
            return addressing(self.group_id, recipient_type="group")
        return addressing(
            phone or None, self.recipient or self.user_id, recipient_type=self.rec
        )

    @cached_property
    def parsed(self):
        """Typed :class:`~whatsapp.models.InboundMessage` view, or ``None``."""
        from .models import InboundMessage

        if not self.data:
            return None
        try:
            return InboundMessage.from_payload(self.data)
        except Exception:
            return None

    def _reply_payload(self, reply_text: str, preview_url: bool) -> dict:
        return {
            "messaging_product": "whatsapp",
            **self._addr(self.instance.get_author(self.data) or self.to),
            "type": "text",
            "context": {"message_id": self.id},
            "text": {"preview_url": preview_url, "body": reply_text},
        }

    def _read_payload(self, typing: bool) -> dict:
        payload: dict[str, Any] = {
            "messaging_product": "whatsapp",
            "status": "read",
            "message_id": self.id,
        }
        if typing:
            payload["typing_indicator"] = {"type": "text"}
        return payload

    def _send_target(self, sender) -> tuple[str, dict]:
        try:
            phone_id = dict(self.instance.l)[sender]
        except Exception:
            phone_id = self.instance.phone_number_id
        if phone_id is None:
            phone_id = self.instance.phone_number_id
        url = f"https://graph.facebook.com/{self.instance.LATEST}/{phone_id}/messages"
        data = {
            "messaging_product": "whatsapp",
            **self._addr(self.to),
            "type": "text",
        }
        return url, data

    def _react_payload(self, emoji: str) -> dict:
        return {
            "messaging_product": "whatsapp",
            **self._addr(self.to or self.instance.get_author(self.data)),
            "type": "reaction",
            "reaction": {"message_id": self.id, "emoji": emoji},
        }


class Message(_MessageBase):
    def wait_for_reply(self, filters=None, timeout: float | None = 60.0) -> Message:
        """Block until this user sends another message (same receiving number)."""
        return self.instance.listen(self, filters=filters, timeout=timeout)

    def _post(self, url: str, payload: dict) -> dict:
        r = sync_post(self.instance, url, json=payload)
        if r.status_code == 200:
            return r.json()
        _log.error("Request failed (status=%s)", r.status_code)
        return Handle(r.json())

    def reply(self, reply_text: str = "", preview_url: bool = True) -> dict:
        if self.data == {}:
            return {"error": "No data provided"}
        _log.info(f"Replying to {self.id}")
        return self._post(self._inbound_url(), self._reply_payload(reply_text, preview_url))

    def mark_as_read(self, typing: bool = False) -> dict:
        """Mark this inbound message as read (optionally showing typing)."""
        return self._post(self._inbound_url(), self._read_payload(typing))

    def show_typing(self) -> dict:
        """Mark as read and show a typing indicator while preparing a reply."""
        return self.mark_as_read(typing=True)

    def send(self, sender=None, preview_url: bool = True) -> dict:
        url, data = self._send_target(sender)
        data["text"] = {"preview_url": preview_url, "body": self.content}
        _log.info("Sending message")
        return self._post(url, data)

    def react(self, emoji: str) -> dict:
        _log.info(f"Reacting to {self.id}")
        return self._post(self._inbound_url(), self._react_payload(emoji))


class AsyncMessage(_MessageBase):
    async def wait_for_reply(self, filters=None, timeout: float | None = 60.0) -> AsyncMessage:
        """Await this user's next message (same receiving number)."""
        return await self.instance.listen(self, filters=filters, timeout=timeout)

    async def _post(self, url: str, payload: dict) -> dict:
        async with async_session(self.instance) as session:
            async with session.post(
                url, headers=self.headers, json=payload
            ) as response:
                if response.status == 200:
                    return await response.json()
                _log.error("Request failed (status=%s)", response.status)
                return Handle(await response.json())

    async def reply(self, reply_text: str = "", preview_url: bool = True) -> dict:
        if self.data == {}:
            return {"error": "No data provided"}
        _log.info(f"Replying to {self.id}")
        return await self._post(self._inbound_url(), self._reply_payload(reply_text, preview_url))

    async def mark_as_read(self, typing: bool = False) -> dict:
        """Mark this inbound message as read (optionally showing typing)."""
        return await self._post(self._inbound_url(), self._read_payload(typing))

    async def show_typing(self) -> dict:
        """Mark as read and show a typing indicator while preparing a reply."""
        return await self.mark_as_read(typing=True)

    async def send(self, sender=None, preview_url: bool = True) -> dict:
        url, data = self._send_target(sender)
        data["text"] = {"preview_url": preview_url, "body": self.content}
        _log.info("Sending message")
        return await self._post(url, data)

    async def react(self, emoji: str) -> dict:
        _log.info(f"Reacting to {self.id}")
        return await self._post(self._inbound_url(), self._react_payload(emoji))
