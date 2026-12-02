"""Constants and enumerations for the LIN protocol specification."""

from enum import Enum


class LINVersion(str, Enum):
    """Supported LIN protocol revisions."""

    LIN_1_3 = "LIN_1_3"
    LIN_2_0 = "LIN_2_0"
    LIN_2_1 = "LIN_2_1"
    LIN_2_2 = "LIN_2_2"


class ChecksumType(str, Enum):
    """LIN frame checksum algorithms."""

    CLASSIC = "CLASSIC"
    ENHANCED = "ENHANCED"


SYNC_BYTE: int = 0x55

MIN_FRAME_ID: int = 0x00
MAX_FRAME_ID: int = 0x3F

# Diagnostic and reserved IDs always use Classic checksum in LIN 2.x
DIAGNOSTIC_MASTER_REQ_ID: int = 0x3C
DIAGNOSTIC_SLAVE_RESP_ID: int = 0x3D
CLASSIC_CHECKSUM_ONLY_IDS: frozenset[int] = frozenset({0x3C, 0x3D, 0x3E, 0x3F})

MIN_BREAK_BITS: int = 13
MIN_BREAK_DELIMITER_BITS: int = 1

MIN_DATA_LENGTH: int = 1
MAX_DATA_LENGTH: int = 8

DEFAULT_BAUD_RATE: int = 19200
SUPPORTED_BAUD_RATES: tuple[int, ...] = (2400, 9600, 19200, 20000)
RESPONSE_MAX_FACTOR: float = 1.4
