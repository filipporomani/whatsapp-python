"""WhatsApp Flows management (Graph "Flows API"), sync implementation.

REFERENCE: https://developers.facebook.com/docs/whatsapp/flows/reference/flowsapi
"""

from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path
from typing import Any

from .._http import sync_request
from ..errors import FlowValidationError, Handle
from ._management import _waba

_log = logging.getLogger("whatsapp")

FLOW_CATEGORIES = frozenset(
    {"SIGN_UP", "SIGN_IN", "APPOINTMENT_BOOKING", "LEAD_GENERATION", "CONTACT_US",
     "CUSTOMER_SUPPORT", "SURVEY", "OTHER"}
)
FLOW_STATUSES = frozenset({"DRAFT", "PUBLISHED", "DEPRECATED", "BLOCKED", "THROTTLED"})
DEFAULT_FLOW_FIELDS = ("id", "name", "status", "categories", "validation_errors")
EXTRA_FLOW_FIELDS = frozenset(
    {"json_version", "data_api_version", "endpoint_uri", "preview",
     "whatsapp_business_account", "application", "health_status"}
)
MAX_FLOW_JSON_BYTES = 10 * 1024 * 1024
MAX_MIGRATE_NAMES = 100

_ID_RE = re.compile(r"[0-9]+")
_PREVIEW_RE = re.compile(r"preview\.invalidate\((?:true|false)\)")
_HEALTH_RE = re.compile(r"health_status\.phone_number\([0-9]+\)")


# ------------------------------------------------------------ pure helpers


def validate_id(value: Any, what: str = "flow_id") -> str:
    """Return ``value`` as a digit string or raise ``ValueError`` (goes in URL paths)."""
    text = str(value) if isinstance(value, int) and not isinstance(value, bool) else value
    if not isinstance(text, str) or not _ID_RE.fullmatch(text):
        raise ValueError(f"{what} must be a string of digits, got {value!r}")
    return text


def validate_categories(categories: Any) -> list[str]:
    if isinstance(categories, str):
        categories = [categories]
    try:
        cats = [str(c) for c in categories]
    except TypeError:
        raise ValueError("categories must be a list of flow categories") from None
    if not cats:
        raise ValueError("at least one flow category is required")
    unknown = sorted(set(cats) - FLOW_CATEGORIES)
    if unknown:
        raise ValueError(
            f"Unknown flow category(ies): {', '.join(unknown)}; "
            f"expected any of {sorted(FLOW_CATEGORIES)}"
        )
    return cats


def _check_size(size: int) -> None:
    if size > MAX_FLOW_JSON_BYTES:
        raise ValueError("flow JSON is larger than the 10 MB limit")


def normalize_flow_json(flow_json: Any) -> bytes:
    """Parse ``flow_json`` (dict, JSON str/bytes, or path to a .json file) and
    return the normalised UTF-8 JSON bytes. Raises ``ValueError``."""
    if isinstance(flow_json, (str, os.PathLike)):
        is_path = isinstance(flow_json, os.PathLike) or (
            not flow_json.lstrip().startswith(("{", "[")) and len(flow_json) < 4096
        )
        if is_path:
            path = Path(flow_json)
            try:
                if not path.is_file():
                    raise ValueError(f"flow JSON file not found: {flow_json}")
                _check_size(path.stat().st_size)
                flow_json = path.read_bytes()
            except OSError as exc:
                raise ValueError(f"cannot read flow JSON file: {exc}") from None
    if isinstance(flow_json, (bytes, bytearray)):
        _check_size(len(flow_json))
        try:
            flow_json = bytes(flow_json).decode("utf-8")
        except UnicodeDecodeError:
            raise ValueError("flow JSON is not valid UTF-8") from None
    if isinstance(flow_json, str):
        _check_size(len(flow_json))
        try:
            data = json.loads(flow_json)
        except ValueError as exc:
            raise ValueError(f"flow JSON is not valid JSON: {exc}") from None
    elif isinstance(flow_json, dict):
        data = flow_json
    else:
        raise ValueError("flow_json must be a dict, str, bytes or a path to a .json file")
    if not isinstance(data, dict):
        raise ValueError("flow JSON must be a JSON object")
    try:
        out = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ValueError(f"flow JSON is not serialisable: {exc}") from None
    _check_size(len(out))
    return out


