"""Webhook payload parsers.

The parsers are pure functions (no I/O), so the async client reuses the exact
same implementations as the sync client.
"""

from ..ext._static import *  # noqa: F401,F403
from ..ext._static import (  # noqa: F401
    changed_field,
    get_audio,
    get_author,
    get_delivery,
    get_document,
    get_group_id,
    get_image,
    get_interactive_response,
    get_location,
    get_message,
    get_message_id,
    get_message_timestamp,
    get_message_type,
    get_mobile,
    get_name,
    get_parent_user_id,
    get_phone_number_id,
    get_reaction,
    get_sticker,
    get_user_id,
    get_username,
    get_video,
    is_message,
)
