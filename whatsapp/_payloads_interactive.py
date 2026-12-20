"""Pure payload builders for interactive messages (shared by sync and async)."""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Union

from .ext._helpers import optional_header_footer, text_object

HeaderFooter = Optional[Union[str, Mapping[str, Any]]]


def _envelope(to: str, interactive: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": to,
        "type": "interactive",
        "interactive": interactive,
    }


def build_button_message(button: Dict[Any, Any]) -> Dict[Any, Any]:
    data = {"type": "list", "action": button.get("action")}
    if button.get("header"):
        data["header"] = text_object(button.get("header"), field="header")
    if button.get("body"):
        data["body"] = text_object(button.get("body"), field="body")
    if button.get("footer"):
        data["footer"] = text_object(button.get("footer"), field="footer")
    if button.get("type"):
        data["type"] = button.get("type")
    return data


def build_button(button: Dict[Any, Any], recipient_id: str) -> Dict[str, Any]:
    return {
        "messaging_product": "whatsapp",
        "to": recipient_id,
        "type": "interactive",
        "interactive": build_button_message(button),
    }


def build_reply_button(button: Dict[Any, Any], recipient_id: str) -> Dict[str, Any]:
    if len(button["action"]["buttons"]) > 3:
        raise ValueError("The maximum number of buttons is 3.")
    return _envelope(recipient_id, button)


def build_cta_url(
    body: str,
    display_text: str,
    url: str,
    recipient_id: str,
    header: str = None,
    footer: str = None,
) -> Dict[str, Any]:
    interactive: Dict[Any, Any] = {
        "type": "cta_url",
        "body": {"text": body},
        "action": {
            "name": "cta_url",
            "parameters": {"display_text": display_text, "url": url},
        },
    }
    if header:
        interactive["header"] = {"type": "text", "text": header}
    if footer:
        interactive["footer"] = {"text": footer}
    return _envelope(recipient_id, interactive)


def build_location_request(body: str, recipient_id: str) -> Dict[str, Any]:
    return _envelope(
        recipient_id,
        {
            "type": "location_request_message",
            "body": {"text": body},
            "action": {"name": "send_location"},
        },
    )


def build_flow(
    body: str,
    recipient_id: str,
    flow_cta: str,
    *,
    flow_id: Optional[str] = None,
    flow_name: Optional[str] = None,
    flow_token: Optional[str] = None,
    flow_action: str = "navigate",
    flow_action_payload: Optional[Mapping[str, Any]] = None,
    header: HeaderFooter = None,
    footer: HeaderFooter = None,
    flow_message_version: str = "3",
) -> Dict[str, Any]:
    if bool(flow_id) == bool(flow_name):
        raise ValueError("Provide exactly one of flow_id or flow_name")
    parameters: Dict[str, Any] = {
        "flow_message_version": flow_message_version,
        "flow_cta": flow_cta,
        "flow_action": flow_action,
    }
    if flow_id:
        parameters["flow_id"] = flow_id
    if flow_name:
        parameters["flow_name"] = flow_name
    if flow_token:
        parameters["flow_token"] = flow_token
    if flow_action_payload:
        parameters["flow_action_payload"] = dict(flow_action_payload)
    interactive: Dict[str, Any] = {
        "type": "flow",
        "body": {"text": body},
        "action": {"name": "flow", "parameters": parameters},
    }
    optional_header_footer(interactive, header=header, footer=footer)
    return _envelope(recipient_id, interactive)


def build_catalog_message(
    body: str,
    recipient_id: str,
    *,
    thumbnail_product_retailer_id: Optional[str] = None,
    footer: HeaderFooter = None,
) -> Dict[str, Any]:
    action: Dict[str, Any] = {"name": "catalog_message"}
    if thumbnail_product_retailer_id:
        action["parameters"] = {
            "thumbnail_product_retailer_id": thumbnail_product_retailer_id
        }
    interactive: Dict[str, Any] = {
        "type": "catalog_message",
        "body": {"text": body},
        "action": action,
    }
    optional_header_footer(interactive, footer=footer)
    return _envelope(recipient_id, interactive)


def build_product(
    recipient_id: str,
    catalog_id: str,
    product_retailer_id: str,
    *,
    body: Optional[str] = None,
    footer: HeaderFooter = None,
) -> Dict[str, Any]:
    interactive: Dict[str, Any] = {
        "type": "product",
        "action": {
            "catalog_id": catalog_id,
            "product_retailer_id": product_retailer_id,
        },
    }
    if body:
        interactive["body"] = {"text": body}
    optional_header_footer(interactive, footer=footer)
    return _envelope(recipient_id, interactive)


def build_product_list(
    recipient_id: str,
    catalog_id: str,
    header: Union[str, Mapping[str, Any]],
    body: str,
    sections: List[Mapping[str, Any]],
    *,
    footer: HeaderFooter = None,
) -> Dict[str, Any]:
    interactive: Dict[str, Any] = {
        "type": "product_list",
        "header": text_object(header, field="header"),
        "body": {"text": body},
        "action": {"catalog_id": catalog_id, "sections": list(sections)},
    }
    optional_header_footer(interactive, footer=footer)
    return _envelope(recipient_id, interactive)


def build_address_message(
    body: str,
    recipient_id: str,
    *,
    country: str,
    header: HeaderFooter = None,
    footer: HeaderFooter = None,
    parameters: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    params = dict(parameters or {})
    params.setdefault("country", country)
    interactive: Dict[str, Any] = {
        "type": "address_message",
        "body": {"text": body},
        "action": {"name": "address_message", "parameters": params},
    }
    optional_header_footer(interactive, header=header, footer=footer)
    return _envelope(recipient_id, interactive)


def build_call_permission_request(
    recipient_id: str,
    *,
    body: Optional[str] = None,
    header: HeaderFooter = None,
    footer: HeaderFooter = None,
) -> Dict[str, Any]:
    interactive: Dict[str, Any] = {
        "type": "call_permission_request",
        "action": {"name": "call_permission_request"},
    }
    if body:
        interactive["body"] = {"text": body}
    optional_header_footer(interactive, header=header, footer=footer)
    return _envelope(recipient_id, interactive)
