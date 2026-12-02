"""LIN Protected Identifier (PID) parity calculation and validation."""

from protocol.constants import MAX_FRAME_ID, MIN_FRAME_ID
from protocol.exceptions import InvalidFrameIDError, InvalidPIDError


def validate_frame_id(frame_id: int) -> int:
    """Validate that a frame ID is an integer within 0x00..0x3F."""
    if isinstance(frame_id, bool) or not isinstance(frame_id, int):
        raise InvalidFrameIDError(f"Frame ID must be an int, got {type(frame_id).__name__}")
    if not (MIN_FRAME_ID <= frame_id <= MAX_FRAME_ID):
        raise InvalidFrameIDError(
            f"Frame ID 0x{frame_id:02X} out of range [0x{MIN_FRAME_ID:02X}..0x{MAX_FRAME_ID:02X}]"
        )
    return frame_id


def compute_parity_bits(frame_id: int) -> tuple[int, int]:
    """Compute LIN parity bits (P0, P1) for a 6-bit frame ID.

    Per LIN 2.x specification:
        P0 = ID0 ^ ID1 ^ ID2 ^ ID4
        P1 = ~(ID1 ^ ID3 ^ ID4 ^ ID5) & 0x01
    """
    fid = validate_frame_id(frame_id)
    id0 = (fid >> 0) & 0x01
    id1 = (fid >> 1) & 0x01
    id2 = (fid >> 2) & 0x01
    id3 = (fid >> 3) & 0x01
    id4 = (fid >> 4) & 0x01
    id5 = (fid >> 5) & 0x01

    p0 = id0 ^ id1 ^ id2 ^ id4
    p1 = (~(id1 ^ id3 ^ id4 ^ id5)) & 0x01
    return p0, p1


def compute_pid(frame_id: int) -> int:
    """Compute the 8-bit Protected Identifier from a 6-bit frame ID."""
    fid = validate_frame_id(frame_id)
    p0, p1 = compute_parity_bits(fid)
    return fid | (p0 << 6) | (p1 << 7)


def extract_frame_id(pid: int) -> int:
    """Extract the lower 6-bit frame ID from an 8-bit PID without checking parity."""
    if isinstance(pid, bool) or not isinstance(pid, int) or not (0x00 <= pid <= 0xFF):
        raise InvalidPIDError(f"PID must be a byte 0x00..0xFF, got {pid!r}")
    return pid & 0x3F


def validate_pid(pid: int) -> int:
    """Validate PID byte and parity bits, returning the 6-bit frame ID.

    Raises InvalidPIDError if range or parity bits do not match.
    """
    frame_id = extract_frame_id(pid)
    expected_pid = compute_pid(frame_id)
    if pid != expected_pid:
        raise InvalidPIDError(
            f"PID parity mismatch for frame ID 0x{frame_id:02X}: "
            f"received 0x{pid:02X}, expected 0x{expected_pid:02X}"
        )
    return frame_id
