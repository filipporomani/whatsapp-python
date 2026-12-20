import logging

from .._http import async_post_json
from .._payloads_media import build_template
from ._helpers import messages_url

_log = logging.getLogger("whatsapp")


async def send_template(
    self,
    template: str,
    recipient_id: str,
    components: str | None = None,
    lang: str = "en_US",
    sender=None,
) -> dict:
    """
    Sends a template message to a WhatsApp user, Template messages can either be;
        1. Text template
        2. Media based template
        3. Interactive template
    You can customize the template message by passing a dictionary of components.
    You can find the available components in the documentation.
    https://developers.facebook.com/docs/whatsapp/cloud-api/guides/send-message-templates
    Args:
        template[str]: Template name to be sent to the user
        recipient_id[str]: Phone number of the user with country code wihout +
        lang[str]: Language of the template message
        components[list]: List of components to be sent to the user  # \
    Example:
        >>> from whatsapp import WhatsApp
        >>> whatsapp = WhatsApp(token, phone_number_id)
        >>> whatsapp.send_template("hello_world", "5511999999999", lang="en_US"))
    """
    url = messages_url(self, sender)
    payload = build_template(template, recipient_id, components, lang)
    _log.info("Sending template")
    return await async_post_json(self, url, payload)
