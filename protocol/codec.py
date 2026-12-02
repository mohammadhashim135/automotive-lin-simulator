"""Encoding, decoding, and validation utilities for LIN frames."""

from collections.abc import Sequence

from protocol.checksum import select_checksum_type, validate_checksum
from protocol.constants import (
    MAX_DATA_LENGTH,
    MIN_BREAK_BITS,
    MIN_BREAK_DELIMITER_BITS,
    MIN_DATA_LENGTH,
    SYNC_BYTE,
    ChecksumType,
    LINVersion,
)
from protocol.exceptions import (
    FrameDecodeError,
    InvalidDataLengthError,
    InvalidSyncFieldError,
)
from protocol.frame import BreakField, LINFrame, LINHeader
from protocol.parity import validate_pid


def encode_header_bytes(header: LINHeader) -> bytes:
    """Encode the byte-oriented portion of a LIN header: [Sync, PID].

    Note: The Break field is represented logically in LINHeader.break_field
    and is not a standard 8N1 byte on a physical LIN bus.
    """
    header.validate()
    return bytes([header.sync_field, header.pid])


def encode_wire_frame(frame: LINFrame, validate_first: bool = True) -> bytes:
    """Encode a LINFrame into byte sequence: [Sync, PID, Data..., Checksum]."""
    if validate_first:
        frame.validate()
    return bytes([frame.header.sync_field, frame.header.pid]) + frame.data + bytes([frame.checksum])


def encode_software_packet(frame: LINFrame, validate_first: bool = True) -> dict[str, object]:
    """Serialize a LINFrame including Break metadata into a structured dict."""
    if validate_first:
        frame.validate()
    return {
        "break_bits": frame.header.break_field.dominant_bits,
        "delimiter_bits": frame.header.break_field.delimiter_bits,
        "sync": frame.header.sync_field,
        "pid": frame.header.pid,
        "frame_id": frame.frame_id,
        "data": list(frame.data),
        "checksum": frame.checksum,
        "checksum_type": frame.checksum_type.value,
        "lin_version": frame.lin_version.value,
    }


def decode_wire_frame(
    raw_bytes: Sequence[int] | bytes | bytearray,
    lin_version: LINVersion = LINVersion.LIN_2_2,
    checksum_type: ChecksumType | None = None,
    break_bits: int = MIN_BREAK_BITS,
    delimiter_bits: int = MIN_BREAK_DELIMITER_BITS,
    expected_dlc: int | None = None,
) -> LINFrame:
    """Decode and validate a byte sequence [Sync, PID, Data(1..8), Checksum]."""
    if isinstance(raw_bytes, (bytes, bytearray)):
        buf = bytes(raw_bytes)
    else:
        items = list(raw_bytes)
        for idx, b in enumerate(items):
            if isinstance(b, bool) or not isinstance(b, int) or not (0x00 <= b <= 0xFF):
                raise FrameDecodeError(f"Invalid byte at index {idx}: {b!r}")
        buf = bytes(items)

    # Minimum frame: Sync(1) + PID(1) + Data(1) + Checksum(1) = 4 bytes
    # Maximum frame: Sync(1) + PID(1) + Data(8) + Checksum(1) = 11 bytes
    if len(buf) < 4:
        raise FrameDecodeError(
            f"Raw LIN frame too short ({len(buf)} bytes); minimum is 4 bytes"
        )
    data_len = len(buf) - 3
    if not (MIN_DATA_LENGTH <= data_len <= MAX_DATA_LENGTH):
        raise InvalidDataLengthError(
            f"Decoded payload length {data_len} outside [{MIN_DATA_LENGTH}..{MAX_DATA_LENGTH}]"
        )

    sync_byte = buf[0]
    if sync_byte != SYNC_BYTE:
        raise InvalidSyncFieldError(
            f"Invalid sync byte 0x{sync_byte:02X}; expected 0x{SYNC_BYTE:02X}"
        )

    pid = buf[1]
    frame_id = validate_pid(pid)
    data = buf[2:-1]
    checksum = buf[-1]

    if expected_dlc is not None and len(data) != expected_dlc:
        raise InvalidDataLengthError(
            f"Expected DLC {expected_dlc}, decoded {len(data)} bytes"
        )

    resolved_chk_type = checksum_type or select_checksum_type(frame_id, lin_version)
    validate_checksum(
        pid=pid,
        data=data,
        received_checksum=checksum,
        checksum_type=resolved_chk_type,
        raise_on_error=True,
    )

    break_field = BreakField(dominant_bits=break_bits, delimiter_bits=delimiter_bits)
    break_field.validate()
    header = LINHeader(pid=pid, sync_field=sync_byte, break_field=break_field)
    return LINFrame(
        header=header,
        data=data,
        checksum=checksum,
        checksum_type=resolved_chk_type,
        lin_version=lin_version,
    )


def validate_frame(frame: LINFrame, expected_dlc: int | None = None) -> bool:
    """Validate a LINFrame and return True if valid, raising LINProtocolError otherwise."""
    frame.validate(expected_dlc=expected_dlc)
    return True
