"""WhatsApp Flows management (Graph "Flows API"), async implementation.

Pure helpers/validators are shared with :mod:`whatsapp.ext._flows`.
"""

from __future__ import annotations

import logging
from typing import Any

import aiohttp

from .._http import async_session
from ..errors import Handle
from ..ext._flows import (
    build_create_body,
    build_fields,
    build_metadata_body,
    check_strict,
    find_flow_json_asset,
    form_headers,
    list_params,
    migrate_params,
    parse_downloaded_json,
    upload_parts,
    validate_id,
)
from ..ext._management import _waba

_log = logging.getLogger("whatsapp")


async def _graph(self, method: str, url: str, *, params=None, json=None, **kw) -> Any:
    async with async_session(self) as s:
        async with s.request(
            method, url, params=params or None, json=json,
            **({"headers": self.headers} if "headers" not in kw else {}), **kw,
        ) as r:
            payload = await r.json()
            if r.status in (200, 201):
                return payload
            _log.info("Graph API error (status=%s)", r.status)
            Handle(payload)  # always raises
            raise AssertionError("unreachable")


async def create_flow(
    self,
    name: str,
    categories=("OTHER",),
    flow_json=None,
    publish: bool = False,
    clone_flow_id: str | None = None,
    endpoint_uri: str | None = None,
    *,
    strict: bool = False,
) -> dict:
    """Create a flow (DRAFT). See the sync :func:`whatsapp.ext._flows.create_flow`."""
    waba = validate_id(_waba(self), "business_account_id")
    body = build_create_body(name, categories, flow_json, publish, clone_flow_id, endpoint_uri)
    _log.info("Creating flow %s", name)
    r = await _graph(self, "POST", f"{self.base_url}/{waba}/flows", json=body)
    return check_strict(r, strict)


async def update_flow_metadata(
    self,
    flow_id: str,
    name: str | None = None,
    categories=None,
    endpoint_uri: str | None = None,
    application_id: str | None = None,
) -> dict:
    """Update a flow's metadata (at least one field)."""
    fid = validate_id(flow_id)
    body = build_metadata_body(name, categories, endpoint_uri, application_id)
    return await _graph(self, "POST", f"{self.base_url}/{fid}", json=body)


async def update_flow_json(self, flow_id: str, flow_json, *, strict: bool = False) -> dict:
    """Upload a new Flow JSON (dict, str, bytes or path to a .json file; max 10 MB)."""
    fid = validate_id(flow_id)
    content, fields = upload_parts(flow_json)
    form = aiohttp.FormData()
    form.add_field("file", content, filename="flow.json", content_type="application/json")
    for k, v in fields.items():
        form.add_field(k, v)
    r = await _graph(
        self, "POST", f"{self.base_url}/{fid}/assets",
        headers=form_headers(self.headers), data=form,
    )
    return check_strict(r, strict, fid)


async def list_flows(
    self, limit: int | None = None, after: str | None = None, before: str | None = None
) -> dict:
    """List the flows of the WhatsApp Business Account."""
    waba = validate_id(_waba(self), "business_account_id")
    return await _graph(
        self, "GET", f"{self.base_url}/{waba}/flows", params=list_params(limit, after, before)
    )


async def get_flow(
    self, flow_id: str, fields=None, health_phone_number_id: str | None = None
) -> dict:
    """Get a flow. Default fields: id,name,status,categories,validation_errors."""
    fid = validate_id(flow_id)
    params = {"fields": build_fields(fields, health_phone_number_id)}
    return await _graph(self, "GET", f"{self.base_url}/{fid}", params=params)


async def get_flow_preview(self, flow_id: str, invalidate: bool = False) -> dict:
    """Get the flow preview URL (``invalidate=True`` generates a fresh one)."""
    fid = validate_id(flow_id)
    params = {"fields": f"preview.invalidate({'true' if invalidate else 'false'})"}
    return await _graph(self, "GET", f"{self.base_url}/{fid}", params=params)


async def list_flow_assets(self, flow_id: str) -> dict:
    """List the assets (e.g. the FLOW_JSON) of a flow."""
    fid = validate_id(flow_id)
    return await _graph(self, "GET", f"{self.base_url}/{fid}/assets")


async def download_flow_json(self, flow_id: str) -> dict:
    """Download and parse the Flow JSON; the pre-signed URL is fetched WITHOUT the token."""
    url = find_flow_json_asset(await list_flow_assets(self, flow_id))
    async with async_session(self) as s:
        async with s.request("GET", url, headers={}) as r:
            if r.status != 200:
                _log.info("Error downloading flow JSON (status=%s)", r.status)
                Handle(await r.json())  # always raises
                raise AssertionError("unreachable")
            text = await r.text()
    return parse_downloaded_json(text)


async def publish_flow(self, flow_id: str) -> dict:
    """Publish a DRAFT flow (irreversible)."""
    fid = validate_id(flow_id)
    return await _graph(self, "POST", f"{self.base_url}/{fid}/publish")


async def deprecate_flow(self, flow_id: str) -> dict:
    """Deprecate a PUBLISHED flow."""
    fid = validate_id(flow_id)
    return await _graph(self, "POST", f"{self.base_url}/{fid}/deprecate")


async def delete_flow(self, flow_id: str) -> dict:
    """Delete a flow (DRAFT only)."""
    fid = validate_id(flow_id)
    return await _graph(self, "DELETE", f"{self.base_url}/{fid}")


async def migrate_flows(
    self, source_waba_id: str, source_flow_names: list[str] | None = None
) -> dict:
    """Migrate flows (max 100 names) from another WABA into this one."""
    waba = validate_id(_waba(self), "business_account_id")
    params = migrate_params(source_waba_id, source_flow_names)
    return await _graph(self, "POST", f"{self.base_url}/{waba}/migrate_flows", params=params)


__all__ = [
    "create_flow", "update_flow_metadata", "update_flow_json", "list_flows", "get_flow",
    "get_flow_preview", "list_flow_assets", "download_flow_json", "publish_flow",
    "deprecate_flow", "delete_flow", "migrate_flows",
]
