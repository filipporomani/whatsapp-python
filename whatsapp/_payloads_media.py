"""Pure payload builders for media/location/contacts/template/custom messages.

Shared by the sync and async clients; no I/O happens here.
"""

from __future__ import annotations

import logging
from typing import Any

_log = logging.getLogger("whatsapp")


def build_media(
    kind: str,
    media_id_or_link: str,
    link: bool,
    caption: str | None = None,
    filename: str | None = None,
    voice: bool = False,
    recipient_id: str = "",
    recipient_type: str | None = None,
) -> dict[str, Any]:
    """Build an image/video/audio/sticker/document message payload.

    ``caption=None`` omits the caption key; an empty string is kept as-is.
    """
    media: dict[str, Any] = {"link": media_id_or_link} if link else {"id": media_id_or_link}
    if caption is not None:
        media["caption"] = caption
    if filename:
        media["filename"] = filename
    if voice:
        media["voice"] = True
    data: dict[str, Any] = {"messaging_product": "whatsapp"}
    if recipient_type is not None:
        data["recipient_type"] = recipient_type
    data["to"] = recipient_id
    data["type"] = kind
    data[kind] = media
    return data


def build_location(
    lat: str, long: str, name: str, address: str, recipient_id: str
) -> dict[str, Any]:
    return {
        "messaging_product": "whatsapp",
        "to": recipient_id,
        "type": "location",
        "location": {
            "latitude": lat,
            "longitude": long,
            "name": name,
            "address": address,
        },
    }


def build_contacts(contacts: list[dict[Any, Any]], recipient_id: str) -> dict[str, Any]:
    return {
        "messaging_product": "whatsapp",
        "to": recipient_id,
        "type": "contacts",
        "contacts": contacts,
    }


def build_custom_json(data: dict, recipient_id: str = "") -> dict:
    """Return a copy of ``data`` with ``to`` set unless it already has one (data wins).

    The caller's dict is never mutated.
    """
    data = dict(data)
    if recipient_id:
        if "to" in data:
            _log.info("recipient_id is defined both in data and as a parameter; data wins")
        else:
            data["to"] = recipient_id
    return data


def build_template(
    template: str, recipient_id: str, components: Any = None, lang: str = "en_US"
) -> dict[str, Any]:
    template_payload: dict[str, Any] = {"name": template, "language": {"code": lang}}
    if components is not None:
        template_payload["components"] = components
    return {
        "messaging_product": "whatsapp",
        "to": recipient_id,
        "type": "template",
        "template": template_payload,
    }
