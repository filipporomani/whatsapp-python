"""Small typed views over webhook payloads."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class StatusUpdate:
    """A delivery/read/failed status for a message you sent."""

    id: str
    status: str
    recipient_id: Optional[str] = None
    timestamp: Optional[str] = None
    conversation: Optional[Dict[str, Any]] = None
    pricing: Optional[Dict[str, Any]] = None
    errors: List[Dict[str, Any]] = field(default_factory=list)
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, status: Dict[str, Any]) -> "StatusUpdate":
        return cls(
            id=str(status.get("id", "")),
            status=str(status.get("status", "")),
            recipient_id=status.get("recipient_id"),
            timestamp=status.get("timestamp"),
            conversation=status.get("conversation"),
            pricing=status.get("pricing"),
            errors=list(status.get("errors") or []),
            raw=status,
        )

    @property
    def failed(self) -> bool:
        return self.status == "failed"
