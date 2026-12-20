import logging
import os
from typing import Any

import aiohttp

from .._http import async_session
from .._media_utils import (
    effective_mime,
    guess_mime,
    require_trusted_url,
    target_path,
    validate_upload_path,
)
from ..errors import Handle

_log = logging.getLogger("whatsapp")


async def upload_media(self, media: str, sender=None) -> dict[str, Any] | None:
    """
    Uploads a media to the cloud api and returns the id of the media

    Args:
        media[str]: Path of the media to be uploaded

    REFERENCE: https://developers.facebook.com/docs/whatsapp/cloud-api/reference/media#
    """
    try:
        sender = dict(self.l)[sender]
    except Exception:
        sender = self.phone_number_id
    if sender is None:
        sender = self.phone_number_id

    path = validate_upload_path(media)
    mime = guess_mime(path)
    _log.info(f"Uploading media {media}")

    form = aiohttp.FormData()
    form.add_field("messaging_product", "whatsapp")
    form.add_field("type", mime)
    with open(path, "rb") as fh:
        file_bytes = fh.read()
    form.add_field(
        "file", file_bytes, filename=os.path.basename(path), content_type=mime
    )

    headers = {k: v for k, v in self.headers.items() if k.lower() != "content-type"}
    async with async_session(self) as session:
        async with session.post(
            f"{self.base_url}/{sender}/media", headers=headers, data=form
        ) as r:
            payload = await r.json()
            if r.status == 200:
                _log.info(f"Media {media} uploaded")
                return payload
            _log.info(f"Error uploading media {media} (status={r.status})")
            return Handle(payload)


async def delete_media(self, media_id: str, *, phone_number_id: str | None = None) -> dict:
    """Deletes a media from the cloud api (optional ``phone_number_id`` check)."""
    _log.info(f"Deleting media {media_id}")
    kwargs = {"params": {"phone_number_id": phone_number_id}} if phone_number_id else {}
    async with async_session(self) as session:
        async with session.delete(
            f"{self.base_url}/{media_id}", headers=self.headers, **kwargs
        ) as r:
            if r.status == 200:
                _log.info(f"Media {media_id} deleted")
                return await r.json()
            _log.info(f"Error deleting media {media_id} (status={r.status})")
            return Handle(await r.json())


async def get_media(self, media_id: str, phone_number_id: str | None = None) -> dict:
    """Query a media id: returns ``id``, ``url``, ``mime_type``, ``sha256``, ``file_size``."""
    _log.info(f"Querying media {media_id}")
    kwargs = {"params": {"phone_number_id": phone_number_id}} if phone_number_id else {}
    async with async_session(self) as session:
        async with session.get(
            f"{self.base_url}/{media_id}", headers=self.headers, **kwargs
        ) as r:
            if r.status == 200:
                return await r.json()
            _log.info(f"Error querying media {media_id} (status={r.status})")
            return Handle(await r.json())


async def query_media_url(self, media_id: str, *, phone_number_id: str | None = None):
    """Query the (temporary, 5 minutes) download url for a media id."""
    return (await get_media(self, media_id, phone_number_id)).get("url")


async def download_media(
    self, media_url: str, mime_type: str, file_path: str = "temp"
) -> str | None:
    """
    Download media from a media url obtained from :meth:`query_media_url`.

    The access token is only sent to Meta-owned https hosts; any other URL
    raises ``ValueError``. A more specific response ``Content-Type`` wins over
    ``mime_type`` for the file extension. Returns the path of the downloaded
    file, or ``None`` if it could not be written.
    """
    require_trusted_url(media_url)
    _log.info("Downloading media")
    async with async_session(self) as session:
        async with session.get(media_url, headers=self.headers) as r:
            if r.status == 200:
                content_type = r.headers.get("Content-Type")
                if not isinstance(content_type, str):
                    content_type = None
                save_file_here = target_path(
                    file_path, effective_mime(mime_type, content_type)
                )
                try:
                    with open(save_file_here, "wb") as f:
                        f.write(await r.read())
                except OSError as exc:
                    _log.error(f"Error downloading media to {save_file_here}: {exc}")
                    return None
                return save_file_here
            _log.info(f"Error downloading media (status={r.status})")
            return Handle(await r.json())
