"""Helpers shared by the sync and async media implementations."""

from __future__ import annotations

import mimetypes
import os
import re
from typing import Optional

from ._http import is_trusted_host

_EXT_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9.+-]{0,15}")


def guess_mime(path: str) -> str:
    return mimetypes.guess_type(path)[0] or "application/octet-stream"


def safe_extension(mime_type: Optional[str]) -> str:
    """Derive a filesystem-safe extension from a (possibly remote) MIME type.

    ``audio/ogg; codecs=opus`` -> ``ogg``. Never returns path separators.
    """
    base = (mime_type or "").split(";")[0].strip().lower()
    subtype = base.split("/", 1)[1] if "/" in base else ""
    if _EXT_RE.fullmatch(subtype):
        return subtype
    guessed = mimetypes.guess_extension(base) if base else None
    if guessed and _EXT_RE.fullmatch(guessed.lstrip(".")):
        return guessed.lstrip(".")
    return "bin"


def target_path(file_path: Optional[str], mime_type: Optional[str]) -> str:
    return f"{file_path or 'temp'}.{safe_extension(mime_type)}"


def require_trusted_url(url: str) -> None:
    """Refuse to send the access token to a non-Meta host."""
    if not is_trusted_host(url):
        raise ValueError(
            "Refusing to download media from an untrusted URL "
            "(expected an https URL on a Meta-owned host)"
        )


def validate_upload_path(media: str) -> str:
    path = os.path.realpath(media)
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Media file not found: {media}")
    return path
