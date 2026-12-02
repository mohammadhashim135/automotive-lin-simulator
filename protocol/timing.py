"""Simulated LIN timing assumptions and frame duration calculations.

All timing computations here model theoretical UART bit-times at a nominal
baud rate for software scheduling and timeout validation. They do not model
physical electrical slew rates, bus capacitance, or oscillator drift.
"""

from protocol.constants import (
    DEFAULT_BAUD_RATE,
    MAX_DATA_LENGTH,
    MIN_BREAK_BITS,
    MIN_BREAK_DELIMITER_BITS,
    MIN_DATA_LENGTH,
    RESPONSE_MAX_FACTOR,
)
from protocol.exceptions import InvalidDataLengthError


def bit_time_ms(baud_rate: int = DEFAULT_BAUD_RATE) -> float:
    """Return nominal duration of one bit in milliseconds."""
    if baud_rate <= 0:
        raise ValueError(f"Baud rate must be positive, got {baud_rate}")
    return 1000.0 / float(baud_rate)


def header_nominal_ms(
    baud_rate: int = DEFAULT_BAUD_RATE,
    break_bits: int = MIN_BREAK_BITS,
    delimiter_bits: int = MIN_BREAK_DELIMITER_BITS,
) -> float:
    """Return nominal LIN header duration in milliseconds.

    Header = Break (dominant + delimiter bits) + Sync (10 UART bits) + PID (10 UART bits).
    """
    t_bit = bit_time_ms(baud_rate)
    total_bits = break_bits + delimiter_bits + 20
    return total_bits * t_bit


def response_nominal_ms(
    data_length: int,
    baud_rate: int = DEFAULT_BAUD_RATE,
) -> float:
    """Return nominal LIN response duration in milliseconds.

    Response = (data_length + 1 checksum byte) * 10 UART bits/byte.
    """
    if not (MIN_DATA_LENGTH <= data_length <= MAX_DATA_LENGTH):
        raise InvalidDataLengthError(
            f"Data length {data_length} outside [{MIN_DATA_LENGTH}..{MAX_DATA_LENGTH}]"
        )
    t_bit = bit_time_ms(baud_rate)
    return 10 * (data_length + 1) * t_bit


def response_max_ms(
    data_length: int,
    baud_rate: int = DEFAULT_BAUD_RATE,
) -> float:
    """Return maximum allowed LIN response duration (1.4 * nominal) in ms."""
    return RESPONSE_MAX_FACTOR * response_nominal_ms(data_length, baud_rate)


def frame_max_ms(
    data_length: int,
    baud_rate: int = DEFAULT_BAUD_RATE,
    break_bits: int = MIN_BREAK_BITS,
    delimiter_bits: int = MIN_BREAK_DELIMITER_BITS,
) -> float:
    """Return maximum total LIN frame duration in milliseconds."""
    return (
        1.4 * header_nominal_ms(baud_rate, break_bits, delimiter_bits)
        + response_max_ms(data_length, baud_rate)
    )
