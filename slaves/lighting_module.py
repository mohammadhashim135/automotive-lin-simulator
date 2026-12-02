"""Lighting Control Module (LCM) virtual LIN slave ECU."""

from enum import IntEnum

from slaves.base import LINSlave, SlaveOperatingState


class HeadlightMode(IntEnum):
    """Supported vehicle exterior headlight modes."""

    OFF = 0
    PARKING = 1
    LOW_BEAM = 2
    HIGH_BEAM = 3
    AUTO = 4


class LightingControlModule(LINSlave):
    """Virtual ECU managing exterior headlights, hazard lights, and ambient dimming.

    Frames:
        - Subscribes 0x10 (4 bytes): [headlight_mode, brightness_pct, flags, reserved]
        - Publishes  0x11 (4 bytes): [active_mode, actual_brightness_pct, status_flags, ecu_state_code]
    """

    CMD_FRAME_ID = 0x10
    STATUS_FRAME_ID = 0x11

    def __init__(
        self,
        name: str = "Lighting_Control_Module",
        nad: int = 0x01,
        initial_state: SlaveOperatingState = SlaveOperatingState.ACTIVE,
    ) -> None:
        super().__init__(
            name=name,
            nad=nad,
            published_frames={self.STATUS_FRAME_ID: 4},
            subscribed_frames={self.CMD_FRAME_ID: 4},
            initial_state=initial_state,
        )
        self.headlight_mode = HeadlightMode.OFF
        self.brightness_pct = 50
        self.hazard_active = False
        self.dome_light_active = False
        self.bulb_fault = False

    def validate_payload(self, frame_id: int, data: bytes) -> str | None:
        """Validate lighting command signals or status telemetry."""
        if frame_id == self.CMD_FRAME_ID:
            mode_val, brightness, flags, _reserved = data
            if mode_val > HeadlightMode.AUTO:
                return f"Invalid headlight mode {mode_val} (expected 0..4)"
            if brightness > 100:
                return f"Invalid brightness {brightness}% (expected 0..100)"
            if flags > 0x03:
                return f"Invalid lighting flags 0x{flags:02X} (expected 0x00..0x03)"
        elif frame_id == self.STATUS_FRAME_ID:
            mode_val, brightness, flags, state_code = data
            if mode_val > HeadlightMode.AUTO or brightness > 100 or flags > 0x07 or state_code > 3:
                return "Invalid LCM status telemetry payload"
        return None

    def _process_received_payload(self, frame_id: int, data: bytes, sim_time_ms: float) -> None:
        if frame_id == self.CMD_FRAME_ID:
            mode_val, brightness, flags, _reserved = data
            self.headlight_mode = HeadlightMode(mode_val)
            self.brightness_pct = brightness
            self.hazard_active = bool(flags & 0x01)
            self.dome_light_active = bool(flags & 0x02)

    def _build_response_payload(self, frame_id: int, sim_time_ms: float) -> bytes:
        bulb_fault = self.bulb_fault or (self.state == SlaveOperatingState.DEGRADED)
        status_flags = (
            (0x01 if self.hazard_active else 0x00)
            | (0x02 if self.dome_light_active else 0x00)
            | (0x04 if bulb_fault else 0x00)
        )
        state_code_map = {
            SlaveOperatingState.ACTIVE: 0,
            SlaveOperatingState.DEGRADED: 1,
            SlaveOperatingState.SLEEP: 2,
            SlaveOperatingState.OFFLINE: 3,
        }
        return bytes(
            [
                int(self.headlight_mode),
                self.brightness_pct,
                status_flags,
                state_code_map[self.state],
            ]
        )

    def get_status_summary(self) -> dict[str, object]:
        return {
            "name": self.name,
            "nad": f"0x{self.nad:02X}",
            "state": self.state.value,
            "headlight_mode": self.headlight_mode.name,
            "brightness_pct": self.brightness_pct,
            "hazard_active": self.hazard_active,
            "dome_light_active": self.dome_light_active,
            "bulb_fault": self.bulb_fault or (self.state == SlaveOperatingState.DEGRADED),
            "published": self.frames_published,
            "received": self.frames_received,
            "invalid_requests": len(self.invalid_requests),
        }

    def reset(self) -> None:
        self.set_state(SlaveOperatingState.ACTIVE)
        self.headlight_mode = HeadlightMode.OFF
        self.brightness_pct = 50
        self.hazard_active = False
        self.dome_light_active = False
        self.bulb_fault = False
        self.reset_counters_and_errors()
