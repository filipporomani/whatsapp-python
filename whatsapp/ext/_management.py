"""Template and business-profile management (WhatsApp Business Management API)."""

from __future__ import annotations

import logging

from .._http import sync_request
from ..errors import Handle
from ._helpers import resolve_sender

_log = logging.getLogger("whatsapp")


PROFILE_FIELDS = frozenset(
    {"about", "address", "description", "email", "messaging_product",
     "profile_picture_handle", "vertical", "websites"}
)
# https://developers.facebook.com/docs/whatsapp/cloud-api/reference/business-profiles
PROFILE_VERTICALS = frozenset(
    {"", "ALCOHOL", "APPAREL", "AUTO", "BEAUTY", "EDU", "ENTERTAIN", "EVENT_PLAN",
     "FINANCE", "GOVT", "GROCERY", "HEALTH", "HOTEL", "NONPROFIT", "ONLINE_GAMBLING",
     "OTC_DRUGS", "OTHER", "PHYSICAL_GAMBLING", "PROF_SERVICES", "RESTAURANT",
     "RETAIL", "TRAVEL"}
)
_PROFILE_LIMITS = {"address": 256, "description": 512, "email": 128}
MAX_HSM_IDS = 100  # template-management docs: "up to 100 template IDs per request"


def validate_profile_fields(fields: dict) -> None:
    """Raise ``ValueError`` for unknown/invalid profile fields (before any request)."""
    unknown = sorted(set(fields) - PROFILE_FIELDS)
    if unknown:
        raise ValueError(f"Unknown business profile field(s): {', '.join(unknown)}")
    if "vertical" in fields and fields["vertical"] not in PROFILE_VERTICALS:
        raise ValueError(
            f"Invalid vertical {fields['vertical']!r}; expected one of "
            f"{sorted(v for v in PROFILE_VERTICALS if v)} or ''"
        )
    about = fields.get("about")
    if about is not None and not 1 <= len(about) <= 139:
        raise ValueError("about must be between 1 and 139 characters")
    for key, limit in _PROFILE_LIMITS.items():
        value = fields.get(key)
        if value is not None and len(value) > limit:
            raise ValueError(f"{key} must be at most {limit} characters")
    websites = fields.get("websites")
    if websites is not None:
        if not isinstance(websites, (list, tuple)) or len(websites) > 2:
            raise ValueError("websites must be a list of at most 2 URLs")
        for url in websites:
            if len(url) > 256 or not url.startswith(("http://", "https://")):
                raise ValueError(
                    "each website must start with http:// or https:// "
                    "and be at most 256 characters"
                )


def build_template_body(
    name, category, language, components, allow_category_change, *,
    parameter_format, message_send_ttl_seconds, sub_category,
    library_template_name, library_template_button_inputs, library_template_body_inputs,
) -> dict:
    """Body of POST /{waba}/message_templates (field names per the Graph reference)."""
    if parameter_format is not None and parameter_format.upper() not in (
        "NAMED",
        "POSITIONAL",
    ):
        raise ValueError("parameter_format must be 'NAMED' or 'POSITIONAL'")
    body: dict = {"name": name, "category": category, "language": language}
    if components is not None:
        body["components"] = components
    optional = {
        "allow_category_change": allow_category_change,
        "parameter_format": parameter_format.upper() if parameter_format else None,
        "message_send_ttl_seconds": message_send_ttl_seconds,
        "sub_category": sub_category,
        "library_template_name": library_template_name,
        "library_template_button_inputs": library_template_button_inputs,
        "library_template_body_inputs": library_template_body_inputs,
    }
    body.update({k: v for k, v in optional.items() if v is not None})
    return body


def delete_template_params(name, hsm_id, hsm_ids) -> dict:
    """Query params for DELETE message_templates; ``hsm_ids`` excludes name/hsm_id."""
    if hsm_ids is not None:
        if name is not None or hsm_id is not None:
            raise ValueError("hsm_ids cannot be combined with name or hsm_id")
        ids = list(hsm_ids)
        if not ids or len(ids) > MAX_HSM_IDS:
            raise ValueError(f"hsm_ids must contain between 1 and {MAX_HSM_IDS} ids")
        # docs example: hsm_ids=[1387372356726668,1304694804498707]
        return {"hsm_ids": "[" + ",".join(str(i) for i in ids) + "]"}
    if name is None and hsm_id is None:
        raise ValueError("delete_template requires name, hsm_id or hsm_ids")
    params = {}
    if name is not None:
        params["name"] = name
    if hsm_id is not None:
        params["hsm_id"] = hsm_id
    return params


def _graph(self, method: str, url: str, *, params=None, json=None) -> dict:
    kwargs = {}
    if params:
        kwargs["params"] = params
    if json is not None:
        kwargs["json"] = json
    r = sync_request(self, method, url, **kwargs)
    payload = r.json()
    if r.status_code in (200, 201):
        return payload
    _log.info("Graph API error (status=%s)", r.status_code)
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


def list_templates(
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
    return _graph(self, "GET", f"{self.base_url}/{waba}/message_templates", params=params)


def create_template(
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
    return _graph(self, "POST", f"{self.base_url}/{waba}/message_templates", json=body)


def delete_template(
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
    return _graph(self, "DELETE", f"{self.base_url}/{waba}/message_templates", params=params)


def get_business_profile(self, fields: str | None = None, sender=None) -> dict:
    """Get the WhatsApp business profile of a phone number.

    REFERENCE: https://developers.facebook.com/docs/whatsapp/cloud-api/reference/business-profiles
    """
    phone_id = resolve_sender(self, sender)
    params = {"fields": fields or _DEFAULT_FIELDS}
    return _graph(
        self, "GET", f"{self.base_url}/{phone_id}/whatsapp_business_profile", params=params
    )


def update_business_profile(self, sender=None, **fields) -> dict:
    """Update the WhatsApp business profile (about, address, email, websites, ...).

    REFERENCE: https://developers.facebook.com/docs/whatsapp/cloud-api/reference/business-profiles
    """
    if not fields:
        raise ValueError("update_business_profile requires at least one field")
    validate_profile_fields(fields)
    phone_id = resolve_sender(self, sender)
    body = {"messaging_product": "whatsapp", **fields}
    return _graph(
        self, "POST", f"{self.base_url}/{phone_id}/whatsapp_business_profile", json=body
    )
