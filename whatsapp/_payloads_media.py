"""Pure payload builders for media/location/contacts/template/custom messages.

Shared by the sync and async clients; no I/O happens here.
"""

from __future__ import annotations

import logging
from typing import Any

from ._payloads_common import addressing

_log = logging.getLogger("whatsapp")

MAX_CAPTION = 1024


def build_media(
    kind: str,
    media_id_or_link: str,
    link: bool,
    caption: str | None = None,
    filename: str | None = None,
    voice: bool = False,
    recipient_id: str = "",
    recipient_type: str | None = "individual",
    recipient: str | None = None,
) -> dict[str, Any]:
    """Build an image/video/audio/sticker/document message payload.

    A ``None`` or empty caption is omitted; a caption over 1024 characters
    (Meta's documented maximum) raises ``ValueError``.
    """
    if caption and len(caption) > MAX_CAPTION:
        raise ValueError(f"caption exceeds {MAX_CAPTION} characters")
    media: dict[str, Any] = {"link": media_id_or_link} if link else {"id": media_id_or_link}
    if caption:
        media["caption"] = caption
    if filename:
        media["filename"] = filename
    if voice:
        media["voice"] = True
    data: dict[str, Any] = {"messaging_product": "whatsapp"}
    data.update(addressing(recipient_id, recipient, recipient_type=recipient_type or "individual"))
    data["type"] = kind
    data[kind] = media
    return data


def build_location(
    lat: str,
    long: str,
    name: str | None = None,
    address: str | None = None,
    recipient_id: str = "",
    recipient: str | None = None,
    recipient_type: str = "individual",
) -> dict[str, Any]:
    location: dict[str, Any] = {"latitude": lat, "longitude": long}
    if name is not None:
        location["name"] = name
    if address is not None:
        location["address"] = address
    data: dict[str, Any] = {"messaging_product": "whatsapp"}
    data.update(addressing(recipient_id, recipient, recipient_type=recipient_type))
    data["type"] = "location"
    data["location"] = location
    return data


def build_contacts(
    contacts: list[dict[Any, Any]],
    recipient_id: str = "",
    recipient: str | None = None,
    recipient_type: str = "individual",
) -> dict[str, Any]:
    data: dict[str, Any] = {"messaging_product": "whatsapp"}
    data.update(addressing(recipient_id, recipient, recipient_type=recipient_type))
    data["type"] = "contacts"
    data["contacts"] = contacts
    return data


def build_custom_json(data: dict, recipient_id: str = "", recipient: str | None = None) -> dict:
    """Return a copy of ``data`` with ``messaging_product`` defaulted and the recipient set.

    ``to`` is set from ``recipient_id`` unless data already has one (data wins);
    ``recipient`` (BSUID) is set only when data has neither ``to`` nor ``recipient``.
    The caller's dict is never mutated.
    """
    data = dict(data)
    data.setdefault("messaging_product", "whatsapp")
    if recipient_id:
        if "to" in data:
            _log.info("recipient_id is defined both in data and as a parameter; data wins")
        else:
            data["to"] = recipient_id
    elif recipient and "to" not in data and "recipient" not in data:
        data["recipient"] = recipient
    return data


def build_template(
    template: str,
    recipient_id: str = "",
    components: list | None = None,
    lang: str = "en_US",
    recipient: str | None = None,
    policy: str | None = None,
    recipient_type: str = "individual",
) -> dict[str, Any]:
    language: dict[str, Any] = {"code": lang}
    if policy is not None:
        language["policy"] = policy
    template_payload: dict[str, Any] = {"name": template, "language": language}
    if components is not None:
        template_payload["components"] = components
    data: dict[str, Any] = {"messaging_product": "whatsapp"}
    data.update(addressing(recipient_id, recipient, recipient_type=recipient_type))
    data["type"] = "template"
    data["template"] = template_payload
    return data
