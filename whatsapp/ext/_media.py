import logging
import os
from typing import Any

from .._http import sync_delete, sync_get, sync_post
from .._media_utils import (
    effective_mime,
    guess_mime,
    require_trusted_url,
    target_path,
    validate_upload_path,
)
from ..errors import Handle

_log = logging.getLogger("whatsapp")


def upload_media(self, media: str, sender=None) -> dict[Any, Any] | None:
    """
    Uploads a media to the cloud api and returns the id of the media

    Args:
        media[str]: Path of the media to be uploaded

    Example:
        >>> from whatsapp import WhatsApp
        >>> whatsapp = WhatsApp(token, phone_number_id)
        >>> whatsapp.upload_media("/path/to/media")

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
    headers = {k: v for k, v in self.headers.items() if k.lower() != "content-type"}
    _log.info(f"Uploading media {media}")
    with open(path, "rb") as fh:
        r = sync_post(
            self,
            f"{self.base_url}/{sender}/media",
            headers=headers,
            data={"messaging_product": "whatsapp", "type": mime},
            files={"file": (os.path.basename(path), fh, mime)},
        )
    if r.status_code == 200:
        _log.info(f"Media {media} uploaded")
        return r.json()
    _log.info(f"Error uploading media {media} (status={r.status_code})")
    return Handle(r.json())


def delete_media(
    self, media_id: str, *, phone_number_id: str | None = None
) -> dict[Any, Any] | None:
    """
    Deletes a media from the cloud api

    Args:
        media_id[str]: Id of the media to be deleted
        phone_number_id[str]: Optional. If given, the request is only processed
            when it matches the business phone number that owns the media.
    """
    _log.info(f"Deleting media {media_id}")
    kwargs = {"params": {"phone_number_id": phone_number_id}} if phone_number_id else {}
    r = sync_delete(self, f"{self.base_url}/{media_id}", **kwargs)
    if r.status_code == 200:
        _log.info(f"Media {media_id} deleted")
        return r.json()
    _log.info(f"Error deleting media {media_id} (status={r.status_code})")
    return Handle(r.json())


def get_media(self, media_id: str, phone_number_id: str | None = None) -> dict[str, Any]:
    """
    Query a media id and return the full response: ``id``, ``url``,
    ``mime_type``, ``sha256``, ``file_size`` (and ``messaging_product``).

    The ``url`` expires after 5 minutes. ``phone_number_id`` is optional; when
    given the request is only processed if it matches the owning phone number.

    REFERENCE: https://developers.facebook.com/docs/whatsapp/cloud-api/reference/media
    """
    _log.info(f"Querying media {media_id}")
    kwargs = {"params": {"phone_number_id": phone_number_id}} if phone_number_id else {}
    r = sync_get(self, f"{self.base_url}/{media_id}", **kwargs)
    if r.status_code == 200:
        return r.json()
    _log.info(f"Media not queried for {media_id} (status={r.status_code})")
    return Handle(r.json())


def query_media_url(
    self, media_id: str, *, phone_number_id: str | None = None
) -> str | None:
    """
    Query media url from media id obtained either by manually uploading media or received media

    Args:
        media_id[str]: Media id of the media
        phone_number_id[str]: Optional business phone number id check

    Returns:
        str: Media url (expires after 5 minutes). Use :meth:`get_media` for
        the mime type, sha256 and size too.

    Example:
        >>> from whatsapp import WhatsApp
        >>> whatsapp = WhatsApp(token, phone_number_id)
        >>> whatsapp.query_media_url("media_id")
    """
    return get_media(self, media_id, phone_number_id).get("url")


def download_media(
    self, media_url: str, mime_type: str, file_path: str = "temp"
) -> str | None:
    """
    Download media from a media url obtained from :meth:`query_media_url`.

    The access token is only sent to Meta-owned https hosts; any other URL
    raises ``ValueError`` so the token can never leak to a third party.

    Args:
        media_url[str]: Media url of the media
        mime_type[str]: Mime type of the media (used to pick a safe extension;
                        a more specific response ``Content-Type`` wins)
        file_path[str]: Path of the file to be downloaded to. Default is "temp"
                        Do not include the file extension. It will be added automatically.

    Returns:
        str: Path of the downloaded file

    Example:
        >>> whatsapp.download_media("media_url", "image/jpeg")
        >>> whatsapp.download_media("media_url", "video/mp4", "path/to/file")
    """
    require_trusted_url(media_url)
    r = sync_get(self, media_url)
    if r.status_code != 200:
        _log.error(f"Error downloading media (status={r.status_code})")
        return Handle(r.json())
    try:
        content_type = r.headers.get("Content-Type")
    except Exception:  # noqa: BLE001
        content_type = None
    if not isinstance(content_type, str):
        content_type = None
    save_file_here = target_path(file_path, effective_mime(mime_type, content_type))
    try:
        with open(save_file_here, "wb") as f:
            f.write(r.content)
    except OSError as exc:
        _log.error(f"Error downloading media to {save_file_here}: {exc}")
        return None
    _log.info(f"Media downloaded to {save_file_here}")
    return save_file_here
