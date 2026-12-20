import logging
from collections.abc import Mapping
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
    self,
    button: dict[Any, Any],
    recipient_id: str = "",
    sender=None,
    *,
    recipient: str | None = None,
    recipient_type: str = "individual",
) -> dict[Any, Any]:
    """
    Sends an interactive list message to a WhatsApp user

    Args:
        button[dict]: A dictionary containing the list data. Limits (Meta docs): action.button label 20
            characters, up to 10 sections / 10 rows in total, row title 24, row description 72,
            row id 200, section title 24, header 60, body 4096, footer 60
        recipient_id[str]: Phone number of the user with country code wihout +
        recipient[str]: Optional BSUID, used when recipient_id is empty
        recipient_type[str]: "individual" (default) or "group"

    check https://github.com/Neurotech-HQ/whatsapp#sending-interactive-reply-buttons for an example.
    """
    payload = P.build_button(
        button, recipient_id, recipient=recipient, recipient_type=recipient_type
    )
    payload["interactive"] = self.create_button(button)
    _log.info("Sending buttons")
    return await async_post_json(self, messages_url(self, sender), payload)


async def send_reply_button(
    self,
    button: dict[Any, Any],
    recipient_id: str = "",
    sender=None,
    *,
    recipient: str | None = None,
    recipient_type: str = "individual",
) -> dict[Any, Any]:
    """
    Sends an interactive reply buttons[menu] message to a WhatsApp user

    Args:
        button[dict]: A dictionary containing the button data
        recipient_id[str]: Phone number of the user with country code wihout +
        recipient[str]: Optional BSUID, used when recipient_id is empty
        recipient_type[str]: "individual" (default) or "group"

    Note:
        1 to 3 buttons are required (title max 20 characters, titles and ids unique);
        otherwise ValueError is raised before any request.
    """
    payload = P.build_reply_button(
        button, recipient_id, recipient=recipient, recipient_type=recipient_type
    )
    return await async_post_json(self, messages_url(self, sender), payload)


async def send_cta_url(
    self,
    body: str,
    display_text: str,
    url: str,
    recipient_id: str = "",
    header: str | Mapping[str, Any] | None = None,
    footer: str | Mapping[str, Any] | None = None,
    sender=None,
    *,
    recipient: str | None = None,
    recipient_type: str = "individual",
) -> dict[Any, Any]:
    """
    Sends an interactive Call-to-Action URL button message.

    ``recipient_id`` may be empty when ``recipient`` (BSUID) is given. ``header`` may be a
    string (text header) or a mapping passed through untouched, e.g.
    ``{"type": "image", "image": {"link": "https://example.com/a.png"}}``
    (documented header types: text, image, video, document).

    REFERENCE: https://developers.facebook.com/docs/whatsapp/cloud-api/messages/interactive-cta-url-messages
    """
    payload = P.build_cta_url(body, display_text, url, recipient_id, header, footer,
        recipient=recipient, recipient_type=recipient_type,
    )
    _log.info("Sending CTA URL")
    return await async_post_json(self, messages_url(self, sender), payload)


async def send_location_request(
    self,
    body: str,
    recipient_id: str = "",
    sender=None,
    *,
    recipient: str | None = None,
    recipient_type: str = "individual",
) -> dict[Any, Any]:
    """
    Sends a location request message that prompts the user to share their location.

    REFERENCE: https://developers.facebook.com/docs/whatsapp/cloud-api/guides/send-messages/location-request-messages
    """
    payload = P.build_location_request(
        body, recipient_id, recipient=recipient, recipient_type=recipient_type
    )
    _log.info("Sending location request")
    return await async_post_json(self, messages_url(self, sender), payload)
