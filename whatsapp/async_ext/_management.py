"""Template and business-profile management (WhatsApp Business Management API)."""

from __future__ import annotations

import logging

from .._http import async_session
from ..errors import Handle
from ..ext._helpers import resolve_sender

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
_TPL_REF = "https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates"
_PROFILE_REF = "https://developers.facebook.com/docs/whatsapp/cloud-api/reference/business-profiles"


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
) -> dict:
    """List message templates of the WhatsApp Business Account.

    REFERENCE: https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates
    """
    waba = _waba(self)
    params = {"limit": limit, "status": status, "name": name, "after": after}
    params = {k: v for k, v in params.items() if v is not None}
    return await _graph(self, "GET", f"{self.base_url}/{waba}/message_templates", params=params)


async def create_template(
    self,
    name: str,
    category: str,
    language: str,
    components: list,
    allow_category_change: bool | None = None,
) -> dict:
    """Create a message template (submitted to Meta for review).

    REFERENCE: https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates
    """
    waba = _waba(self)
    body: dict = {
        "name": name,
        "category": category,
        "language": language,
        "components": components,
    }
    if allow_category_change is not None:
        body["allow_category_change"] = allow_category_change
    _log.info("Creating template %s", name)
    return await _graph(self, "POST", f"{self.base_url}/{waba}/message_templates", json=body)


async def delete_template(self, name: str, hsm_id: str | None = None) -> dict:
    """Delete a message template by name (optionally a single hsm_id).

    REFERENCE: https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates
    """
    waba = _waba(self)
    params = {"name": name}
    if hsm_id is not None:
        params["hsm_id"] = hsm_id
    _log.info("Deleting template %s", name)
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
    phone_id = resolve_sender(self, sender)
    body = {"messaging_product": "whatsapp", **fields}
    return await _graph(
        self, "POST", f"{self.base_url}/{phone_id}/whatsapp_business_profile", json=body
    )
