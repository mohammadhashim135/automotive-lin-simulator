"""LIN Classic and Enhanced checksum calculation and validation."""

from collections.abc import Sequence

from protocol.constants import (
    CLASSIC_CHECKSUM_ONLY_IDS,
    MAX_DATA_LENGTH,
    MIN_DATA_LENGTH,
    ChecksumType,
    LINVersion,
)
from protocol.exceptions import (
    ChecksumMismatchError,
    InvalidDataLengthError,
    InvalidPayloadByteError,
    InvalidPIDError,
)
from protocol.parity import validate_frame_id


def _validate_data_bytes(data: Sequence[int] | bytes | bytearray) -> bytes:
    """Validate LIN payload sequence (1..8 bytes, each 0x00..0xFF)."""
    if isinstance(data, (bytes, bytearray)):
        if not (MIN_DATA_LENGTH <= len(data) <= MAX_DATA_LENGTH):
            raise InvalidDataLengthError(
                f"Payload length {len(data)} outside [{MIN_DATA_LENGTH}..{MAX_DATA_LENGTH}]"
            )
        return bytes(data)

    items = list(data)
    if not (MIN_DATA_LENGTH <= len(items) <= MAX_DATA_LENGTH):
        raise InvalidDataLengthError(
            f"Payload length {len(items)} outside [{MIN_DATA_LENGTH}..{MAX_DATA_LENGTH}]"
        )
    for idx, val in enumerate(items):
        if isinstance(val, bool) or not isinstance(val, int) or not (0x00 <= val <= 0xFF):
            raise InvalidPayloadByteError(
                f"Payload byte at index {idx} must be 0x00..0xFF, got {val!r}"
            )
    return bytes(items)


def _carry_add_invert(values: Sequence[int] | bytes) -> int:
    """Compute inverted 8-bit carry-add sum (LIN modulo-255 arithmetic)."""
    total = 0
    for byte in values:
        total += byte
        if total >= 256:
            total = (total & 0xFF) + 1
    return (~total) & 0xFF


def select_checksum_type(
    frame_id: int,
    lin_version: LINVersion = LINVersion.LIN_2_2,
) -> ChecksumType:
    """Select the appropriate checksum algorithm for frame_id and LIN version.

    - LIN 1.3 always uses Classic checksum.
    - LIN 2.x uses Classic checksum for diagnostic/reserved IDs 0x3C..0x3F
      and Enhanced checksum for application IDs 0x00..0x3B.
    """
    fid = validate_frame_id(frame_id)
    if lin_version == LINVersion.LIN_1_3:
        return ChecksumType.CLASSIC
    if fid in CLASSIC_CHECKSUM_ONLY_IDS:
        return ChecksumType.CLASSIC
    return ChecksumType.ENHANCED


def compute_classic_checksum(data: Sequence[int] | bytes | bytearray) -> int:
    """Compute Classic checksum (over data bytes only)."""
    payload = _validate_data_bytes(data)
    return _carry_add_invert(payload)


def compute_enhanced_checksum(pid: int, data: Sequence[int] | bytes | bytearray) -> int:
    """Compute Enhanced checksum (over PID + data bytes)."""
    if isinstance(pid, bool) or not isinstance(pid, int) or not (0x00 <= pid <= 0xFF):
        raise InvalidPIDError(f"PID must be 0x00..0xFF, got {pid!r}")
    payload = _validate_data_bytes(data)
    return _carry_add_invert(bytes([pid]) + payload)


def compute_checksum(
    pid: int,
    data: Sequence[int] | bytes | bytearray,
    checksum_type: ChecksumType,
) -> int:
    """Compute Classic or Enhanced checksum based on checksum_type."""
    if checksum_type == ChecksumType.CLASSIC:
        return compute_classic_checksum(data)
    if checksum_type == ChecksumType.ENHANCED:
        return compute_enhanced_checksum(pid, data)
    raise ValueError(f"Unsupported checksum type: {checksum_type!r}")


def validate_checksum(
    pid: int,
    data: Sequence[int] | bytes | bytearray,
    received_checksum: int,
    checksum_type: ChecksumType,
    raise_on_error: bool = False,
) -> bool:
    """Validate received checksum against computed checksum."""
    if (
        isinstance(received_checksum, bool)
        or not isinstance(received_checksum, int)
        or not (0x00 <= received_checksum <= 0xFF)
    ):
        if raise_on_error:
            raise ChecksumMismatchError(f"Checksum must be 0x00..0xFF, got {received_checksum!r}")
        return False

    expected = compute_checksum(pid, data, checksum_type)
    if received_checksum != expected:
        if raise_on_error:
            raise ChecksumMismatchError(
                f"{checksum_type.value} checksum mismatch: "
                f"received 0x{received_checksum:02X}, expected 0x{expected:02X}"
            )
        return False
    return True
