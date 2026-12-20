"""Small typed views over webhook payloads."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

__all__ = [
    "StatusUpdate", "Contact", "TextContent", "MediaContent", "LocationContent",
    "ReactionContent", "InteractiveReply", "InboundMessage", "SendResult",
    "Template", "BusinessProfile", "parse_templates", "parse_business_profile",
]


@dataclass(frozen=True)
class StatusUpdate:
    """A delivery/read/failed status for a message you sent."""

    id: str
    status: str
    recipient_id: str | None = None
    timestamp: str | None = None
    conversation: dict[str, Any] | None = None
    pricing: dict[str, Any] | None = None
    errors: list[dict[str, Any]] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, status: dict[str, Any]) -> StatusUpdate:
        return cls(
            id=str(status.get("id", "")),
            status=str(status.get("status", "")),
            recipient_id=status.get("recipient_id"),
            timestamp=status.get("timestamp"),
            conversation=status.get("conversation"),
            pricing=status.get("pricing"),
            errors=list(status.get("errors") or []),
            raw=status,
        )

    @property
    def failed(self) -> bool:
        return self.status == "failed"


def _d(x: Any) -> dict[str, Any]:
    return x if isinstance(x, dict) else {}


@dataclass(frozen=True)
class Contact:
    wa_id: str | None = None
    name: str | None = None

    @classmethod
    def from_dict(cls, data: Any) -> Contact:
        data = _d(data)
        return cls(wa_id=data.get("wa_id"), name=_d(data.get("profile")).get("name"))


@dataclass(frozen=True)
class TextContent:
    body: str = ""

    @classmethod
    def from_dict(cls, data: Any) -> TextContent:
        return cls(body=str(_d(data).get("body", "")))


@dataclass(frozen=True)
class MediaContent:
    id: str | None = None
    mime_type: str | None = None
    sha256: str | None = None
    caption: str | None = None
    filename: str | None = None
    voice: bool = False

    @classmethod
    def from_dict(cls, data: Any) -> MediaContent:
        data = _d(data)
        return cls(
            id=data.get("id"),
            mime_type=data.get("mime_type"),
            sha256=data.get("sha256"),
            caption=data.get("caption"),
            filename=data.get("filename"),
            voice=bool(data.get("voice", False)),
        )


@dataclass(frozen=True)
class LocationContent:
    latitude: float | None = None
    longitude: float | None = None
    name: str | None = None
    address: str | None = None

    @classmethod
    def from_dict(cls, data: Any) -> LocationContent:
        data = _d(data)
        return cls(
            latitude=data.get("latitude"),
            longitude=data.get("longitude"),
            name=data.get("name"),
            address=data.get("address"),
        )


@dataclass(frozen=True)
class ReactionContent:
    message_id: str | None = None
    emoji: str | None = None

    @classmethod
    def from_dict(cls, data: Any) -> ReactionContent:
        data = _d(data)
        return cls(message_id=data.get("message_id"), emoji=data.get("emoji"))


@dataclass(frozen=True)
class InteractiveReply:
    kind: str = ""
    id: str | None = None
    title: str | None = None
    description: str | None = None
    payload_json: str | None = None

    @classmethod
    def from_dict(cls, data: Any) -> InteractiveReply:
        data = _d(data)
        kind = str(data.get("type", ""))
        inner = _d(data.get(kind))
        return cls(
            kind=kind,
            id=inner.get("id"),
            title=inner.get("title"),
            description=inner.get("description"),
            payload_json=inner.get("response_json"),
        )


_MEDIA = ("image", "video", "audio", "document", "sticker")


@dataclass(frozen=True)
class InboundMessage:
    id: str = ""
    from_: str | None = None
    timestamp: str | None = None
    type: str = ""
    contact: Contact | None = None
    text: TextContent | None = None
    image: MediaContent | None = None
    video: MediaContent | None = None
    audio: MediaContent | None = None
    document: MediaContent | None = None
    sticker: MediaContent | None = None
    location: LocationContent | None = None
    reaction: ReactionContent | None = None
    interactive: InteractiveReply | None = None
    context_message_id: str | None = None
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_message(
        cls, message: Any, contacts: list[dict[str, Any]] | None = None
    ) -> InboundMessage:
        m = _d(message)
        sender = m.get("from")
        contact = None
        for c in contacts or []:
            if isinstance(c, dict) and (sender is None or c.get("wa_id") == sender):
                contact = Contact.from_dict(c)
                break
        mtype = str(m.get("type", ""))
        kw: dict[str, Any] = {}
        if mtype == "text":
            kw["text"] = TextContent.from_dict(m.get("text"))
        elif mtype in _MEDIA:
            kw[mtype] = MediaContent.from_dict(m.get(mtype))
        elif mtype == "location":
            kw["location"] = LocationContent.from_dict(m.get("location"))
        elif mtype == "reaction":
            kw["reaction"] = ReactionContent.from_dict(m.get("reaction"))
        elif mtype == "interactive":
            kw["interactive"] = InteractiveReply.from_dict(m.get("interactive"))
        return cls(
            id=str(m.get("id", "")),
            from_=sender,
            timestamp=m.get("timestamp"),
            type=mtype,
            contact=contact,
            context_message_id=_d(m.get("context")).get("id"),
            raw=m,
            **kw,
        )

    @classmethod
    def from_payload(cls, data: Any) -> InboundMessage | None:
        try:
            value = data["entry"][0]["changes"][0]["value"]
            msg = value["messages"][0]
        except (KeyError, IndexError, TypeError):
            return None
        if not isinstance(msg, dict):
            return None
        return cls.from_message(msg, value.get("contacts"))


@dataclass(frozen=True)
class SendResult:
    message_ids: list[str] = field(default_factory=list)
    contacts: list[dict[str, Any]] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, data: Any) -> SendResult:
        data = _d(data)
        return cls(
            message_ids=[
                str(m["id"]) for m in data.get("messages") or []
                if isinstance(m, dict) and "id" in m
            ],
            contacts=list(data.get("contacts") or []),
            raw=data,
        )


@dataclass(frozen=True)
class Template:
    id: str | None = None
    name: str | None = None
    status: str | None = None
    category: str | None = None
    language: str | None = None
    components: list[dict[str, Any]] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, data: Any) -> Template:
        data = _d(data)
        return cls(
            id=data.get("id"),
            name=data.get("name"),
            status=data.get("status"),
            category=data.get("category"),
            language=data.get("language"),
            components=list(data.get("components") or []),
            raw=data,
        )


@dataclass(frozen=True)
class BusinessProfile:
    about: str | None = None
    address: str | None = None
    description: str | None = None
    email: str | None = None
    websites: list[str] = field(default_factory=list)
    vertical: str | None = None
    profile_picture_url: str | None = None
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, data: Any) -> BusinessProfile:
        data = _d(data)
        return cls(
            about=data.get("about"),
            address=data.get("address"),
            description=data.get("description"),
            email=data.get("email"),
            websites=list(data.get("websites") or []),
            vertical=data.get("vertical"),
            profile_picture_url=data.get("profile_picture_url"),
            raw=data,
        )


def parse_templates(response: Any) -> list[Template]:
    items = _d(response).get("data") or []
    return [Template.from_dict(t) for t in items if isinstance(t, dict)]


def parse_business_profile(response: Any) -> BusinessProfile:
    items = _d(response).get("data") or []
    first = items[0] if items and isinstance(items, list) else {}
    return BusinessProfile.from_dict(first)