def build_create_body(
    name, categories, flow_json, publish, clone_flow_id, endpoint_uri
) -> dict:
    if not isinstance(name, str) or not name:
        raise ValueError("name is required")
    body: dict = {"name": name, "categories": validate_categories(categories)}
    if flow_json is not None:
        body["flow_json"] = normalize_flow_json(flow_json).decode("utf-8")
    if publish:
        if flow_json is None:
            raise ValueError("publish=True requires a valid flow_json")
        body["publish"] = True
    if clone_flow_id is not None:
        body["clone_flow_id"] = validate_id(clone_flow_id, "clone_flow_id")
    if endpoint_uri is not None:
        body["endpoint_uri"] = endpoint_uri
    return body


def build_metadata_body(name, categories, endpoint_uri, application_id) -> dict:
    body: dict = {}
    if name is not None:
        body["name"] = name
    if categories is not None:
        body["categories"] = validate_categories(categories)
    if endpoint_uri is not None:
        body["endpoint_uri"] = endpoint_uri
    if application_id is not None:
        body["application_id"] = application_id
    if not body:
        raise ValueError("update_flow_metadata requires at least one field")
    return body


def build_fields(fields, health_phone_number_id) -> str:
    if fields is None:
        items = list(DEFAULT_FLOW_FIELDS)
    elif isinstance(fields, str):
        items = [f.strip() for f in fields.split(",") if f.strip()]
    else:
        items = [str(f) for f in fields]
    allowed = set(DEFAULT_FLOW_FIELDS) | EXTRA_FLOW_FIELDS
    for f in items:
        if f not in allowed and not _PREVIEW_RE.fullmatch(f) and not _HEALTH_RE.fullmatch(f):
            raise ValueError(f"Unknown flow field {f!r}; allowed: {sorted(allowed)}")
    if health_phone_number_id is not None:
        pid = validate_id(health_phone_number_id, "health_phone_number_id")
        items = [f for f in items if f != "health_status"]
        items.append(f"health_status.phone_number({pid})")
    if not items:
        raise ValueError("fields must not be empty")
    return ",".join(items)


def list_params(limit, after, before) -> dict:
    params = {"limit": limit, "after": after, "before": before}
    return {k: v for k, v in params.items() if v is not None}


def migrate_params(source_waba_id, source_flow_names) -> dict:
    params: dict = {"source_waba_id": validate_id(source_waba_id, "source_waba_id")}
    if source_flow_names is not None:
        names = [source_flow_names] if isinstance(source_flow_names, str) else list(source_flow_names)
        if not names or len(names) > MAX_MIGRATE_NAMES:
            raise ValueError(f"source_flow_names must contain 1-{MAX_MIGRATE_NAMES} names")
        params["source_flow_names"] = json.dumps(names, ensure_ascii=False, separators=(",", ":"))
    return params


def upload_parts(flow_json) -> tuple[bytes, dict]:
    """Return (file bytes, form fields) of the ``/assets`` multipart upload."""
    return normalize_flow_json(flow_json), {"name": "flow.json", "asset_type": "FLOW_JSON"}


def form_headers(headers: dict) -> dict:
    """Headers without Content-Type so the multipart boundary is set by the HTTP lib."""
    return {k: v for k, v in headers.items() if k.lower() != "content-type"}


def check_strict(payload: Any, strict: bool, flow_id: str | None = None) -> Any:
    if strict and isinstance(payload, dict) and payload.get("validation_errors"):
        raise FlowValidationError(
            list(payload["validation_errors"]), flow_id=flow_id or payload.get("id")
        )
    return payload


def find_flow_json_asset(assets: Any) -> str:
    """Return the ``download_url`` of the FLOW_JSON asset (https required)."""
    items = assets.get("data") if isinstance(assets, dict) else None
    for a in items or []:
        if isinstance(a, dict) and a.get("asset_type") == "FLOW_JSON":
            url = a.get("download_url")
            if not isinstance(url, str) or not url.startswith("https://"):
                raise ValueError("FLOW_JSON asset has no https download_url")
            return url
    raise ValueError("flow has no FLOW_JSON asset")


def parse_downloaded_json(content: bytes | str) -> dict:
    try:
        data = json.loads(content)
    except ValueError as exc:
        raise ValueError(f"downloaded flow JSON is not valid JSON: {exc}") from None
    if not isinstance(data, dict):
        raise ValueError("downloaded flow JSON is not a JSON object")
    return data


# --------------------------------------------------------------- requests


def _graph(self, method: str, url: str, *, params=None, json=None, **kw) -> Any:
    kwargs: dict = dict(kw)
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


