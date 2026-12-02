"""Custom exceptions for the LIN protocol layer."""


class LINProtocolError(Exception):
    """Base exception for all LIN protocol violations."""


class InvalidFrameIDError(LINProtocolError):
    """Raised when a LIN frame ID is outside the valid 6-bit range (0x00..0x3F)."""


class InvalidPIDError(LINProtocolError):
    """Raised when a Protected Identifier fails parity or range validation."""


class InvalidBreakFieldError(LINProtocolError):
    """Raised when a simulated Break field violates minimum bit durations."""


class InvalidSyncFieldError(LINProtocolError):
    """Raised when a Sync field does not equal 0x55."""


class InvalidDataLengthError(LINProtocolError):
    """Raised when payload length is outside 1..8 bytes or mismatches expected DLC."""


class InvalidPayloadByteError(LINProtocolError):
    """Raised when any payload byte is outside 0x00..0xFF."""


class ChecksumMismatchError(LINProtocolError):
    """Raised when a computed checksum does not match the received checksum."""


class FrameDecodeError(LINProtocolError):
    """Raised when a raw byte sequence cannot be decoded into a valid LIN frame."""
