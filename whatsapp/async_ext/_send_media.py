import logging

from .._http import async_post_json
from .._payloads_media import build_location, build_media
from ._helpers import messages_url

_log = logging.getLogger("whatsapp")


async def send_location(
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
    Sends a location message to a WhatsApp user

    Args:
        lat[str]: Latitude of the location
        long[str]: Longitude of the location
        name[str]: Optional name of the location (omitted when None)
        address[str]: Optional address of the location (omitted when None)
        recipient_id[str]: Phone number of the user with country code wihout + (or group id)
        recipient[str]: BSUID of the user, used instead of recipient_id (keyword-only)
        recipient_type[str]: "individual" (default) or "group" (keyword-only)

    Example:
        >>> from whatsapp import WhatsApp
        >>> whatsapp = WhatsApp(token, phone_number_id)
        >>> whatsapp.send_location("-23.564", "-46.654", "My Location", "Rua dois, 123", "5511999999999")
    """
    url = messages_url(self, sender)
    payload = build_location(lat, long, name, address, recipient_id, recipient, recipient_type)
    _log.info("Sending location")
    return await async_post_json(self, url, payload)


async def send_image(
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
    Sends an image message to a WhatsApp user

    There are two ways to send an image message to a user, either by passing the image id or by passing the image link.
    Image id is the id of the image uploaded to the cloud api.

    Args:
        image[str]: Image id or link of the image
        recipient_id[str]: Phone number of the user with country code wihout + (or group id)
        recipient[str]: BSUID of the user, used instead of recipient_id (keyword-only)
        recipient_type[str]: "individual" (default); "group" when recipient_id is a group id
        caption[str]: Optional caption (omitted if empty; max 1024 characters, else ValueError)
        link[bool]: Whether to send an image id or an image link, True sends ``image`` as a hosted URL (``link``), False as an uploaded media ``id``


    Example:
        >>> from whatsapp import WhatsApp
        >>> whatsapp = WhatsApp(token, phone_number_id)
        >>> whatsapp.send_image("https://i.imgur.com/Fh7XVYY.jpeg", "5511999999999")
    """
    url = messages_url(self, sender)
    payload = build_media("image", image, link, caption, recipient_id=recipient_id, recipient_type=recipient_type, recipient=recipient)
    _log.info("Sending image")
    return await async_post_json(self, url, payload)


async def send_sticker(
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
    Sends a sticker message to a WhatsApp user

    There are two ways to send a sticker message to a user, either by passing the sticker id or by passing the sticker link.
    Sticker id is the id of the sticker uploaded to the cloud api.

    Args:
        sticker[str]: Sticker id or link of the sticker
        recipient_id[str]: Phone number of the user with country code wihout + (or group id)
        recipient[str]: BSUID of the user, used instead of recipient_id (keyword-only)
        recipient_type[str]: "individual" (default); "group" when recipient_id is a group id
        link[bool]: Whether to send an sticker id or an sticker link, True sends ``sticker`` as a hosted URL (``link``), False as an uploaded media ``id``


    Example:
        >>> from whatsapp import WhatsApp
        >>> whatsapp = WhatsApp(token, phone_number_id)
        >>> whatsapp.send_sticker("170511049062862", "5511999999999", link=False)
    """
    url = messages_url(self, sender)
    payload = build_media("sticker", sticker, link, recipient_id=recipient_id, recipient_type=recipient_type, recipient=recipient)
    _log.info("Sending sticker")
    return await async_post_json(self, url, payload)


async def send_audio(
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
    Sends an audio or voice message to a WhatsApp user.

    Args:
        audio[str]: Audio id or link of the audio
        recipient_id[str]: Phone number of the user with country code wihout + (or group id)
        recipient[str]: BSUID of the user, used instead of recipient_id (keyword-only)
        recipient_type[str]: "individual" (default); "group" when recipient_id is a group id (keyword-only)
        link[bool]: True sends ``audio`` as a hosted URL (``link``), False as an uploaded media ``id``
        voice[bool]: When True, send as a WhatsApp voice message (Ogg/OPUS required)

    Example:
        >>> from whatsapp import WhatsApp
        >>> whatsapp = WhatsApp(token, phone_number_id)
        >>> whatsapp.send_audio("https://www.soundhelix.com/examples/mp3/SoundHelix-Song-1.mp3", "5511999999999")
    """
    url = messages_url(self, sender)
    payload = build_media("audio", audio, link, voice=voice, recipient_id=recipient_id, recipient=recipient, recipient_type=recipient_type)
    _log.info("Sending audio")
    return await async_post_json(self, url, payload)


async def send_video(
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
    """ "
    Sends a video message to a WhatsApp user
    Video messages can either be sent by passing the video id or by passing the video link.

    Args:
        video[str]: Video id or link of the video
        recipient_id[str]: Phone number of the user with country code wihout + (or group id)
        recipient[str]: BSUID of the user, used instead of recipient_id (keyword-only)
        recipient_type[str]: "individual" (default); "group" when recipient_id is a group id (keyword-only)
        caption[str]: Optional caption (omitted if empty; max 1024 characters, else ValueError)
        link[bool]: Whether to send a video id or a video link, True sends ``video`` as a hosted URL (``link``), False as an uploaded media ``id``

    example:
        >>> from whatsapp import WhatsApp
        >>> whatsapp = WhatsApp(token, phone_number_id)
        >>> whatsapp.send_video("https://www.w3schools.com/html/mov_bbb.mp4", "5511999999999")
    """
    url = messages_url(self, sender)
    payload = build_media("video", video, link, caption, recipient_id=recipient_id, recipient=recipient, recipient_type=recipient_type)
    _log.info("Sending video")
    return await async_post_json(self, url, payload)


async def send_document(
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
    Sends a document message to a WhatsApp user
    Document messages can either be sent by passing the document id or by passing the document link.

    Args:
        document[str]: Document id or link of the document
        recipient_id[str]: Phone number of the user with country code wihout + (or group id)
        recipient[str]: BSUID of the user, used instead of recipient_id (keyword-only)
        recipient_type[str]: "individual" (default); "group" when recipient_id is a group id (keyword-only)
        caption[str]: Optional caption (omitted if empty; max 1024 characters, else ValueError)
        link[bool]: True sends ``document`` as a hosted URL (``link``), False as an uploaded media ``id``
        filename[str]: Optional filename shown to the WhatsApp user

    Example:
        >>> from whatsapp import WhatsApp
        >>> whatsapp = WhatsApp(token, phone_number_id)
        >>> whatsapp.send_document("https://www.w3.org/WAI/ER/tests/xhtml/testfiles/resources/pdf/dummy.pdf", "5511999999999")
    """
    url = messages_url(self, sender)
    payload = build_media("document", document, link, caption, filename, recipient_id=recipient_id, recipient=recipient, recipient_type=recipient_type)
    _log.info("Sending document")
    return await async_post_json(self, url, payload)