def create_flow(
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
    """Create a flow (DRAFT). ``publish`` requires a valid ``flow_json``.

    ``strict=True`` raises :class:`FlowValidationError` when Meta reports
    ``validation_errors``.

    REFERENCE: https://developers.facebook.com/docs/whatsapp/flows/reference/flowsapi#create
    """
    waba = validate_id(_waba(self), "business_account_id")
    body = build_create_body(name, categories, flow_json, publish, clone_flow_id, endpoint_uri)
    _log.info("Creating flow %s", name)
    return check_strict(_graph(self, "POST", f"{self.base_url}/{waba}/flows", json=body), strict)


def update_flow_metadata(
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
    return _graph(self, "POST", f"{self.base_url}/{fid}", json=body)


def update_flow_json(self, flow_id: str, flow_json, *, strict: bool = False) -> dict:
    """Upload a new Flow JSON (dict, str, bytes or path to a .json file; max 10 MB)."""
    fid = validate_id(flow_id)
    content, form = upload_parts(flow_json)
    r = _graph(
        self, "POST", f"{self.base_url}/{fid}/assets",
        headers=form_headers(self.headers),
        data=form,
        files={"file": ("flow.json", content, "application/json")},
    )
    return check_strict(r, strict, fid)


def list_flows(
    self, limit: int | None = None, after: str | None = None, before: str | None = None
) -> dict:
    """List the flows of the WhatsApp Business Account."""
    waba = validate_id(_waba(self), "business_account_id")
    return _graph(
        self, "GET", f"{self.base_url}/{waba}/flows", params=list_params(limit, after, before)
    )


def get_flow(
    self,
    flow_id: str,
    fields=None,
    health_phone_number_id: str | None = None,
) -> dict:
    """Get a flow. Default fields: id,name,status,categories,validation_errors."""
    fid = validate_id(flow_id)
    params = {"fields": build_fields(fields, health_phone_number_id)}
    return _graph(self, "GET", f"{self.base_url}/{fid}", params=params)


def get_flow_preview(self, flow_id: str, invalidate: bool = False) -> dict:
    """Get the flow preview URL (``invalidate=True`` generates a fresh one)."""
    fid = validate_id(flow_id)
    flag = "true" if invalidate else "false"
    params = {"fields": f"preview.invalidate({flag})"}
    return _graph(self, "GET", f"{self.base_url}/{fid}", params=params)


def list_flow_assets(self, flow_id: str) -> dict:
    """List the assets (e.g. the FLOW_JSON) of a flow."""
    fid = validate_id(flow_id)
    return _graph(self, "GET", f"{self.base_url}/{fid}/assets")


def download_flow_json(self, flow_id: str) -> dict:
    """Download and parse the Flow JSON. The pre-signed URL is fetched WITHOUT
    the access token."""
    url = find_flow_json_asset(list_flow_assets(self, flow_id))
    r = sync_request(self, "GET", url, headers={})
    if r.status_code != 200:
        _log.info("Error downloading flow JSON (status=%s)", r.status_code)
        Handle(r.json())  # always raises
        raise AssertionError("unreachable")
    return parse_downloaded_json(r.content)


def publish_flow(self, flow_id: str) -> dict:
    """Publish a DRAFT flow (irreversible)."""
    fid = validate_id(flow_id)
    return _graph(self, "POST", f"{self.base_url}/{fid}/publish")


def deprecate_flow(self, flow_id: str) -> dict:
    """Deprecate a PUBLISHED flow."""
    fid = validate_id(flow_id)
    return _graph(self, "POST", f"{self.base_url}/{fid}/deprecate")


def delete_flow(self, flow_id: str) -> dict:
    """Delete a flow (DRAFT only)."""
    fid = validate_id(flow_id)
    return _graph(self, "DELETE", f"{self.base_url}/{fid}")


def migrate_flows(
    self, source_waba_id: str, source_flow_names: list[str] | None = None
) -> dict:
    """Migrate flows (max 100 names) from another WABA into this one."""
    waba = validate_id(_waba(self), "business_account_id")
    params = migrate_params(source_waba_id, source_flow_names)
    return _graph(self, "POST", f"{self.base_url}/{waba}/migrate_flows", params=params)


__all__ = [
    "create_flow", "update_flow_metadata", "update_flow_json", "list_flows", "get_flow",
    "get_flow_preview", "list_flow_assets", "download_flow_json", "publish_flow",
    "deprecate_flow", "delete_flow", "migrate_flows",
]
