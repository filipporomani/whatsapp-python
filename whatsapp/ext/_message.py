import logging
import requests
from ..errors import Handle
from .._http import sync_post, sync_get, sync_delete

_log = logging.getLogger("whatsapp")


def send_template(
    self,
    template: str,
    recipient_id: str,
    components: str = None,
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
    try:
        sender = dict(self.l)[sender]

    except Exception:
        sender = self.phone_number_id

    if sender == None:
        sender = self.phone_number_id

    url = f"https://graph.facebook.com/{self.LATEST}/{sender}/messages"
    template_payload = {
        "name": template,
        "language": {"code": lang},
    }
    if components is not None:
        template_payload["components"] = components
    data = {
        "messaging_product": "whatsapp",
        "to": recipient_id,
        "type": "template",
        "template": template_payload,
    }
    _log.info(f"Sending template to {recipient_id}")
    r = sync_post(self, url, json=data)
    if r.status_code == 200:
        _log.info(f"Template sent to {recipient_id}")
        return r.json()
    _log.info(f"Template not sent to {recipient_id}")
    _log.info(f"Status code: {r.status_code}")
    _log.error("Request failed (status=%s)", r.status_code)
    return Handle(r.json())
