"""WhatsApp Flows: upload / read the business public key (Cloud API).

The public key is used by Meta to encrypt the data exchanged with a Flow
endpoint; Meta signs it on upload. See :mod:`whatsapp.flows_endpoint`.
"""

from __future__ import annotations

import base64
import binascii
import logging
from typing import Any

from .._http import sync_request
from ..errors import Handle
from ._helpers import resolve_sender

_log = logging.getLogger("whatsapp")

_BEGIN = "-----BEGIN PUBLIC KEY-----"
_END = "-----END PUBLIC KEY-----"


def validate_public_key_pem(public_key_pem) -> str:
    """Return the normalised PEM, or raise ``ValueError`` if it is not a PUBLIC key.

    A block that mentions ``PRIVATE KEY`` is always refused, so a private key
    can never be uploaded by mistake.
    """
    if isinstance(public_key_pem, (bytes, bytearray)):
        try:
            public_key_pem = bytes(public_key_pem).decode("ascii")
        except UnicodeDecodeError as exc:
            raise ValueError("public_key_pem is not a valid PEM public key") from exc
    if not isinstance(public_key_pem, str):
        raise ValueError("public_key_pem must be a PEM string")
    pem = public_key_pem.strip()
    if "PRIVATE KEY" in pem.upper():
        raise ValueError("Refusing to upload a PRIVATE key: pass the PUBLIC key PEM")
    if not (pem.startswith(_BEGIN) and pem.endswith(_END)):
        raise ValueError(f"public_key_pem must be a PEM block ({_BEGIN} ... {_END})")
    body = "".join(pem[len(_BEGIN) : -len(_END)].split())
    try:
        if not body or not base64.b64decode(body, validate=True):
            raise ValueError
    except (binascii.Error, ValueError) as exc:
        raise ValueError("public_key_pem has an invalid PEM body") from exc
    return pem


def encryption_url(self, phone_number_id=None) -> str:
    phone_id = str(resolve_sender(self, phone_number_id))
    if not phone_id.isdigit():
        raise ValueError("phone_number_id must be a numeric phone number ID")
    return f"{self.base_url}/{phone_id}/whatsapp_business_encryption"


def set_business_public_key(self, public_key_pem: str, phone_number_id: str | None = None) -> Any:
    """Upload (and have Meta sign) the business public key used by Flow endpoints.

    ``public_key_pem`` must be a PEM *public* key; private keys are refused.
    Re-upload it after re-registering the number or on ``public-key-missing`` /
    ``public-key-signature-verification`` alerts.

    REFERENCE: https://developers.facebook.com/docs/whatsapp/flows/guides/implementingyourflowendpoint
    """
    pem = validate_public_key_pem(public_key_pem)
    url = encryption_url(self, phone_number_id)
    headers = {k: v for k, v in self.headers.items() if k.lower() != "content-type"}
    _log.info("Uploading Flows business public key")
    r = sync_request(self, "POST", url, headers=headers, data={"business_public_key": pem})
    payload = r.json()
    if r.status_code == 200:
        return payload
    _log.info("Graph API error (status=%s)", r.status_code)
    return Handle(payload)


def get_business_public_key(self, phone_number_id: str | None = None) -> Any:
    """Read the business public key and its signature status for a number."""
    url = encryption_url(self, phone_number_id)
    r = sync_request(self, "GET", url)
    payload = r.json()
    if r.status_code == 200:
        return payload
    _log.info("Graph API error (status=%s)", r.status_code)
    return Handle(payload)
