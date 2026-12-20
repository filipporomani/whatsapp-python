"""Helpers shared by the sync and async media implementations."""

from __future__ import annotations

import mimetypes
import os
import re

from ._http import is_trusted_host

_EXT_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9.+-]{0,15}")


# Supported media types: https://developers.facebook.com/docs/whatsapp/cloud-api/reference/media
# (section "Supported media types").
MIME_BY_EXTENSION: dict[str, str] = {
    "aac": "audio/aac",
    "amr": "audio/amr",
    "mp3": "audio/mpeg",
    "m4a": "audio/mp4",
    "ogg": "audio/ogg",
    "opus": "audio/ogg",
    "mp4": "video/mp4",
    "3gp": "video/3gpp",
    "3gpp": "video/3gpp",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
    "pdf": "application/pdf",
    "doc": "application/msword",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xls": "application/vnd.ms-excel",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "ppt": "application/vnd.ms-powerpoint",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "txt": "text/plain",
}

# MIME type -> preferred file extension (inverse of the table above, plus a few
# common aliases that ``mimetypes`` would map to odd extensions).
EXTENSION_BY_MIME: dict[str, str] = {
    "audio/aac": "aac",
    "audio/amr": "amr",
    "audio/mpeg": "mp3",
    "audio/mp4": "m4a",
    "audio/ogg": "ogg",
    "video/mp4": "mp4",
    "video/3gpp": "3gp",
    "audio/3gpp": "3gp",
    "image/jpeg": "jpeg",
    "image/png": "png",
    "image/webp": "webp",
    "application/pdf": "pdf",
    "application/msword": "doc",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
    "application/vnd.ms-excel": "xls",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "xlsx",
    "application/vnd.ms-powerpoint": "ppt",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation": "pptx",
    "text/plain": "txt",
}


def guess_mime(path: str) -> str:
    """MIME type for ``path``: WhatsApp's table first, then ``mimetypes``."""
    ext = os.path.splitext(path)[1].lstrip(".").lower()
    if ext in MIME_BY_EXTENSION:
        return MIME_BY_EXTENSION[ext]
    return mimetypes.guess_type(path)[0] or "application/octet-stream"


def safe_extension(mime_type: str | None) -> str:
    """Derive a filesystem-safe extension from a (possibly remote) MIME type.

    ``audio/ogg; codecs=opus`` -> ``ogg``, ``text/plain`` -> ``txt``.
    Never returns path separators.
    """
    base = (mime_type or "").split(";")[0].strip().lower()
    if base in EXTENSION_BY_MIME:
        return EXTENSION_BY_MIME[base]
    guessed = mimetypes.guess_extension(base) if base else None
    if guessed and _EXT_RE.fullmatch(guessed.lstrip(".")):
        return guessed.lstrip(".")
    subtype = base.split("/", 1)[1] if "/" in base else ""
    if _EXT_RE.fullmatch(subtype):
        return subtype
    return "bin"


def effective_mime(declared: str | None, content_type: str | None) -> str | None:
    """Prefer the response ``Content-Type`` when it is more specific."""
    ct = (content_type or "").split(";")[0].strip().lower()
    if not ct or ct in ("application/octet-stream", "binary/octet-stream") or "/" not in ct:
        return declared
    if ct in ("application/json", "text/html"):
        return declared
    return ct


def target_path(file_path: str | None, mime_type: str | None) -> str:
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
