"""Template and business-profile management (WhatsApp Business Management API)."""

from __future__ import annotations

import logging

from .._http import async_session
from ..errors import Handle
from ..ext._helpers import resolve_sender
from ..ext._management import (
    build_template_body,
    delete_template_params,
    validate_profile_fields,
)

_log = logging.getLogger("whatsapp")



async def _graph(self, method: str, url: str, *, params=None, json=None) -> dict:
    async with async_session(self) as s:
        async with s.request(
            method, url, headers=self.headers, params=params or None, json=json
        ) as r:
            payload = await r.json()
            if r.status in (200, 201):
                return payload
            _log.info("Graph API error (status=%s)", r.status)
            return Handle(payload)


_DEFAULT_FIELDS = "about,address,description,email,profile_picture_url,websites,vertical"


def _waba(self) -> str:
    waba = getattr(self, "business_account_id", None)
    if not waba:
        raise ValueError(
            "business_account_id is required for this call; "
            "pass business_account_id=... to WhatsApp()"
        )
    return waba


async def list_templates(
    self,
    limit: int = 100,
    status: str | None = None,
    name: str | None = None,
    after: str | None = None,
    *,
    before: str | None = None,
    fields: str | None = None,
) -> dict:
    """List message templates of the WhatsApp Business Account.

    ``fields`` (e.g. ``"name,status"``) and the ``before``/``after`` paging
    cursors are standard Graph API parameters; ``name`` is a documented filter.

    REFERENCE: https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates
    """
    waba = _waba(self)
    params = {
        "limit": limit,
        "status": status,
        "name": name,
        "after": after,
        "before": before,
        "fields": fields,
    }
    params = {k: v for k, v in params.items() if v is not None}
    return await _graph(self, "GET", f"{self.base_url}/{waba}/message_templates", params=params)


async def create_template(
    self,
    name: str,
    category: str,
    language: str,
    components: list | None = None,
    allow_category_change: bool | None = None,
    *,
    parameter_format: str | None = None,
    message_send_ttl_seconds: int | None = None,
    sub_category: str | None = None,
    library_template_name: str | None = None,
    library_template_button_inputs: list | None = None,
    library_template_body_inputs: dict | None = None,
) -> dict:
    """Create a message template (submitted to Meta for review).

    ``components`` may be omitted when using ``library_template_name``.
    ``parameter_format`` is ``"NAMED"`` or ``"POSITIONAL"``.

    REFERENCE: https://developers.facebook.com/docs/graph-api/reference/whats-app-business-account/message_templates/
    """
    waba = _waba(self)
    body = build_template_body(
        name, category, language, components, allow_category_change,
        parameter_format=parameter_format,
        message_send_ttl_seconds=message_send_ttl_seconds,
        sub_category=sub_category,
        library_template_name=library_template_name,
        library_template_button_inputs=library_template_button_inputs,
        library_template_body_inputs=library_template_body_inputs,
    )
    _log.info("Creating template %s", name)
    return await _graph(self, "POST", f"{self.base_url}/{waba}/message_templates", json=body)


async def delete_template(
    self,
    name: str | None = None,
    hsm_id: str | None = None,
    *,
    hsm_ids: list | None = None,
) -> dict:
    """Delete a message template by name (optionally a single hsm_id), or in
    bulk with ``hsm_ids`` (max 100, mutually exclusive with name/hsm_id).

    REFERENCE: https://developers.facebook.com/docs/graph-api/reference/whats-app-business-account/message_templates/
    """
    waba = _waba(self)
    params = delete_template_params(name, hsm_id, hsm_ids)
    _log.info("Deleting template %s", name or hsm_ids)
    return await _graph(self, "DELETE", f"{self.base_url}/{waba}/message_templates", params=params)


async def get_business_profile(self, fields: str | None = None, sender=None) -> dict:
    """Get the WhatsApp business profile of a phone number.

    REFERENCE: https://developers.facebook.com/docs/whatsapp/cloud-api/reference/business-profiles
    """
    phone_id = resolve_sender(self, sender)
    params = {"fields": fields or _DEFAULT_FIELDS}
    return await _graph(
        self, "GET", f"{self.base_url}/{phone_id}/whatsapp_business_profile", params=params
    )


async def update_business_profile(self, sender=None, **fields) -> dict:
    """Update the WhatsApp business profile (about, address, email, websites, ...).

    REFERENCE: https://developers.facebook.com/docs/whatsapp/cloud-api/reference/business-profiles
    """
    if not fields:
        raise ValueError("update_business_profile requires at least one field")
    validate_profile_fields(fields)
    phone_id = resolve_sender(self, sender)
    body = {"messaging_product": "whatsapp", **fields}
    return await _graph(
        self, "POST", f"{self.base_url}/{phone_id}/whatsapp_business_profile", json=body
    )
