"""Fields shared by every outgoing message payload."""

from __future__ import annotations

from typing import Any


def addressing(
    recipient_id: str | None = "",
    recipient: str | None = None,
    *,
    recipient_type: str = "individual",
) -> dict[str, Any]:
    """Return the fields that say who a message goes to.

    Meta documents ``to`` (a phone number, or a group id when
    ``recipient_type`` is ``"group"``) and, for WhatsApp users who adopted a
    username, ``recipient`` (their business-scoped user id, BSUID) as the
    replacement for ``to``. When both are given ``to`` wins, as Meta does.
    """
    if recipient_id:
        fields: dict[str, Any] = {"to": recipient_id}
    elif recipient:
        fields = {"recipient": recipient}
    else:
        raise ValueError("recipient_id (phone number) or recipient (BSUID) is required")
    fields["recipient_type"] = recipient_type
    return fields
