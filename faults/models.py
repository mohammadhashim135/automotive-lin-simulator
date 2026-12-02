"""Data models for LIN fault injection and fault logging."""

from dataclasses import dataclass, field
from enum import Enum


class FaultType(str, Enum):
    """Supported software-level LIN fault scenarios."""

    MISSING_SLAVE_RESPONSE = "MISSING_SLAVE_RESPONSE"
    INCORRECT_CHECKSUM = "INCORRECT_CHECKSUM"
    INVALID_PID = "INVALID_PID"
    INCORRECT_FRAME_LENGTH = "INCORRECT_FRAME_LENGTH"
    COMMUNICATION_TIMEOUT = "COMMUNICATION_TIMEOUT"
    UNEXPECTED_SLAVE_RESPONSE = "UNEXPECTED_SLAVE_RESPONSE"
    INVALID_PAYLOAD = "INVALID_PAYLOAD"


@dataclass
class FaultRule:
    """Configurable fault injection rule targeting frames or nodes."""

    rule_id: str
    fault_type: FaultType
    frame_id: int | None = None
    target_node: str | None = None
    remaining_count: int | None = 1
    enabled: bool = True
    params: dict[str, object] = field(default_factory=dict)

    def matches(self, fault_type: FaultType, frame_id: int, target_node: str | None = None) -> bool:
        """Return True if this active rule applies to the current slot."""
        if not self.enabled or self.fault_type != fault_type:
            return False
        if self.remaining_count is not None and self.remaining_count <= 0:
            return False
        if self.frame_id is not None and self.frame_id != frame_id:
            return False
        if self.target_node is not None and target_node is not None and self.target_node != target_node:
            return False
        return True

    def consume(self) -> None:
        """Decrement remaining trigger count if finite."""
        if self.remaining_count is not None:
            self.remaining_count -= 1
            if self.remaining_count <= 0:
                self.enabled = False


@dataclass(frozen=True)
class FaultEvent:
    """Timestamped record of an injected or detected LIN fault."""

    event_id: int
    timestamp_iso: str
    sim_time_ms: float
    fault_type: FaultType
    frame_id: int
    source_node: str
    target_node: str
    details: str

    def to_dict(self) -> dict[str, object]:
        """Serialize fault event for JSONL logs and dashboard display."""
        return {
            "event_id": self.event_id,
            "timestamp_iso": self.timestamp_iso,
            "sim_time_ms": round(self.sim_time_ms, 3),
            "fault_type": self.fault_type.value,
            "frame_id": f"0x{self.frame_id:02X}",
            "source_node": self.source_node,
            "target_node": self.target_node,
            "details": self.details,
        }
