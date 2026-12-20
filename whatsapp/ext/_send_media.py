import logging

from .._http import sync_post_json
from .._payloads_media import build_location, build_media
from ._helpers import messages_url

_log = logging.getLogger("whatsapp")


def send_location(
    self, lat: str,
    long: str,
    name: str | None = None,
    address: str | None = None,
    recipient_id: str = "",
    sender=None,
    *,
    recipient: str | None = None,
    recipient_type: str = "individual",
) -> dict:
    """
    Send a location pin.

    Args:
        lat: Latitude, as text.
        long: Longitude, as text.
        name: Optional label for the place; left out of the request when ``None``.
        address: Optional street address; left out of the request when ``None``.
        recipient_id: Destination phone number (country code, no "+"), or a group id.
        recipient: BSUID of a username user; replaces ``recipient_id`` when given.
        recipient_type: ``"individual"`` (default) or ``"group"``.
        sender: Optional key of a configured phone number to send from.

    Example:
        >>> wa = WhatsApp(token="...", phone_number_id={"main": "123456789"})
        >>> wa.send_location("-23.564", "-46.654", "Office", "Rua Dois, 123", "5511999999999")
    """
    url = messages_url(self, sender)
    payload = build_location(lat, long, name, address, recipient_id, recipient, recipient_type)
    _log.info("Sending location")
    return sync_post_json(self, url, payload)


def send_image(
    self,
    image: str,
    recipient_id: str = "",
    recipient_type: str = "individual",
    caption: str | None = None,
    link: bool = True,
    sender=None,
    *,
    recipient: str | None = None,
) -> dict:
    """
    Send an image, either from a public URL or from previously uploaded media.

    Args:
        image: URL or media id of the image.
        recipient_id: Destination phone number (country code, no "+"), or a group id.
        recipient: BSUID of a username user; replaces ``recipient_id`` when given.
        recipient_type: ``"individual"`` (default) or ``"group"``.
        sender: Optional key of a configured phone number to send from.
        caption: Optional text shown with the media (up to 1024 characters, otherwise ``ValueError``); omitted when empty.
        link: ``True`` (default) treats ``image`` as a public URL; ``False`` treats it as the id of media already uploaded to Meta.

    Example:
        >>> wa = WhatsApp(token="...", phone_number_id={"main": "123456789"})
        >>> wa.send_image("https://example.com/photo.jpg", "5511999999999")
    """
    url = messages_url(self, sender)
    payload = build_media("image", image, link, caption, recipient_id=recipient_id, recipient_type=recipient_type, recipient=recipient)
    _log.info("Sending image")
    return sync_post_json(self, url, payload)


def send_sticker(
    self,
    sticker: str,
    recipient_id: str = "",
    recipient_type: str = "individual",
    link: bool = True,
    sender=None,
    *,
    recipient: str | None = None,
) -> dict:
    """
    Send a sticker, either from a public URL or from previously uploaded media.

    Args:
        sticker: URL or media id of the sticker (WebP).
        recipient_id: Destination phone number (country code, no "+"), or a group id.
        recipient: BSUID of a username user; replaces ``recipient_id`` when given.
        recipient_type: ``"individual"`` (default) or ``"group"``.
        sender: Optional key of a configured phone number to send from.
        link: ``True`` (default) treats ``sticker`` as a public URL; ``False`` treats it as the id of media already uploaded to Meta.

    Example:
        >>> wa = WhatsApp(token="...", phone_number_id={"main": "123456789"})
        >>> wa.send_sticker("170511049062862", "5511999999999", link=False)
    """
    url = messages_url(self, sender)
    payload = build_media("sticker", sticker, link, recipient_id=recipient_id, recipient_type=recipient_type, recipient=recipient)
    _log.info("Sending sticker")
    return sync_post_json(self, url, payload)


def send_audio(
    self,
    audio: str,
    recipient_id: str = "",
    link: bool = True,
    sender=None,
    voice: bool = False,
    *,
    recipient: str | None = None,
    recipient_type: str = "individual",
) -> dict:
    """
    Send an audio file or a voice note.

    Args:
        audio: URL or media id of the audio.
        recipient_id: Destination phone number (country code, no "+"), or a group id.
        recipient: BSUID of a username user; replaces ``recipient_id`` when given.
        recipient_type: ``"individual"`` (default) or ``"group"``.
        sender: Optional key of a configured phone number to send from.
        link: ``True`` (default) treats ``audio`` as a public URL; ``False`` treats it as the id of media already uploaded to Meta.
        voice: Send as a voice message instead of a plain audio file (requires Ogg/Opus).

    Example:
        >>> wa = WhatsApp(token="...", phone_number_id={"main": "123456789"})
        >>> wa.send_audio("https://example.com/clip.mp3", "5511999999999")
    """
    url = messages_url(self, sender)
    payload = build_media("audio", audio, link, voice=voice, recipient_id=recipient_id, recipient=recipient, recipient_type=recipient_type)
    _log.info("Sending audio")
    return sync_post_json(self, url, payload)


def send_video(
    self,
    video: str,
    recipient_id: str = "",
    caption: str | None = None,
    link: bool = True,
    sender=None,
    *,
    recipient: str | None = None,
    recipient_type: str = "individual",
) -> dict:
    """
    Send a video, either from a public URL or from previously uploaded media.

    Args:
        video: URL or media id of the video.
        recipient_id: Destination phone number (country code, no "+"), or a group id.
        recipient: BSUID of a username user; replaces ``recipient_id`` when given.
        recipient_type: ``"individual"`` (default) or ``"group"``.
        sender: Optional key of a configured phone number to send from.
        caption: Optional text shown with the media (up to 1024 characters, otherwise ``ValueError``); omitted when empty.
        link: ``True`` (default) treats ``video`` as a public URL; ``False`` treats it as the id of media already uploaded to Meta.

    Example:
        >>> wa = WhatsApp(token="...", phone_number_id={"main": "123456789"})
        >>> wa.send_video("https://example.com/movie.mp4", "5511999999999")
    """
    url = messages_url(self, sender)
    payload = build_media("video", video, link, caption, recipient_id=recipient_id, recipient=recipient, recipient_type=recipient_type)
    _log.info("Sending video")
    return sync_post_json(self, url, payload)


def send_document(
    self,
    document: str,
    recipient_id: str = "",
    caption: str | None = None,
    link: bool = True,
    sender=None,
    filename: str | None = None,
    *,
    recipient: str | None = None,
    recipient_type: str = "individual",
) -> dict:
    """
    Send a document, either from a public URL or from previously uploaded media.

    Args:
        document: URL or media id of the file.
        recipient_id: Destination phone number (country code, no "+"), or a group id.
        recipient: BSUID of a username user; replaces ``recipient_id`` when given.
        recipient_type: ``"individual"`` (default) or ``"group"``.
        sender: Optional key of a configured phone number to send from.
        caption: Optional text shown with the media (up to 1024 characters, otherwise ``ValueError``); omitted when empty.
        link: ``True`` (default) treats ``document`` as a public URL; ``False`` treats it as the id of media already uploaded to Meta.
        filename: Optional file name displayed to the recipient.

    Example:
        >>> wa = WhatsApp(token="...", phone_number_id={"main": "123456789"})
        >>> wa.send_document("https://example.com/report.pdf", "5511999999999")
    """
    url = messages_url(self, sender)
    payload = build_media("document", document, link, caption, filename, recipient_id=recipient_id, recipient=recipient, recipient_type=recipient_type)
    _log.info("Sending document")
    return sync_post_json(self, url, payload)
