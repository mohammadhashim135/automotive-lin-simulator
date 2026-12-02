"""LIN Master schedule table models and schedule manager."""

from dataclasses import dataclass, field

from communication.types import FrameDirection
from protocol.constants import (
    DEFAULT_BAUD_RATE,
    MAX_DATA_LENGTH,
    MIN_DATA_LENGTH,
    ChecksumType,
    LINVersion,
)
from protocol.checksum import select_checksum_type
from protocol.exceptions import InvalidDataLengthError
from protocol.parity import validate_frame_id
from protocol.timing import response_max_ms


@dataclass
class ScheduleEntry:
    """Single slot definition inside a LIN master schedule table."""

    frame_id: int
    direction: FrameDirection
    dlc: int
    slot_ms: float = 10.0
    name: str = ""
    checksum_type: ChecksumType | None = None
    response_timeout_ms: float | None = None
    enabled: bool = True

    def __post_init__(self) -> None:
        validate_frame_id(self.frame_id)
        if not (MIN_DATA_LENGTH <= self.dlc <= MAX_DATA_LENGTH):
            raise InvalidDataLengthError(
                f"ScheduleEntry DLC {self.dlc} outside [{MIN_DATA_LENGTH}..{MAX_DATA_LENGTH}]"
            )
        if self.slot_ms <= 0:
            raise ValueError(f"slot_ms must be positive, got {self.slot_ms}")
        if self.response_timeout_ms is not None and self.response_timeout_ms <= 0:
            raise ValueError(
                f"response_timeout_ms must be positive, got {self.response_timeout_ms}"
            )
        if not self.name:
            self.name = f"Frame_0x{self.frame_id:02X}"

    def resolve_checksum_type(self, lin_version: LINVersion) -> ChecksumType:
        """Return explicit checksum type or resolve from frame ID & LIN version."""
        return self.checksum_type or select_checksum_type(self.frame_id, lin_version)

    def resolve_timeout_ms(self, baud_rate: int = DEFAULT_BAUD_RATE) -> float:
        """Return configured timeout or LIN spec 1.4x response max (floored at 5.0 ms)."""
        if self.response_timeout_ms is not None:
            return self.response_timeout_ms
        return max(round(response_max_ms(self.dlc, baud_rate), 3), 5.0)


@dataclass
class ScheduleTable:
    """Ordered, cyclic LIN master schedule table."""

    name: str
    entries: list[ScheduleEntry] = field(default_factory=list)
    lin_version: LINVersion = LINVersion.LIN_2_2
    baud_rate: int = DEFAULT_BAUD_RATE
    _cursor: int = field(default=0, init=False, repr=False)

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("ScheduleTable name cannot be empty")
        if self.baud_rate <= 0:
            raise ValueError(f"baud_rate must be positive, got {self.baud_rate}")

    @property
    def cursor(self) -> int:
        """Return index of the next entry to evaluate."""
        return self._cursor

    def total_cycle_ms(self) -> float:
        """Return total cycle duration across all enabled entries."""
        return sum(entry.slot_ms for entry in self.entries if entry.enabled)

    def enabled_entries(self) -> list[ScheduleEntry]:
        """Return all currently enabled schedule entries."""
        return [entry for entry in self.entries if entry.enabled]

    def next_entry(self) -> ScheduleEntry | None:
        """Return the next enabled entry in round-robin order, or None."""
        if not self.entries:
            return None
        total = len(self.entries)
        for offset in range(total):
            idx = (self._cursor + offset) % total
            entry = self.entries[idx]
            if entry.enabled:
                self._cursor = (idx + 1) % total
                return entry
        return None

    def reset_cursor(self) -> None:
        """Reset schedule pointer to the beginning of the table."""
        self._cursor = 0

    def set_entry_enabled(self, frame_id: int, enabled: bool) -> bool:
        """Enable or disable all entries matching frame_id."""
        updated = False
        for entry in self.entries:
            if entry.frame_id == frame_id:
                entry.enabled = enabled
                updated = True
        return updated


class ScheduleManager:
    """Manages multiple named schedule tables and active table switching."""

    def __init__(self, tables: list[ScheduleTable] | None = None, active_name: str | None = None) -> None:
        self._tables: dict[str, ScheduleTable] = {}
        self._active_name: str | None = None
        if tables:
            for table in tables:
                self.add_table(table)
            if active_name:
                self.set_active_table(active_name)

    def add_table(self, table: ScheduleTable) -> None:
        """Register or replace a schedule table."""
        self._tables[table.name] = table
        if self._active_name is None:
            self._active_name = table.name

    def get_table(self, name: str) -> ScheduleTable:
        """Retrieve a schedule table by name."""
        if name not in self._tables:
            raise KeyError(f"Schedule table {name!r} not found")
        return self._tables[name]

    @property
    def active_table(self) -> ScheduleTable:
        """Return the currently active schedule table."""
        if self._active_name is None or self._active_name not in self._tables:
            raise RuntimeError("No active schedule table configured")
        return self._tables[self._active_name]

    @property
    def active_name(self) -> str:
        """Return the name of the currently active schedule table."""
        return self.active_table.name

    def table_names(self) -> list[str]:
        """Return all registered schedule table names."""
        return list(self._tables.keys())

    def set_active_table(self, name: str, reset_cursor: bool = True) -> ScheduleTable:
        """Switch the active schedule table."""
        table = self.get_table(name)
        self._active_name = name
        if reset_cursor:
            table.reset_cursor()
        return table

    def reset_all(self) -> None:
        """Reset schedule cursors on all tables."""
        for table in self._tables.values():
            table.reset_cursor()
