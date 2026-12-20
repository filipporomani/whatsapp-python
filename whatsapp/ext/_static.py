from typing import Any


def _value(data: Any) -> dict:
    try:
        v = data["entry"][0]["changes"][0]["value"]
    except (KeyError, IndexError, TypeError):
        return {}
    return v if isinstance(v, dict) else {}


def _msg(data: Any) -> dict:
    try:
        m = _value(data)["messages"][0]
    except (KeyError, IndexError, TypeError):
        return {}
    return m if isinstance(m, dict) else {}


def _contact(data: Any) -> dict:
    try:
        c = _value(data)["contacts"][0]
    except (KeyError, IndexError, TypeError):
        return {}
    return c if isinstance(c, dict) else {}


@staticmethod
def is_message(data: dict[Any, Any]) -> bool:
    """is_message checks if the data received from the webhook is a message.

    Args:
        data (Dict[Any, Any]): The data received from the webhook

    Returns:
        bool: True if the data is a message, False otherwise
    """
    try:
        value = data["entry"][0]["changes"][0]["value"]
    except (KeyError, IndexError, TypeError):
        return False
    return isinstance(value, dict) and "messages" in value


@staticmethod
def get_mobile(data: dict[Any, Any]) -> str | None:
    """
    Extracts the mobile number of the sender from the data received from the webhook.

    Args:
        data[dict]: The data received from the webhook
    Returns:
        str: The mobile number of the sender

    Example:
        >>> from whatsapp import WhatsApp
        >>> whatsapp = WhatsApp(token, phone_number_id)
        >>> mobile = whatsapp.get_mobile(data)
    """
    return _contact(data).get("wa_id")


@staticmethod
def get_name(data: dict[Any, Any]) -> str | None:
    """
    Extracts the name of the sender from the data received from the webhook.

    Args:
        data[dict]: The data received from the webhook
    Returns:
        str: The name of the sender
    Example:
        >>> from whatsapp import WhatsApp
        >>> whatsapp = WhatsApp(token, phone_number_id)
        >>> mobile = whatsapp.get_name(data)
    """
    profile = _contact(data).get("profile")
    return profile.get("name") if isinstance(profile, dict) else None


@staticmethod
def get_message(data: dict[Any, Any]) -> str | None:
    """
    Extracts the text message of the sender from the data received from the webhook.

    Args:
        data[dict]: The data received from the webhook
    Returns:
        str: The text message received from the sender
    Example:
        >>> from whatsapp import WhatsApp
        >>> whatsapp = WhatsApp(token, phone_number_id)
        >>> message = message.get_message(data)
    """
    text = _msg(data).get("text")
    return text.get("body") if isinstance(text, dict) else None


@staticmethod
def get_message_id(data: dict[Any, Any]) -> str | None:
    """
    Extracts the message id of the sender from the data received from the webhook.

    Args:
        data[dict]: The data received from the webhook
    Returns:
        str: The message id of the sender
    Example:
        >>> from whatsapp import WhatsApp
        >>> whatsapp = WhatsApp(token, phone_number_id)
        >>> message_id = whatsapp.get_message_id(data)
    """
    return _msg(data).get("id")


@staticmethod
def get_message_timestamp(data: dict[Any, Any]) -> str | None:
    """ "
    Extracts the timestamp of the message from the data received from the webhook.

    Args:
        data[dict]: The data received from the webhook
    Returns:
        str: The timestamp of the message
    Example:
        >>> from whatsapp import WhatsApp
        >>> whatsapp = WhatsApp(token, phone_number_id)
        >>> whatsapp.get_message_timestamp(data)
    """
    return _msg(data).get("timestamp")


@staticmethod
def get_interactive_response(data: dict[Any, Any]) -> dict | None:
    """
        Extracts the response of the interactive message from the data received from the webhook.

        Args:
        data[dict]: The data received from the webhook
    Returns:
        dict: The response of the interactive message

    Example:
        >>> from whatsapp import WhatsApp
        >>> whatsapp = WhatsApp(token, phone_number_id)
        >>> response = whatsapp.get_interactive_response(data)
        >>> interactive_type = response.get("type")
        >>> message_id = response[interactive_type]["id"]
        >>> message_text = response[interactive_type]["title"]
    """
    return _msg(data).get("interactive")


@staticmethod
def get_location(data: dict[Any, Any]) -> dict | None:
    """
    Extracts the location of the sender from the data received from the webhook.

    Args:
        data[dict]: The data received from the webhook

    Returns:
        dict: The location of the sender

    Example:
        >>> from whatsapp import WhatsApp
        >>> whatsapp = WhatsApp(token, phone_number_id)
        >>> whatsapp.get_location(data)
    """
    return _msg(data).get("location")


@staticmethod
def get_image(data: dict[Any, Any]) -> dict | None:
    """ "
    Extracts the image of the sender from the data received from the webhook.

    Args:
        data[dict]: The data received from the webhook
    Returns:
        dict: The image_id of an image sent by the sender

    Example:
        >>> from whatsapp import WhatsApp
        >>> whatsapp = WhatsApp(token, phone_number_id)
        >>> image_id = whatsapp.get_image(data)
    """
    return _msg(data).get("image")


