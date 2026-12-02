"""Shared transaction and bus interface types for LIN communication."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol

from protocol.constants import ChecksumType, LINVersion
from protocol.frame import LINHeader


class FrameDirection(str, Enum):
    """Direction of payload data within a LIN slot."""

    MASTER_TO_SLAVE = "MASTER_TO_SLAVE"
    SLAVE_TO_MASTER = "SLAVE_TO_MASTER"


class TransactionStatus(str, Enum):
    """Outcome of a single LIN schedule slot transaction."""

    OK = "OK"
    TIMEOUT = "TIMEOUT"
    CHECKSUM_ERROR = "CHECKSUM_ERROR"
    PID_ERROR = "PID_ERROR"
    LENGTH_ERROR = "LENGTH_ERROR"
    UNEXPECTED_RESPONSE = "UNEXPECTED_RESPONSE"
    PAYLOAD_ERROR = "PAYLOAD_ERROR"
    BUS_ERROR = "BUS_ERROR"


@dataclass(frozen=True)
class BusTransaction:
    """Immutable record of a single LIN frame slot on the virtual bus."""

    sequence_id: int
    timestamp_iso: str
    sim_time_ms: float
    schedule_name: str
    frame_id: int
    pid: int
    direction: FrameDirection
    publisher: str
    data: bytes | None
    checksum: int | None
    checksum_type: ChecksumType
    status: TransactionStatus
    response_time_ms: float = 0.0
    error_detail: str = ""
    fault_injected: str | None = None
    subscribers_notified: tuple[str, ...] = field(default_factory=tuple)

    def data_hex(self) -> str:
        """Return payload bytes as space-separated hex string."""
        if not self.data:
            return "-"
        return " ".join(f"{b:02X}" for b in self.data)

    def to_dict(self) -> dict[str, object]:
        """Serialize transaction for JSONL logging and dashboard tables."""
        return {
            "sequence_id": self.sequence_id,
            "timestamp_iso": self.timestamp_iso,
            "sim_time_ms": round(self.sim_time_ms, 3),
            "schedule_name": self.schedule_name,
            "frame_id": f"0x{self.frame_id:02X}",
            "frame_id_int": self.frame_id,
            "pid": f"0x{self.pid:02X}",
            "direction": self.direction.value,
            "publisher": self.publisher,
            "dlc": len(self.data) if self.data is not None else 0,
            "data_hex": self.data_hex(),
            "checksum": f"0x{self.checksum:02X}" if self.checksum is not None else "-",
            "checksum_type": self.checksum_type.value,
            "status": self.status.value,
            "response_time_ms": round(self.response_time_ms, 3),
            "fault_injected": self.fault_injected or "",
            "error_detail": self.error_detail,
        }


class MasterBusProtocol(Protocol):
    """Abstract bus contract consumed by LINMaster."""

    def execute_slot(
        self,
        header: LINHeader,
        direction: FrameDirection,
        expected_dlc: int,
        checksum_type: ChecksumType,
        response_timeout_ms: float,
        sim_time_ms: float,
        schedule_name: str,
        lin_version: LINVersion,
        master_data: bytes | None = None,
    ) -> BusTransaction:
        """Execute one master-controlled LIN slot on the virtual channel."""
        ...
