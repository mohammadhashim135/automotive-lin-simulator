"""Software-level data models for LIN frame fields."""

from collections.abc import Sequence
from dataclasses import dataclass

from protocol.checksum import (
    _validate_data_bytes,
    compute_checksum,
    select_checksum_type,
    validate_checksum,
)
from protocol.constants import (
    MIN_BREAK_BITS,
    MIN_BREAK_DELIMITER_BITS,
    SYNC_BYTE,
    ChecksumType,
    LINVersion,
)
from protocol.exceptions import (
    InvalidBreakFieldError,
    InvalidDataLengthError,
    InvalidSyncFieldError,
)
from protocol.parity import compute_pid, validate_pid


@dataclass(frozen=True)
class BreakField:
    """Software representation of a LIN Break + Delimiter field.

    Models logical bit-duration metadata rather than physical dominant/recessive
    bus voltage transitions.
    """

    dominant_bits: int = MIN_BREAK_BITS
    delimiter_bits: int = MIN_BREAK_DELIMITER_BITS

    def validate(self) -> None:
        """Validate minimum LIN break and delimiter bit durations."""
        if self.dominant_bits < MIN_BREAK_BITS:
            raise InvalidBreakFieldError(
                f"Break dominant bits {self.dominant_bits} < minimum {MIN_BREAK_BITS}"
            )
        if self.delimiter_bits < MIN_BREAK_DELIMITER_BITS:
            raise InvalidBreakFieldError(
                f"Break delimiter bits {self.delimiter_bits} < minimum {MIN_BREAK_DELIMITER_BITS}"
            )


@dataclass(frozen=True)
class LINHeader:
    """LIN Master Header: Break + Sync (0x55) + Protected Identifier (PID)."""

    pid: int
    sync_field: int = SYNC_BYTE
    break_field: BreakField = BreakField()

    @classmethod
    def from_frame_id(
        cls,
        frame_id: int,
        break_bits: int = MIN_BREAK_BITS,
        delimiter_bits: int = MIN_BREAK_DELIMITER_BITS,
        sync_field: int = SYNC_BYTE,
    ) -> "LINHeader":
        """Construct a validated LINHeader from a 6-bit frame ID."""
        break_obj = BreakField(dominant_bits=break_bits, delimiter_bits=delimiter_bits)
        break_obj.validate()
        if sync_field != SYNC_BYTE:
            raise InvalidSyncFieldError(
                f"Sync field must be 0x{SYNC_BYTE:02X}, got 0x{sync_field:02X}"
            )
        pid = compute_pid(frame_id)
        return cls(pid=pid, sync_field=sync_field, break_field=break_obj)

    @property
    def frame_id(self) -> int:
        """Return the lower 6-bit frame identifier."""
        return self.pid & 0x3F

    def validate(self) -> int:
        """Validate Break, Sync, and PID parity; returns decoded 6-bit frame ID."""
        self.break_field.validate()
        if self.sync_field != SYNC_BYTE:
            raise InvalidSyncFieldError(
                f"Sync field must be 0x{SYNC_BYTE:02X}, got 0x{self.sync_field:02X}"
            )
        return validate_pid(self.pid)


@dataclass(frozen=True)
class LINFrame:
    """Complete software LIN frame containing Header + Data + Checksum."""

    header: LINHeader
    data: bytes
    checksum: int
    checksum_type: ChecksumType
    lin_version: LINVersion = LINVersion.LIN_2_2

    @classmethod
    def build(
        cls,
        frame_id: int,
        data: Sequence[int] | bytes | bytearray,
        lin_version: LINVersion = LINVersion.LIN_2_2,
        checksum_type: ChecksumType | None = None,
        break_bits: int = MIN_BREAK_BITS,
        delimiter_bits: int = MIN_BREAK_DELIMITER_BITS,
    ) -> "LINFrame":
        """Build a valid LINFrame with computed PID and checksum."""
        header = LINHeader.from_frame_id(
            frame_id=frame_id,
            break_bits=break_bits,
            delimiter_bits=delimiter_bits,
        )
        payload = _validate_data_bytes(data)
        resolved_chk_type = checksum_type or select_checksum_type(frame_id, lin_version)
        checksum = compute_checksum(header.pid, payload, resolved_chk_type)
        return cls(
            header=header,
            data=payload,
            checksum=checksum,
            checksum_type=resolved_chk_type,
            lin_version=lin_version,
        )

    @property
    def frame_id(self) -> int:
        """Return the 6-bit frame identifier."""
        return self.header.frame_id

    @property
    def pid(self) -> int:
        """Return the 8-bit Protected Identifier."""
        return self.header.pid

    @property
    def dlc(self) -> int:
        """Return the Data Length Code (1..8 bytes)."""
        return len(self.data)

    def validate(self, expected_dlc: int | None = None) -> None:
        """Validate header, payload length, and checksum."""
        self.header.validate()
        _validate_data_bytes(self.data)
        if expected_dlc is not None and len(self.data) != expected_dlc:
            raise InvalidDataLengthError(
                f"Expected DLC {expected_dlc}, got {len(self.data)}"
            )
        validate_checksum(
            pid=self.header.pid,
            data=self.data,
            received_checksum=self.checksum,
            checksum_type=self.checksum_type,
            raise_on_error=True,
        )

    def data_hex(self) -> str:
        """Return space-separated hex string of payload bytes."""
        return " ".join(f"{b:02X}" for b in self.data)