@staticmethod
def get_sticker(data: dict[Any, Any]) -> dict | None:
    """ "
    Extracts the sticker of the sender from the data received from the webhook.

    Args:
        data[dict]: The data received from the webhook
    Returns:
        dict: The sticker_id of an sticker sent by the sender

    Example:
        >>> from whatsapp import WhatsApp
        >>> whatsapp = WhatsApp(token, phone_number_id)
        >>> sticker_id = whatsapp.get_sticker(data)
    """
    return _msg(data).get("sticker")


@staticmethod
def get_document(data: dict[Any, Any]) -> dict | None:
    """ "
    Extracts the document of the sender from the data received from the webhook.

    Args:
        data[dict]: The data received from the webhook
    Returns:
        dict: The document_id of an image sent by the sender

    Example:
        >>> from whatsapp import WhatsApp
        >>> whatsapp = WhatsApp(token, phone_number_id)
        >>> document_id = whatsapp.get_document(data)
    """
    return _msg(data).get("document")


@staticmethod
def get_audio(data: dict[Any, Any]) -> dict | None:
    """
    Extracts the audio of the sender from the data received from the webhook.

    Args:
        data[dict]: The data received from the webhook

    Returns:
        dict: The audio of the sender

    Example:
        >>> from whatsapp import WhatsApp
        >>> whatsapp = WhatsApp(token, phone_number_id)
        >>> whatsapp.get_audio(data)
    """
    return _msg(data).get("audio")


@staticmethod
def get_video(data: dict[Any, Any]) -> dict | None:
    """
    Extracts the video of the sender from the data received from the webhook.

    Args:
        data[dict]: The data received from the webhook

    Returns:
        dict: Dictionary containing the video details sent by the sender

    Example:
        >>> from whatsapp import WhatsApp
        >>> whatsapp = WhatsApp(token, phone_number_id)
        >>> whatsapp.get_video(data)
    """
    return _msg(data).get("video")


@staticmethod
def get_message_type(data: dict[Any, Any]) -> str | None:
    """
    Gets the type of the message sent by the sender from the data received from the webhook.


    Args:
        data [dict]: The data received from the webhook

    Returns:
        str: The type of the message sent by the sender

    Example:
        >>> from whatsapp import WhatsApp
        >>> whatsapp = WhatsApp(token, phone_number_id)
        >>> whatsapp.get_message_type(data)
    """
    return _msg(data).get("type")


@staticmethod
def get_delivery(data: dict[Any, Any]) -> str | None:
    """
    Extracts the delivery status of the message from the data received from the webhook.
    Args:
        data [dict]: The data received from the webhook

    Returns:
        str: The delivery status string (sent, delivered, read, failed, played),
        or None when the payload carries no status. Use
        :class:`whatsapp.models.StatusUpdate` for id, errors and pricing.
    """
    try:
        return _value(data)["statuses"][0]["status"]
    except (KeyError, IndexError, TypeError):
        return None


@staticmethod
def changed_field(data: dict[Any, Any]) -> str | None:
    """
    Helper function to check if the field changed in the data received from the webhook.

    Args:
        data [dict]: The data received from the webhook

    Returns:
        str: The field changed in the data received from the webhook

    Example:
        >>> from whatsapp import WhatsApp
        >>> whatsapp = WhatsApp(token, phone_number_id)
        >>> whatsapp.changed_field(data)
    """
    try:
        return data["entry"][0]["changes"][0]["field"]
    except (KeyError, IndexError, TypeError):
        return None


@staticmethod
def get_author(data: dict[Any, Any]) -> str | None:
    """Phone number of the sender (``from``), or None (e.g. username users)."""
    return _msg(data).get("from")


@staticmethod
def get_reaction(data: dict[Any, Any]) -> dict | None:
    """
    Extracts a reaction payload from an inbound messages webhook.

    Args:
        data[dict]: The data received from the webhook
    Returns:
        dict: Reaction details including message_id and emoji
    """
    return _msg(data).get("reaction")


@staticmethod
def get_user_id(data: dict[Any, Any]) -> str | None:
    """Business-scoped user id (BSUID) of the sender, or None."""
    return _msg(data).get("from_user_id") or _contact(data).get("user_id")


@staticmethod
def get_username(data: dict[Any, Any]) -> str | None:
    """Username of the sender when they adopted one, else None."""
    profile = _contact(data).get("profile")
    return profile.get("username") if isinstance(profile, dict) else None


@staticmethod
def get_parent_user_id(data: dict[Any, Any]) -> str | None:
    """Parent BSUID of the sender (only when parent BSUIDs are enabled)."""
    return _msg(data).get("from_parent_user_id") or _contact(data).get("parent_user_id")


@staticmethod
def get_phone_number_id(data: dict[Any, Any]) -> str | None:
    """Business phone number id that received the event (``metadata``)."""
    md = _value(data).get("metadata")
    return md.get("phone_number_id") if isinstance(md, dict) else None


@staticmethod
def get_group_id(data: dict[Any, Any]) -> str | None:
    """Group id when the message was sent in a group, else None."""
    return _msg(data).get("group_id")
