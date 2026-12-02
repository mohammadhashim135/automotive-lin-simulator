"""Phase 4 tests: Virtual LIN slave ECUs (LCM, TSM, DCM) and state/error handling."""

import pytest

from protocol import LINFrame, LINHeader, compute_pid
from slaves import (
    DoorControlModule,
    HeadlightMode,
    LightingControlModule,
    LockCommand,
    SlaveOperatingState,
    TemperatureSensorModule,
    decode_temperature_c,
    encode_temperature_c,
)


class TestLightingControlModule:
    """LCM command processing, status telemetry, and invalid payload rejection."""

    def test_lcm_applies_valid_command_and_publishes_status(self) -> None:
        lcm = LightingControlModule()
        cmd = LINFrame.build(0x10, [int(HeadlightMode.LOW_BEAM), 80, 0x03, 0x00])
        assert lcm.handle_master_frame(cmd, sim_time_ms=10.0) is True

        resp = lcm.handle_header_request(LINHeader.from_frame_id(0x11), sim_time_ms=20.0)
        assert resp is not None
        assert resp.data == bytes([int(HeadlightMode.LOW_BEAM), 80, 0x03, 0x00])
        assert lcm.frames_received == 1
        assert lcm.frames_published == 1

    def test_lcm_rejects_invalid_payload_and_logs(self) -> None:
        lcm = LightingControlModule()
        # brightness = 150 (> 100%)
        bad_cmd = LINFrame.build(0x10, [int(HeadlightMode.AUTO), 150, 0x00, 0x00])
        assert lcm.handle_master_frame(bad_cmd, sim_time_ms=5.0) is False
        assert len(lcm.invalid_requests) == 1
        assert "brightness" in lcm.invalid_requests[0].reason.lower()

    def test_lcm_degraded_sets_bulb_fault_flag(self) -> None:
        lcm = LightingControlModule(initial_state=SlaveOperatingState.DEGRADED)
        resp = lcm.handle_header_request(LINHeader.from_frame_id(0x11))
        assert resp is not None
        assert resp.data[2] & 0x04  # bulb fault bit
        assert resp.data[3] == 1


class TestTemperatureSensorModule:
    """TSM temperature encoding, drift, over-temp alert, and degraded mode."""

    def test_temperature_encoding_roundtrip(self) -> None:
        for temp in (-40.0, 0.0, 22.5, 55.0, 85.0):
            raw = encode_temperature_c(temp)
            assert decode_temperature_c(raw) == pytest.approx(temp)

    def test_tsm_publishes_telemetry_and_overtemp_flag(self) -> None:
        tsm = TemperatureSensorModule(
            initial_cabin_c=60.0,
            initial_ambient_c=30.0,
            over_temp_threshold_c=55.0,
            auto_drift=False,
        )
        resp = tsm.handle_header_request(LINHeader.from_frame_id(0x20), sim_time_ms=10.0)
        assert resp is not None
        assert decode_temperature_c(resp.data[0]) == pytest.approx(60.0)
        assert decode_temperature_c(resp.data[1]) == pytest.approx(30.0)
        assert resp.data[2] == 0x01  # OVER_TEMP_WARN
        assert resp.data[3] == 1

    def test_tsm_degraded_emits_fault_sentinel(self) -> None:
        tsm = TemperatureSensorModule(initial_state=SlaveOperatingState.DEGRADED)
        resp = tsm.handle_header_request(LINHeader.from_frame_id(0x20))
        assert resp is not None
        assert resp.data[0] == TemperatureSensorModule.SENSOR_FAULT_SENTINEL
        assert resp.data[2] == 0x02


class TestDoorControlModuleAndStates:
    """DCM actuator logic, operating states, and diagnostic sleep/wakeup."""

    def test_dcm_locks_and_moves_window_incrementally(self) -> None:
        dcm = DoorControlModule()
        dcm.set_door_ajar(0b0010)
        cmd = LINFrame.build(0x30, [int(LockCommand.LOCK), 12, 1])
        assert dcm.handle_master_frame(cmd) is True

        r1 = dcm.handle_header_request(LINHeader.from_frame_id(0x31))
        r2 = dcm.handle_header_request(LINHeader.from_frame_id(0x31))
        r3 = dcm.handle_header_request(LINHeader.from_frame_id(0x31))
        assert r1 is not None and r1.data[2] == 5
        assert r2 is not None and r2.data[2] == 10
        assert r3 is not None and r3.data == bytes([0b0010, 0x11, 12, 0x00])

    def test_sleep_offline_and_diagnostic_wakeup(self) -> None:
        dcm = DoorControlModule()
        # Diagnostic Go-To-Sleep (0x3C with byte0=0x00)
        sleep_frame = LINFrame.build(0x3C, [0x00, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF])
        assert dcm.handle_master_frame(sleep_frame) is True
        assert dcm.state == SlaveOperatingState.SLEEP
        assert dcm.handle_header_request(LINHeader.from_frame_id(0x31)) is None

        # Diagnostic Wakeup (0x3C with byte0=0xFF)
        wake_frame = LINFrame.build(0x3C, [0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF])
        assert dcm.handle_master_frame(wake_frame) is True
        assert dcm.state == SlaveOperatingState.ACTIVE
        assert dcm.handle_header_request(LINHeader.from_frame_id(0x31)) is not None

        # Offline ignores everything
        dcm.set_state(SlaveOperatingState.OFFLINE)
        assert dcm.handle_header_request(LINHeader.from_frame_id(0x31)) is None
        assert dcm.handle_master_frame(wake_frame) is False

    def test_slave_rejects_corrupted_header_pid_and_wrong_dlc(self) -> None:
        lcm = LightingControlModule()
        bad_header = LINHeader(pid=compute_pid(0x11) ^ 0x40)
        assert lcm.handle_header_request(bad_header, sim_time_ms=1.0) is None
        assert len(lcm.invalid_requests) == 1

        wrong_dlc_frame = LINFrame.build(0x10, [0x01, 0x50])  # expected 4 bytes
        assert lcm.handle_master_frame(wrong_dlc_frame, sim_time_ms=2.0) is False
        assert len(lcm.invalid_requests) == 2
