"""Small typed views over webhook payloads."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

__all__ = [
    "StatusUpdate", "Contact", "TextContent", "MediaContent", "LocationContent",
    "ReactionContent", "InteractiveReply", "ButtonContent", "OrderContent",
    "SystemContent", "ReferralContent", "InboundMessage", "SendResult",
    "Template", "BusinessProfile", "parse_templates", "parse_business_profile",
    "FlowValidationIssue", "Flow", "parse_flows",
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
    recipient_user_id: str | None = None
    recipient_parent_user_id: str | None = None
    recipient_type: str | None = None
    recipient_participant_id: str | None = None
    recipient_participant_user_id: str | None = None
    group_id: str | None = None
    biz_opaque_callback_data: str | None = None
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, status: dict[str, Any]) -> StatusUpdate:
        status = _d(status)
        return cls(
            id=str(status.get("id", "")),
            status=str(status.get("status", "")),
            recipient_id=status.get("recipient_id"),
            timestamp=status.get("timestamp"),
            conversation=status.get("conversation"),
            pricing=status.get("pricing"),
            errors=list(status.get("errors") or []),
            recipient_user_id=status.get("recipient_user_id"),
            recipient_parent_user_id=status.get("recipient_parent_user_id"),
            recipient_type=status.get("recipient_type"),
            recipient_participant_id=status.get("recipient_participant_id"),
            recipient_participant_user_id=status.get("recipient_participant_user_id"),
            group_id=status.get("group_id"),
            biz_opaque_callback_data=status.get("biz_opaque_callback_data"),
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
    user_id: str | None = None
    username: str | None = None
    parent_user_id: str | None = None

    @classmethod
    def from_dict(cls, data: Any) -> Contact:
        data = _d(data)
        profile = _d(data.get("profile"))
        return cls(
            wa_id=data.get("wa_id"),
            name=profile.get("name"),
            user_id=data.get("user_id"),
            username=profile.get("username"),
            parent_user_id=data.get("parent_user_id"),
        )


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
    url: str | None = None
    animated: bool | None = None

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
            url=data.get("url"),
            animated=data.get("animated"),
        )


@dataclass(frozen=True)
class LocationContent:
    latitude: float | None = None
    longitude: float | None = None
    name: str | None = None
    address: str | None = None
    url: str | None = None

    @classmethod
    def from_dict(cls, data: Any) -> LocationContent:
        data = _d(data)
        return cls(
            latitude=data.get("latitude"),
            longitude=data.get("longitude"),
            name=data.get("name"),
            address=data.get("address"),
            url=data.get("url"),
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
    retailer_id: str | None = None

    @classmethod
    def from_dict(cls, data: Any) -> InteractiveReply:
        data = _d(data)
        kind = str(data.get("type", ""))
        inner = _d(data.get(kind))
        retailer = inner.get("product_retailer_id") or inner.get("retailer_id")
        return cls(
            kind=kind,
            retailer_id=retailer,
            id=inner.get("id") if kind != "product" else retailer,
            title=inner.get("title"),
            description=inner.get("description"),
            payload_json=inner.get("response_json"),
        )


@dataclass(frozen=True)
class ButtonContent:
    """Quick-reply button tap (``type: "button"``)."""

    payload: str | None = None
    text: str | None = None

    @classmethod
    def from_dict(cls, data: Any) -> ButtonContent:
        data = _d(data)
        return cls(payload=data.get("payload"), text=data.get("text"))


@dataclass(frozen=True)
class OrderContent:
    catalog_id: str | None = None
    text: str | None = None
    product_items: list[dict[str, Any]] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Any) -> OrderContent:
        data = _d(data)
        items = data.get("product_items")
        return cls(
            catalog_id=data.get("catalog_id"),
            text=data.get("text"),
            product_items=[i for i in items if isinstance(i, dict)]
            if isinstance(items, list)
            else [],
        )


@dataclass(frozen=True)
class SystemContent:
    body: str | None = None
    type: str | None = None
    new_wa_id: str | None = None
    user_id: str | None = None
    previous_user_id: str | None = None

    @classmethod
    def from_dict(cls, data: Any) -> SystemContent:
        data = _d(data)
        return cls(
            body=data.get("body"),
            type=data.get("type"),
            new_wa_id=data.get("new_wa_id") or data.get("wa_id"),
            user_id=data.get("user_id"),
            previous_user_id=data.get("previous_user_id"),
        )


@dataclass(frozen=True)
class ReferralContent:
    source_url: str | None = None
    source_id: str | None = None
    source_type: str | None = None
    body: str | None = None
    headline: str | None = None
    media_type: str | None = None
    image_url: str | None = None
    video_url: str | None = None
    thumbnail_url: str | None = None
    ctwa_clid: str | None = None
    welcome_message: str | None = None

    @classmethod
    def from_dict(cls, data: Any) -> ReferralContent:
        data = _d(data)
        wm = data.get("welcome_message")
        return cls(
            source_url=data.get("source_url"),
            source_id=data.get("source_id"),
            source_type=data.get("source_type"),
            body=data.get("body"),
            headline=data.get("headline"),
            media_type=data.get("media_type"),
            image_url=data.get("image_url"),
            video_url=data.get("video_url"),
            thumbnail_url=data.get("thumbnail_url"),
            ctwa_clid=data.get("ctwa_clid"),
            welcome_message=_d(wm).get("text") if isinstance(wm, dict) else wm,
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
    from_user_id: str | None = None
    group_id: str | None = None
    parent_user_id: str | None = None
    button: ButtonContent | None = None
    order: OrderContent | None = None
    contacts: list[dict[str, Any]] | None = None
    system: SystemContent | None = None
    unsupported: dict[str, Any] | None = None
    errors: list[dict[str, Any]] = field(default_factory=list)
    referral: ReferralContent | None = None
    forwarded: bool = False
    frequently_forwarded: bool = False
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_message(
        cls, message: Any, contacts: list[dict[str, Any]] | None = None
    ) -> InboundMessage:
        m = _d(message)
        sender = m.get("from")
        bsuid = m.get("from_user_id")
        cl = [c for c in contacts or [] if isinstance(c, dict)] if isinstance(
            contacts, list
        ) else []
        found = [c for c in cl if sender and c.get("wa_id") == sender]
        if not found and bsuid:
            found = [c for c in cl if c.get("user_id") == bsuid]
        if not found and len(cl) == 1:
            found = cl
        if not found and sender is None and bsuid is None and cl:
            found = cl[:1]
        contact = Contact.from_dict(found[0]) if found else None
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
        elif mtype == "button":
            kw["button"] = ButtonContent.from_dict(m.get("button"))
        elif mtype == "order":
            kw["order"] = OrderContent.from_dict(m.get("order"))
        elif mtype == "contacts":
            cs = m.get("contacts")
            kw["contacts"] = [c for c in cs if isinstance(c, dict)] if isinstance(cs, list) else []
        elif mtype == "system":
            kw["system"] = SystemContent.from_dict(m.get("system"))
        elif mtype == "unsupported":
            kw["unsupported"] = _d(m.get("unsupported"))
        errs = m.get("errors")
        if isinstance(errs, list):
            kw["errors"] = [e for e in errs if isinstance(e, dict)]
        if isinstance(m.get("referral"), dict):
            kw["referral"] = ReferralContent.from_dict(m["referral"])
        ctx = _d(m.get("context"))
        return cls(
            id=str(m.get("id", "")),
            from_=sender,
            timestamp=m.get("timestamp"),
            type=mtype,
            contact=contact,
            context_message_id=ctx.get("id"),
            from_user_id=bsuid,
            group_id=m.get("group_id"),
            parent_user_id=m.get("from_parent_user_id"),
            forwarded=bool(ctx.get("forwarded", False)),
            frequently_forwarded=bool(ctx.get("frequently_forwarded", False)),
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


def _opt_int(x: Any) -> int | None:
    return x if isinstance(x, int) and not isinstance(x, bool) else None


@dataclass(frozen=True)
class FlowValidationIssue:
    error: str | None = None
    error_type: str | None = None
    message: str | None = None
    line_start: int | None = None
    line_end: int | None = None
    column_start: int | None = None
    column_end: int | None = None
    path: str | None = None

    @classmethod
    def from_dict(cls, data: Any) -> FlowValidationIssue:
        data = _d(data)
        return cls(
            error=data.get("error"),
            error_type=data.get("error_type"),
            message=data.get("message"),
            line_start=_opt_int(data.get("line_start")),
            line_end=_opt_int(data.get("line_end")),
            column_start=_opt_int(data.get("column_start")),
            column_end=_opt_int(data.get("column_end")),
            path=data.get("path"),
        )


@dataclass(frozen=True)
class Flow:
    id: str | None = None
    name: str | None = None
    status: str | None = None
    categories: list[str] = field(default_factory=list)
    validation_errors: list[FlowValidationIssue] = field(default_factory=list)
    json_version: str | None = None
    data_api_version: str | None = None
    endpoint_uri: str | None = None
    preview_url: str | None = None
    preview_expires_at: str | None = None
    can_send_message: str | None = None
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, data: Any) -> Flow:
        data = _d(data)
        preview = _d(data.get("preview"))
        cats = data.get("categories")
        errs = data.get("validation_errors")
        can_send = data.get("can_send_message")
        if can_send is None:
            health = _d(data.get("health_status"))
            can_send = health.get("can_send_message")
        return cls(
            id=data.get("id"),
            name=data.get("name"),
            status=data.get("status"),
            categories=[str(c) for c in cats] if isinstance(cats, list) else [],
            validation_errors=[
                FlowValidationIssue.from_dict(e) for e in errs if isinstance(e, dict)
            ] if isinstance(errs, list) else [],
            json_version=data.get("json_version"),
            data_api_version=data.get("data_api_version"),
            endpoint_uri=data.get("endpoint_uri"),
            preview_url=preview.get("preview_url"),
            preview_expires_at=preview.get("expires_at"),
            can_send_message=can_send if isinstance(can_send, str) else None,
            raw=data,
        )


def parse_flows(response: Any) -> list[Flow]:
    items = _d(response).get("data") or []
    if not isinstance(items, list):
        return []
    return [Flow.from_dict(f) for f in items if isinstance(f, dict)]
