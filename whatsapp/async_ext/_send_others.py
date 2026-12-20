import logging
from typing import Any

from .._http import async_post_json
from .._payloads_media import build_contacts, build_custom_json
from ._helpers import messages_url

_log = logging.getLogger("whatsapp")


async def send_custom_json(
    self,
    data: dict,
    recipient_id: str = "",
    sender=None,
    *,
    recipient: str | None = None,
) -> dict:
    """
    Sends a custom json to a WhatsApp user. This can be used to send custom objects to the message endpoint.

    Args:
        data[dict]: Dictionary that should be send
        recipient_id[str]: Phone number of the user with country code wihout +
        recipient[str]: BSUID (keyword-only); used as ``recipient`` when data has neither ``to`` nor ``recipient``
        ``messaging_product`` defaults to "whatsapp"; the caller's dict is never mutated.
    Example:
        >>> from whatsapp import WhatsApp
        >>> whatsapp = WhatsApp(token, phone_number_id)
        >>> whatsapp.send_custom_json({
                "messaging_product": "whatsapp",
                "type": "audio",
                "audio": {"id": audio}}, "5511999999999")
    """
    url = messages_url(self, sender)
    payload = build_custom_json(data, recipient_id, recipient)
    _log.info("Sending custom json")
    return await async_post_json(self, url, payload)


async def send_contacts(
    self,
    contacts: list[dict[Any, Any]],
    recipient_id: str = "",
    sender=None,
    *,
    recipient: str | None = None,
    recipient_type: str = "individual",
) -> dict:
    """send_contacts

    Send a list of contacts to a user

    Args:
        contacts(List[Dict[Any, Any]]): List of contacts to send
        recipient_id(str): Phone number of the user with country code wihout +
        recipient(str): BSUID of the user, used instead of recipient_id (keyword-only)
        recipient_type(str): "individual" (default) or "group" (keyword-only)

    Example:
        >>> from whatsapp import WhatsApp
        >>> whatsapp = WhatsApp(token, phone_number_id)
        >>> contacts = [{
            "addresses": [{
                "street": "STREET",
                "city": "CITY",
                "state": "STATE",
                "zip": "ZIP",
                "country": "COUNTRY",
                "country_code": "COUNTRY_CODE",
                "type": "HOME"
                },
            ....
            }
        ]

    REFERENCE: https://developers.facebook.com/docs/whatsapp/cloud-api/reference/messages#contacts-object
    """
    url = messages_url(self, sender)
    payload = build_contacts(contacts, recipient_id, recipient, recipient_type)
    _log.info("Sending contacts")
    return await async_post_json(self, url, payload)
