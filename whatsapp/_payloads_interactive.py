"""Pure payload builders for interactive messages (shared by sync and async)."""

from __future__ import annotations

import warnings
from collections.abc import Mapping
from typing import Any

from ._payloads_common import addressing
from .ext._helpers import optional_header_footer, text_object

HeaderFooter = str | Mapping[str, Any] | None


INTERACTIVE_TYPES = frozenset(
    {
        "list",
        "button",
        "cta_url",
        "location_request_message",
        "flow",
        "catalog_message",
        "product",
        "product_list",
        "address_message",
        "call_permission_request",
    }
)


def _envelope(
    to: str | None,
    interactive: dict[str, Any],
    recipient: str | None = None,
    recipient_type: str = "individual",
) -> dict[str, Any]:
    # ``to`` or ``recipient`` (BSUID); validated before any network call.
    fields = addressing(to, recipient, recipient_type=recipient_type)
    return {
        "messaging_product": "whatsapp",
        **fields,
        "type": "interactive",
        "interactive": interactive,
    }


def build_button_message(button: dict[Any, Any]) -> dict[Any, Any]:
    action = button.get("action")
    if not action:
        raise ValueError("button must include an 'action'")
    data: dict[Any, Any] = {"type": "list", "action": action}
    if button.get("header"):
        data["header"] = text_object(button["header"], field="header")
    if button.get("body"):
        data["body"] = text_object(button["body"], field="body")
    if button.get("footer"):
        data["footer"] = text_object(button["footer"], field="footer")
    if button.get("type"):
        if button["type"] not in INTERACTIVE_TYPES:
            raise ValueError(
                f"unknown interactive type {button['type']!r}; "
                f"expected one of {sorted(INTERACTIVE_TYPES)}"
            )
        data["type"] = button["type"]
    return data


def build_button(
    button: dict[Any, Any],
    recipient_id: str | None = "",
    *,
    recipient: str | None = None,
    recipient_type: str = "individual",
) -> dict[str, Any]:
    interactive = build_button_message(button)
    return _envelope(recipient_id, interactive, recipient, recipient_type)


def _validate_reply_buttons(button: Mapping[Any, Any]) -> None:
    action = button.get("action")
    buttons = action.get("buttons") if isinstance(action, Mapping) else None
    if not isinstance(buttons, (list, tuple)) or not buttons:
        raise ValueError("A reply button message needs 1 to 3 buttons in action.buttons.")
    if len(buttons) > 3:
        raise ValueError("The maximum number of buttons is 3.")
    ids: set[Any] = set()
    titles: set[Any] = set()
    for item in buttons:
        reply = item.get("reply") if isinstance(item, Mapping) else None
        if not isinstance(reply, Mapping) or not reply.get("id") or not reply.get("title"):
            raise ValueError("Each reply button needs reply.id and reply.title.")
        # Meta: button label max 20 chars and unique; id unique, max 256 chars.
        if len(reply["title"]) > 20:
            raise ValueError("Reply button title may not exceed 20 characters.")
        if len(str(reply["id"])) > 256:
            raise ValueError("Reply button id may not exceed 256 characters.")
        if reply["id"] in ids or reply["title"] in titles:
            raise ValueError("Reply button ids and titles must be unique.")
        ids.add(reply["id"])
        titles.add(reply["title"])


def build_reply_button(
    button: dict[Any, Any],
    recipient_id: str | None = "",
    *,
    recipient: str | None = None,
    recipient_type: str = "individual",
) -> dict[str, Any]:
    _validate_reply_buttons(button)
    return _envelope(recipient_id, button, recipient, recipient_type)


def build_cta_url(
    body: str,
    display_text: str,
    url: str,
    recipient_id: str,
    header: HeaderFooter = None,
    footer: HeaderFooter = None,
    *,
    recipient: str | None = None,
    recipient_type: str = "individual",
) -> dict[str, Any]:
    interactive: dict[Any, Any] = {
        "type": "cta_url",
        "body": {"text": body},
        "action": {
            "name": "cta_url",
            "parameters": {"display_text": display_text, "url": url},
        },
    }
    # Docs: header may be text, image, video or document ({"link": ...}).
    optional_header_footer(interactive, header=header, footer=footer)
    return _envelope(recipient_id, interactive, recipient, recipient_type)


def build_location_request(
    body: str,
    recipient_id: str | None = "",
    *,
    recipient: str | None = None,
    recipient_type: str = "individual",
) -> dict[str, Any]:
    return _envelope(
        recipient_id,
        {
            "type": "location_request_message",
            "body": {"text": body},
            "action": {"name": "send_location"},
        },
        recipient,
        recipient_type,
    )


