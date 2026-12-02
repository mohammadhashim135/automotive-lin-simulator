"""Door Control Module (DCM) virtual LIN slave ECU."""

from enum import IntEnum

from slaves.base import LINSlave, SlaveOperatingState


class LockCommand(IntEnum):
    """Central door lock commands."""

    NO_ACTION = 0
    UNLOCK = 1
    LOCK = 2


class DoorControlModule(LINSlave):
    """Virtual ECU managing door ajar switches, central locking, and power window position.

    Frames:
        - Subscribes 0x30 (3 bytes): [lock_cmd, window_target_pct, child_lock_enable]
        - Publishes  0x31 (4 bytes): [door_ajar_mask, lock_and_child_state, window_pos_pct, fault_flags]
    """

    CMD_FRAME_ID = 0x30
    STATUS_FRAME_ID = 0x31

    def __init__(
        self,
        name: str = "Door_Control_Module",
        nad: int = 0x03,
        initial_state: SlaveOperatingState = SlaveOperatingState.ACTIVE,
    ) -> None:
        super().__init__(
            name=name,
            nad=nad,
            published_frames={self.STATUS_FRAME_ID: 4},
            subscribed_frames={self.CMD_FRAME_ID: 3},
            initial_state=initial_state,
        )
        self.door_ajar_mask = 0x00  # bit0=FL, bit1=FR, bit2=RL, bit3=RR
        self.locked = False
        self.child_lock_enabled = False
        self.window_position_pct = 0
        self.window_target_pct = 0
        self.anti_pinch_fault = False

    def set_door_ajar(self, mask: int) -> None:
        """Set 4-bit door ajar status mask (0x00..0x0F)."""
        self.door_ajar_mask = mask & 0x0F

    def validate_payload(self, frame_id: int, data: bytes) -> str | None:
        """Validate door command or status telemetry payload."""
        if frame_id == self.CMD_FRAME_ID:
            lock_cmd, window_target, child_lock = data
            if lock_cmd > LockCommand.LOCK:
                return f"Invalid lock command {lock_cmd} (expected 0..2)"
            if window_target > 100:
                return f"Invalid window target {window_target}% (expected 0..100)"
            if child_lock > 1:
                return f"Invalid child lock value {child_lock} (expected 0..1)"
        elif frame_id == self.STATUS_FRAME_ID:
            ajar_mask, lock_state, window_pos, fault_flags = data
            if ajar_mask > 0x0F or window_pos > 100 or (lock_state & ~0x11) != 0 or fault_flags > 0x03:
                return "Invalid DCM status telemetry payload"
        return None

    def _process_received_payload(self, frame_id: int, data: bytes, sim_time_ms: float) -> None:
        if frame_id == self.CMD_FRAME_ID:
            lock_cmd, window_target, child_lock = data
            if lock_cmd == LockCommand.LOCK:
                self.locked = True
            elif lock_cmd == LockCommand.UNLOCK:
                self.locked = False
            self.window_target_pct = window_target
            self.child_lock_enabled = bool(child_lock)

    def _build_response_payload(self, frame_id: int, sim_time_ms: float) -> bytes:
        # Step window actuator smoothly toward target (5% per status poll)
        if self.state == SlaveOperatingState.ACTIVE and not self.anti_pinch_fault:
            if self.window_position_pct < self.window_target_pct:
                self.window_position_pct = min(self.window_target_pct, self.window_position_pct + 5)
            elif self.window_position_pct > self.window_target_pct:
                self.window_position_pct = max(self.window_target_pct, self.window_position_pct - 5)

        lock_and_child = (0x01 if self.locked else 0x00) | (0x10 if self.child_lock_enabled else 0x00)
        fault_flags = (0x01 if self.anti_pinch_fault else 0x00) | (
            0x02 if self.state == SlaveOperatingState.DEGRADED else 0x00
        )
        return bytes(
            [
                self.door_ajar_mask,
                lock_and_child,
                self.window_position_pct,
                fault_flags,
            ]
        )

    def get_status_summary(self) -> dict[str, object]:
        return {
            "name": self.name,
            "nad": f"0x{self.nad:02X}",
            "state": self.state.value,
            "locked": self.locked,
            "child_lock": self.child_lock_enabled,
            "door_ajar_mask": f"0x{self.door_ajar_mask:02X}",
            "window_pos_pct": self.window_position_pct,
            "window_target_pct": self.window_target_pct,
            "anti_pinch_fault": self.anti_pinch_fault,
            "published": self.frames_published,
            "received": self.frames_received,
            "invalid_requests": len(self.invalid_requests),
        }

    def reset(self) -> None:
        self.set_state(SlaveOperatingState.ACTIVE)
        self.door_ajar_mask = 0x00
        self.locked = False
        self.child_lock_enabled = False
        self.window_position_pct = 0
        self.window_target_pct = 0
        self.anti_pinch_fault = False
        self.reset_counters_and_errors()
