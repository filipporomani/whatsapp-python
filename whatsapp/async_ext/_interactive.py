"""Async interactive Cloud API helpers beyond lists/reply buttons."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .. import _payloads_interactive as P
from .._http import async_post_json
from ._helpers import messages_url


async def send_flow(
    self,
    body: str,
    recipient_id: str,
    flow_cta: str,
    *,
    flow_id: str | None = None,
    flow_name: str | None = None,
    flow_token: str | None = None,
    flow_action: str = "navigate",
    flow_action_payload: Mapping[str, Any] | None = None,
    header: str | Mapping[str, Any] | None = None,
    footer: str | Mapping[str, Any] | None = None,
    flow_message_version: str = "3",
    sender=None,
) -> dict[str, Any]:
    """
    Send a WhatsApp Flows interactive message.

    Provide either ``flow_id`` or ``flow_name`` (not both).
    REFERENCE: https://developers.facebook.com/docs/whatsapp/flows
    """
    payload = P.build_flow(
        body,
        recipient_id,
        flow_cta,
        flow_id=flow_id,
        flow_name=flow_name,
        flow_token=flow_token,
        flow_action=flow_action,
        flow_action_payload=flow_action_payload,
        header=header,
        footer=footer,
        flow_message_version=flow_message_version,
    )
    return await async_post_json(self, messages_url(self, sender), payload)


async def send_catalog_message(
    self,
    body: str,
    recipient_id: str,
    *,
    thumbnail_product_retailer_id: str | None = None,
    footer: str | Mapping[str, Any] | None = None,
    sender=None,
) -> dict[str, Any]:
    """Send a catalog thumbnail message."""
    payload = P.build_catalog_message(
        body,
        recipient_id,
        thumbnail_product_retailer_id=thumbnail_product_retailer_id,
        footer=footer,
    )
    return await async_post_json(self, messages_url(self, sender), payload)


async def send_product(
    self,
    recipient_id: str,
    catalog_id: str,
    product_retailer_id: str,
    *,
    body: str | None = None,
    footer: str | Mapping[str, Any] | None = None,
    sender=None,
) -> dict[str, Any]:
    """Send a single-product message."""
    payload = P.build_product(
        recipient_id, catalog_id, product_retailer_id, body=body, footer=footer
    )
    return await async_post_json(self, messages_url(self, sender), payload)


async def send_product_list(
    self,
    recipient_id: str,
    catalog_id: str,
    header: str | Mapping[str, Any],
    body: str,
    sections: list[Mapping[str, Any]],
    *,
    footer: str | Mapping[str, Any] | None = None,
    sender=None,
) -> dict[str, Any]:
    """Send a multi-product list message (up to 30 products)."""
    payload = P.build_product_list(
        recipient_id, catalog_id, header, body, sections, footer=footer
    )
    return await async_post_json(self, messages_url(self, sender), payload)


async def send_address_message(
    self,
    body: str,
    recipient_id: str,
    *,
    country: str,
    header: str | Mapping[str, Any] | None = None,
    footer: str | Mapping[str, Any] | None = None,
    parameters: Mapping[str, Any] | None = None,
    sender=None,
) -> dict[str, Any]:
    """
    Request a delivery address from the user.

    ``country`` should be an ISO country code supported by address messages
    (for example ``IN`` or ``SG``).
    """
    payload = P.build_address_message(
        body,
        recipient_id,
        country=country,
        header=header,
        footer=footer,
        parameters=parameters,
    )
    return await async_post_json(self, messages_url(self, sender), payload)


async def send_call_permission_request(
    self,
    recipient_id: str,
    *,
    body: str | None = None,
    header: str | Mapping[str, Any] | None = None,
    footer: str | Mapping[str, Any] | None = None,
    sender=None,
) -> dict[str, Any]:
    """Ask the user for permission to place a WhatsApp call."""
    payload = P.build_call_permission_request(
        recipient_id, body=body, header=header, footer=footer
    )
    return await async_post_json(self, messages_url(self, sender), payload)