def build_flow(
    body: str,
    recipient_id: str | None,
    flow_cta: str,
    *,
    flow_id: str | None = None,
    flow_name: str | None = None,
    flow_token: str | None = None,
    flow_action: str = "navigate",
    flow_action_payload: Mapping[str, Any] | None = None,
    header: HeaderFooter = None,
    footer: HeaderFooter = None,
    flow_message_version: str = "3",
    mode: str | None = None,
    recipient: str | None = None,
    recipient_type: str = "individual",
) -> dict[str, Any]:
    if mode is not None and mode not in ("draft", "published"):
        raise ValueError("mode must be 'draft' or 'published'")
    if bool(flow_id) == bool(flow_name):
        raise ValueError("Provide exactly one of flow_id or flow_name")
    parameters: dict[str, Any] = {
        "flow_message_version": flow_message_version,
        "flow_cta": flow_cta,
        "flow_action": flow_action,
    }
    if flow_id:
        parameters["flow_id"] = flow_id
    if flow_name:
        parameters["flow_name"] = flow_name
    # Docs (flows/guides/sendingaflow): interactive.action.parameters.mode,
    # "draft" or "published" (default published).
    if mode is not None:
        parameters["mode"] = mode
    if flow_token:
        parameters["flow_token"] = flow_token
    if flow_action_payload:
        parameters["flow_action_payload"] = dict(flow_action_payload)
    interactive: dict[str, Any] = {
        "type": "flow",
        "body": {"text": body},
        "action": {"name": "flow", "parameters": parameters},
    }
    optional_header_footer(interactive, header=header, footer=footer)
    return _envelope(recipient_id, interactive, recipient, recipient_type)


def build_catalog_message(
    body: str,
    recipient_id: str | None = "",
    *,
    thumbnail_product_retailer_id: str | None = None,
    footer: HeaderFooter = None,
    recipient: str | None = None,
    recipient_type: str = "individual",
) -> dict[str, Any]:
    action: dict[str, Any] = {"name": "catalog_message"}
    if thumbnail_product_retailer_id:
        action["parameters"] = {
            "thumbnail_product_retailer_id": thumbnail_product_retailer_id
        }
    interactive: dict[str, Any] = {
        "type": "catalog_message",
        "body": {"text": body},
        "action": action,
    }
    optional_header_footer(interactive, footer=footer)
    return _envelope(recipient_id, interactive, recipient, recipient_type)


def build_product(
    recipient_id: str | None,
    catalog_id: str,
    product_retailer_id: str,
    *,
    body: str | None = None,
    footer: HeaderFooter = None,
    recipient: str | None = None,
    recipient_type: str = "individual",
) -> dict[str, Any]:
    interactive: dict[str, Any] = {
        "type": "product",
        "action": {
            "catalog_id": catalog_id,
            "product_retailer_id": product_retailer_id,
        },
    }
    if body:
        interactive["body"] = {"text": body}
    optional_header_footer(interactive, footer=footer)
    return _envelope(recipient_id, interactive, recipient, recipient_type)


def build_product_list(
    recipient_id: str | None,
    catalog_id: str,
    header: str | Mapping[str, Any],
    body: str,
    sections: list[Mapping[str, Any]],
    *,
    footer: HeaderFooter = None,
    recipient: str | None = None,
    recipient_type: str = "individual",
) -> dict[str, Any]:
    interactive: dict[str, Any] = {
        "type": "product_list",
        "header": text_object(header, field="header"),
        "body": {"text": body},
        "action": {"catalog_id": catalog_id, "sections": list(sections)},
    }
    optional_header_footer(interactive, footer=footer)
    return _envelope(recipient_id, interactive, recipient, recipient_type)


def build_address_message(
    body: str,
    recipient_id: str | None = "",
    *,
    country: str,
    header: HeaderFooter = None,
    footer: HeaderFooter = None,
    parameters: Mapping[str, Any] | None = None,
    recipient: str | None = None,
    recipient_type: str = "individual",
) -> dict[str, Any]:
    params = dict(parameters or {})
    params.setdefault("country", country)
    interactive: dict[str, Any] = {
        "type": "address_message",
        "body": {"text": body},
        "action": {"name": "address_message", "parameters": params},
    }
    optional_header_footer(interactive, header=header, footer=footer)
    return _envelope(recipient_id, interactive, recipient, recipient_type)


def warn_call_permission_header_footer(
    header: HeaderFooter, footer: HeaderFooter, stacklevel: int = 3
) -> None:
    if header or footer:
        warnings.warn(
            "Free-form call permission requests do not support header/footer; "
            "they are ignored and not sent.",
            DeprecationWarning,
            stacklevel=stacklevel,
        )


def build_call_permission_request(
    recipient_id: str | None = "",
    *,
    body: str | None = None,
    recipient: str | None = None,
    recipient_type: str = "individual",
) -> dict[str, Any]:
    interactive: dict[str, Any] = {
        "type": "call_permission_request",
        "action": {"name": "call_permission_request"},
    }
    if body:
        interactive["body"] = {"text": body}
    return _envelope(recipient_id, interactive, recipient, recipient_type)
