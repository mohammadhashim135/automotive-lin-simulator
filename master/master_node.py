"""LIN Master node implementation."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
import logging

from communication.types import (
    BusTransaction,
    FrameDirection,
    MasterBusProtocol,
    TransactionStatus,
)
from master.schedule import ScheduleEntry, ScheduleManager, ScheduleTable
from protocol.frame import LINHeader

logger = logging.getLogger(__name__)


class MasterState(str, Enum):
    """Operational state of the LIN Master controller."""

    STOPPED = "STOPPED"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    ERROR = "ERROR"


@dataclass(frozen=True)
class MasterErrorRecord:
    """Error entry recorded by the LIN Master node."""

    timestamp_iso: str
    sim_time_ms: float
    frame_id: int
    status: TransactionStatus
    details: str


@dataclass
class MasterStatistics:
    """Counters tracking master communication health."""

    slots_executed: int = 0
    headers_sent: int = 0
    frames_ok: int = 0
    timeouts: int = 0
    checksum_errors: int = 0
    pid_errors: int = 0
    length_errors: int = 0
    unexpected_responses: int = 0
    payload_errors: int = 0
    bus_errors: int = 0

    @property
    def total_errors(self) -> int:
        """Return total communication errors across all categories."""
        return (
            self.timeouts
            + self.checksum_errors
            + self.pid_errors
            + self.length_errors
            + self.unexpected_responses
            + self.payload_errors
            + self.bus_errors
        )


class LINMaster:
    """Software LIN Master node controlling schedule execution and error monitoring."""

    def __init__(
        self,
        bus: MasterBusProtocol,
        schedule_manager: ScheduleManager,
        node_name: str = "LIN_Master",
    ) -> None:
        self.bus = bus
        self.schedule_manager = schedule_manager
        self.node_name = node_name
        self.state = MasterState.STOPPED
        self.stats = MasterStatistics()
        self.tx_buffers: dict[int, bytes] = {}
        self.rx_cache: dict[int, bytes] = {}
        self.error_history: list[MasterErrorRecord] = []
        self.last_transaction: BusTransaction | None = None

    @classmethod
    def from_single_table(
        cls,
        bus: MasterBusProtocol,
        schedule_table: ScheduleTable,
        node_name: str = "LIN_Master",
    ) -> "LINMaster":
        """Convenience constructor using a single ScheduleTable."""
        manager = ScheduleManager([schedule_table], active_name=schedule_table.name)
        return cls(bus=bus, schedule_manager=manager, node_name=node_name)

    def start(self) -> None:
        """Transition master to RUNNING state."""
        self.state = MasterState.RUNNING
        logger.info("%s started on schedule '%s'", self.node_name, self.schedule_manager.active_name)

    def stop(self) -> None:
        """Transition master to STOPPED state."""
        self.state = MasterState.STOPPED
        logger.info("%s stopped", self.node_name)

    def pause(self) -> None:
        """Transition master to PAUSED state."""
        self.state = MasterState.PAUSED
        logger.info("%s paused", self.node_name)

    def set_tx_payload(self, frame_id: int, data: bytes | list[int] | bytearray) -> None:
        """Set outgoing payload bytes for a MASTER_TO_SLAVE frame ID."""
        self.tx_buffers[frame_id] = bytes(data)

    def get_rx_payload(self, frame_id: int) -> bytes | None:
        """Return latest valid payload received from a slave for frame_id."""
        return self.rx_cache.get(frame_id)

    def _build_default_tx_payload(self, entry: ScheduleEntry) -> bytes:
        """Return buffered TX payload or zero-filled bytes matching entry DLC."""
        payload = self.tx_buffers.get(entry.frame_id)
        if payload is not None:
            return payload
        return bytes(entry.dlc)

    def execute_entry(self, entry: ScheduleEntry, sim_time_ms: float) -> BusTransaction:
        """Send a LIN header for entry and process master/slave slot transaction."""
        table = self.schedule_manager.active_table
        header = LINHeader.from_frame_id(entry.frame_id)
        checksum_type = entry.resolve_checksum_type(table.lin_version)
        timeout_ms = entry.resolve_timeout_ms(table.baud_rate)

        master_data: bytes | None = None
        if entry.direction == FrameDirection.MASTER_TO_SLAVE:
            master_data = self._build_default_tx_payload(entry)

        self.stats.slots_executed += 1
        self.stats.headers_sent += 1

        tx = self.bus.execute_slot(
            header=header,
            direction=entry.direction,
            expected_dlc=entry.dlc,
            checksum_type=checksum_type,
            response_timeout_ms=timeout_ms,
            sim_time_ms=sim_time_ms,
            schedule_name=table.name,
            lin_version=table.lin_version,
            master_data=master_data,
        )
        self.last_transaction = tx
        self._record_outcome(tx)
        return tx

    def step(self, sim_time_ms: float) -> BusTransaction | None:
        """Execute the next enabled schedule entry at sim_time_ms."""
        if self.state == MasterState.STOPPED:
            self.start()
        if self.state == MasterState.PAUSED:
            return None

        table = self.schedule_manager.active_table
        entry = table.next_entry()
        if entry is None:
            return None
        return self.execute_entry(entry, sim_time_ms)

    def _record_outcome(self, tx: BusTransaction) -> None:
        """Update counters, RX cache, and error history from transaction outcome."""
        if tx.status == TransactionStatus.OK:
            self.stats.frames_ok += 1
            if tx.direction == FrameDirection.SLAVE_TO_MASTER and tx.data is not None:
                self.rx_cache[tx.frame_id] = tx.data
            if self.state == MasterState.ERROR:
                self.state = MasterState.RUNNING
            return

        status_counter_map = {
            TransactionStatus.TIMEOUT: "timeouts",
            TransactionStatus.CHECKSUM_ERROR: "checksum_errors",
            TransactionStatus.PID_ERROR: "pid_errors",
            TransactionStatus.LENGTH_ERROR: "length_errors",
            TransactionStatus.UNEXPECTED_RESPONSE: "unexpected_responses",
            TransactionStatus.PAYLOAD_ERROR: "payload_errors",
            TransactionStatus.BUS_ERROR: "bus_errors",
        }
        attr = status_counter_map.get(tx.status, "bus_errors")
        setattr(self.stats, attr, getattr(self.stats, attr) + 1)

        record = MasterErrorRecord(
            timestamp_iso=tx.timestamp_iso or datetime.now(timezone.utc).isoformat(),
            sim_time_ms=tx.sim_time_ms,
            frame_id=tx.frame_id,
            status=tx.status,
            details=tx.error_detail or tx.status.value,
        )
        self.error_history.append(record)
        logger.warning(
            "LIN Master error on frame 0x%02X (%s): %s",
            tx.frame_id,
            tx.status.value,
            record.details,
        )

    def reset(self) -> None:
        """Reset master state, statistics, caches, and schedule cursors."""
        self.state = MasterState.STOPPED
        self.stats = MasterStatistics()
        self.rx_cache.clear()
        self.error_history.clear()
        self.last_transaction = None
        self.schedule_manager.reset_all()
