"""Helpers for resolving the Meta Graph API version used by WhatsApp Cloud API."""

from __future__ import annotations

import logging
import re
from collections.abc import Iterable
from html import unescape as html_unescape
from html.parser import HTMLParser

import requests

from .constants import DEFAULT_GRAPH_API_VERSION

CHANGELOG_URLS: tuple[str, ...] = (
    "https://developers.facebook.com/docs/graph-api/changelog/",
    "https://developers.facebook.com/docs/graph-api/changelog/versions/",
)

_VERSION_RE = re.compile(r"v\d+\.\d+")
_LATEST_LABEL = "the latest graph api version is"

logger = logging.getLogger("whatsapp")


def normalize_graph_api_version(version: str | float) -> str:
    """Normalize a Graph API version (``"v27.0"``, ``"27.0"``, ``27.0``) to ``vX.Y``."""
    if isinstance(version, bool) or not isinstance(version, (str, int, float)):
        raise ValueError(f"Invalid Graph API version: {version!r}")
    cleaned = str(version).strip()
    if not cleaned:
        raise ValueError("Graph API version must be a non-empty string")
    if cleaned.lower() == "latest":
        return "latest"
    if not cleaned.startswith("v"):
        cleaned = f"v{cleaned}"
    if not _VERSION_RE.fullmatch(cleaned):
        raise ValueError(f"Invalid Graph API version: {version!r}")
    return cleaned


def _version_sort_key(version: str) -> tuple[int, int]:
    major, minor = version[1:].split(".")
    return int(major), int(minor)


class _TableRowParser(HTMLParser):
    """Collect table rows as lists of cell text."""

    def __init__(self) -> None:
        super().__init__()
        self.rows: list[list[str]] = []
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def _close_cell(self) -> None:
        if self._cell is not None and self._row is not None:
            self._row.append("".join(self._cell).strip())
        self._cell = None

    def _close_row(self) -> None:
        self._close_cell()
        if self._row is not None:
            self.rows.append(self._row)
        self._row = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._close_row()
            self._row = []
        elif tag in ("td", "th"):
            self._close_cell()
            if self._row is None:
                self._row = []
            self._cell = []

    def handle_endtag(self, tag):
        if tag == "tr":
            self._close_row()
        elif tag in ("td", "th"):
            self._close_cell()

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)

    def close(self) -> None:
        super().close()
        self._close_row()


def _extract_latest_from_tables(html: str) -> str | None:
    parser = _TableRowParser()
    parser.feed(html)
    parser.close()
    for cells in parser.rows:
        if not cells:
            continue
        joined = " ".join(cells).lower()
        if _LATEST_LABEL in joined:
            for cell in cells:
                match = _VERSION_RE.search(cell)
                if match:
                    return match.group(0)
    return None


_LATEST_TEXT_RE = re.compile(
    r"the\s+latest\s+graph\s+api\s+version\s+is\s*:?\s*v?(\d+\.\d+)", re.IGNORECASE
)
_TAG_RE = re.compile(r"<[^>]+>")


def _extract_latest_from_text(html: str) -> str | None:
    """Parse e.g. ``The latest Graph API version is: v27.0`` from page text."""
    text = html_unescape(_TAG_RE.sub(" ", html))
    match = _LATEST_TEXT_RE.search(text)
    return f"v{match.group(1)}" if match else None


def _extract_versions(text: str) -> list[str]:
    return sorted(set(_VERSION_RE.findall(text)), key=_version_sort_key, reverse=True)


def _fetch_latest_from_url(url: str, timeout: float) -> str | None:
    response = requests.get(
        url,
        timeout=timeout,
        headers={"User-Agent": "whatsapp-python/graph-api-version-check"},
    )
    response.raise_for_status()
    labeled = _extract_latest_from_text(response.text) or _extract_latest_from_tables(
        response.text
    )
    if labeled:
        return labeled
    versions = _extract_versions(response.text)
    return versions[0] if versions else None


def resolve_graph_api_version(
    version: str = "latest",
    *,
    timeout: float = 10.0,
    urls: Iterable[str] | None = None,
) -> str:
    """
    Resolve the Graph API version to use for Cloud API requests.

    ``version="latest"`` scrapes Meta's public changelog pages and falls back to
    :data:`DEFAULT_GRAPH_API_VERSION` when discovery fails.
    """
    normalized = normalize_graph_api_version(version)
    if normalized != "latest":
        return normalized

    errors: list[str] = []
    for url in tuple(urls) if urls is not None else CHANGELOG_URLS:
        try:
            discovered = _fetch_latest_from_url(url, timeout=timeout)
        except Exception as exc:  # noqa: BLE001 - discovery must never break init
            errors.append(f"{url}: {exc}")
            continue
        if discovered:
            return discovered
        errors.append(f"{url}: no version found")

    if errors:
        logger.warning(
            "Unable to discover the latest Graph API version (%s); "
            "falling back to %s",
            "; ".join(errors),
            DEFAULT_GRAPH_API_VERSION,
        )
    return DEFAULT_GRAPH_API_VERSION
