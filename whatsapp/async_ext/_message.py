import logging

from .._http import async_post_json
from .._payloads_media import build_template
from ._helpers import messages_url

_log = logging.getLogger("whatsapp")


async def send_template(
    self,
    template: str,
    recipient_id: str = "",
    components: list | None = None,
    lang: str = "en_US",
    sender=None,
    *,
    recipient: str | None = None,
    policy: str | None = None,
    recipient_type: str = "individual",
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
        lang[str]: Language code of the template; it MUST match a language the template exists in (default en_US), else Meta rejects it
        components[list]: List of components to be sent to the user
        recipient[str]: BSUID instead of recipient_id (keyword-only). Authentication templates must be sent to a phone number: with a BSUID Meta returns error 131062
        policy[str]: Optional language policy, e.g. "deterministic" (keyword-only); adds language.policy
        recipient_type[str]: "individual" (default) or "group" (keyword-only)
    Example:
        >>> from whatsapp import WhatsApp
        >>> whatsapp = WhatsApp(token, phone_number_id)
        >>> whatsapp.send_template("hello_world", "5511999999999", lang="en_US"))
    """
    url = messages_url(self, sender)
    payload = build_template(template, recipient_id, components, lang, recipient, policy, recipient_type)
    _log.info("Sending template")
    return await async_post_json(self, url, payload)
