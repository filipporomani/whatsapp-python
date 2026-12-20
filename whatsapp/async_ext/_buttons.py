import logging
from typing import Any

from .. import _payloads_interactive as P
from .._http import async_post_json
from ._helpers import messages_url

_log = logging.getLogger("whatsapp")


def create_button(self, button: dict[Any, Any]) -> dict[Any, Any]:
    """
    Method to create a button object to be used in the send_message method.

    This is method is designed to only be used internally by the send_button method.

    Args:
            button[dict]: A dictionary containing the button data
    """
    return P.build_button_message(button)


async def send_button(
    self, button: dict[Any, Any], recipient_id: str, sender=None
) -> dict[Any, Any]:
    """
    Sends an interactive buttons message to a WhatsApp user

    Args:
        button[dict]: A dictionary containing the button data(rows-title may not exceed 20 characters)
        recipient_id[str]: Phone number of the user with country code wihout +

    check https://github.com/Neurotech-HQ/whatsapp#sending-interactive-reply-buttons for an example.
    """
    payload = {
        "messaging_product": "whatsapp",
        "to": recipient_id,
        "type": "interactive",
        "interactive": self.create_button(button),
    }
    _log.info("Sending buttons")
    return await async_post_json(self, messages_url(self, sender), payload)


async def send_reply_button(
    self, button: dict[Any, Any], recipient_id: str, sender=None
) -> dict[Any, Any]:
    """
    Sends an interactive reply buttons[menu] message to a WhatsApp user

    Args:
        button[dict]: A dictionary containing the button data
        recipient_id[str]: Phone number of the user with country code wihout +

    Note:
        The maximum number of buttons is 3, more than 3 buttons will rise an error.
    """
    payload = P.build_reply_button(button, recipient_id)
    return await async_post_json(self, messages_url(self, sender), payload)


async def send_cta_url(
    self,
    body: str,
    display_text: str,
    url: str,
    recipient_id: str,
    header: str | None = None,
    footer: str | None = None,
    sender=None,
) -> dict[Any, Any]:
    """
    Sends an interactive Call-to-Action URL button message.

    REFERENCE: https://developers.facebook.com/docs/whatsapp/cloud-api/messages/interactive-cta-url-messages
    """
    payload = P.build_cta_url(body, display_text, url, recipient_id, header, footer)
    _log.info("Sending CTA URL")
    return await async_post_json(self, messages_url(self, sender), payload)


async def send_location_request(
    self, body: str, recipient_id: str, sender=None
) -> dict[Any, Any]:
    """
    Sends a location request message that prompts the user to share their location.

    REFERENCE: https://developers.facebook.com/docs/whatsapp/cloud-api/guides/send-messages/location-request-messages
    """
    payload = P.build_location_request(body, recipient_id)
    _log.info("Sending location request")
    return await async_post_json(self, messages_url(self, sender), payload)
