"""Temperature Sensor Module (TSM) virtual LIN slave ECU."""

import math

from slaves.base import LINSlave, SlaveOperatingState


def encode_temperature_c(temp_c: float) -> int:
    """Encode Celsius [-40.0..+85.0] into 8-bit raw value (0.5 C/bit, -40 C offset)."""
    clamped = max(-40.0, min(85.0, temp_c))
    return int(round((clamped + 40.0) * 2.0))


def decode_temperature_c(raw: int) -> float:
    """Decode 8-bit raw LIN signal back into Celsius."""
    return (raw * 0.5) - 40.0


class TemperatureSensorModule(LINSlave):
    """Virtual ECU publishing cabin and ambient temperature telemetry.

    Frames:
        - Publishes 0x20 (4 bytes): [cabin_temp_raw, ambient_temp_raw, status_flags, sample_counter]
    """

    STATUS_FRAME_ID = 0x20
    SENSOR_FAULT_SENTINEL = 0xFF

    def __init__(
        self,
        name: str = "Temperature_Sensor_Module",
        nad: int = 0x02,
        initial_cabin_c: float = 22.5,
        initial_ambient_c: float = 18.0,
        over_temp_threshold_c: float = 55.0,
        auto_drift: bool = True,
        initial_state: SlaveOperatingState = SlaveOperatingState.ACTIVE,
    ) -> None:
        super().__init__(
            name=name,
            nad=nad,
            published_frames={self.STATUS_FRAME_ID: 4},
            subscribed_frames={},
            initial_state=initial_state,
        )
        self._initial_cabin_c = initial_cabin_c
        self._initial_ambient_c = initial_ambient_c
        self.cabin_temp_c = initial_cabin_c
        self.ambient_temp_c = initial_ambient_c
        self.over_temp_threshold_c = over_temp_threshold_c
        self.auto_drift = auto_drift
        self.sample_counter = 0

    def set_temperatures(self, cabin_c: float, ambient_c: float) -> None:
        """Explicitly set simulated cabin and ambient temperatures."""
        self.cabin_temp_c = cabin_c
        self.ambient_temp_c = ambient_c

    def validate_payload(self, frame_id: int, data: bytes) -> str | None:
        """Validate decoded TSM telemetry bounds."""
        if frame_id == self.STATUS_FRAME_ID:
            cabin_raw, ambient_raw, status, _counter = data
            if cabin_raw > 250 or ambient_raw > 250:
                return f"Temperature raw value out of range (cabin={cabin_raw}, ambient={ambient_raw})"
            if status > 0x03:
                return f"Invalid TSM status flags 0x{status:02X}"
        return None

    def _process_received_payload(self, frame_id: int, data: bytes, sim_time_ms: float) -> None:
        # TSM is telemetry-only for application frames
        return None

    def _build_response_payload(self, frame_id: int, sim_time_ms: float) -> bytes:
        if self.auto_drift:
            # Gentle deterministic thermal ripple for realistic live telemetry
            drift = 0.5 * math.sin(sim_time_ms / 1000.0)
            cabin = self.cabin_temp_c + drift
            ambient = self.ambient_temp_c + (drift * 0.5)
        else:
            cabin = self.cabin_temp_c
            ambient = self.ambient_temp_c

        self.sample_counter = (self.sample_counter + 1) & 0xFF

        if self.state == SlaveOperatingState.DEGRADED:
            return bytes([self.SENSOR_FAULT_SENTINEL, self.SENSOR_FAULT_SENTINEL, 0x02, self.sample_counter])

        cabin_raw = encode_temperature_c(cabin)
        ambient_raw = encode_temperature_c(ambient)
        over_temp = cabin >= self.over_temp_threshold_c or ambient >= self.over_temp_threshold_c
        status_flags = 0x01 if over_temp else 0x00
        return bytes([cabin_raw, ambient_raw, status_flags, self.sample_counter])

    def get_status_summary(self) -> dict[str, object]:
        return {
            "name": self.name,
            "nad": f"0x{self.nad:02X}",
            "state": self.state.value,
            "cabin_temp_c": round(self.cabin_temp_c, 1),
            "ambient_temp_c": round(self.ambient_temp_c, 1),
            "over_temp": self.cabin_temp_c >= self.over_temp_threshold_c,
            "sample_counter": self.sample_counter,
            "published": self.frames_published,
            "invalid_requests": len(self.invalid_requests),
        }

    def reset(self) -> None:
        self.set_state(SlaveOperatingState.ACTIVE)
        self.cabin_temp_c = self._initial_cabin_c
        self.ambient_temp_c = self._initial_ambient_c
        self.sample_counter = 0
        self.reset_counters_and_errors()
