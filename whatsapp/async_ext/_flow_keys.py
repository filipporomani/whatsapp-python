"""WhatsApp Flows: upload / read the business public key (async)."""

from __future__ import annotations

import logging
from typing import Any

from .._http import async_session
from ..errors import Handle
from ..ext._flow_keys import encryption_url, validate_public_key_pem

_log = logging.getLogger("whatsapp")


async def set_business_public_key(
    self, public_key_pem: str, phone_number_id: str | None = None
) -> Any:
    """Upload (and have Meta sign) the business public key. See the sync version."""
    pem = validate_public_key_pem(public_key_pem)
    url = encryption_url(self, phone_number_id)
    headers = {k: v for k, v in self.headers.items() if k.lower() != "content-type"}
    _log.info("Uploading Flows business public key")
    async with async_session(self) as s:
        async with s.request(
            "POST", url, headers=headers, data={"business_public_key": pem}
        ) as r:
            payload = await r.json()
            if r.status == 200:
                return payload
            _log.info("Graph API error (status=%s)", r.status)
            return Handle(payload)


async def get_business_public_key(self, phone_number_id: str | None = None) -> Any:
    """Read the business public key and its signature status."""
    url = encryption_url(self, phone_number_id)
    async with async_session(self) as s:
        async with s.request("GET", url, headers=self.headers) as r:
            payload = await r.json()
            if r.status == 200:
                return payload
            _log.info("Graph API error (status=%s)", r.status)
            return Handle(payload)
