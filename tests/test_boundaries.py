"""Boundary-value tests across LIN protocol, ECUs, schedules, and simulation."""

import pytest

from communication import TransactionStatus
from master import ScheduleEntry
from communication.types import FrameDirection
from protocol import (
    ChecksumType,
    InvalidDataLengthError,
    InvalidFrameIDError,
    LINFrame,
    LINVersion,
    compute_pid,
    select_checksum_type,
)
from slaves import (
    DoorControlModule,
    HeadlightMode,
    LightingControlModule,
    LockCommand,
    TemperatureSensorModule,
    decode_temperature_c,
    encode_temperature_c,
)


class TestBoundaryValues:
    """Boundary-value verification across protocol and virtual ECU domains."""

    @pytest.mark.parametrize(
        ("frame_id", "expected_type"),
        [
            (0x00, ChecksumType.ENHANCED),
            (0x3B, ChecksumType.ENHANCED),
            (0x3C, ChecksumType.CLASSIC),
            (0x3D, ChecksumType.CLASSIC),
            (0x3E, ChecksumType.CLASSIC),
            (0x3F, ChecksumType.CLASSIC),
        ],
    )
    def test_lin2_checksum_boundary_ids(self, frame_id: int, expected_type: ChecksumType) -> None:
        assert select_checksum_type(frame_id, LINVersion.LIN_2_2) == expected_type
        frame = LINFrame.build(frame_id, [0x00], lin_version=LINVersion.LIN_2_2)
        assert frame.checksum_type == expected_type

    @pytest.mark.parametrize("frame_id", [-1, 0x40])
    def test_frame_id_out_of_bounds(self, frame_id: int) -> None:
        with pytest.raises(InvalidFrameIDError):
            compute_pid(frame_id)

    @pytest.mark.parametrize("dlc", [0, 9])
    def test_schedule_entry_dlc_out_of_bounds(self, dlc: int) -> None:
        with pytest.raises(InvalidDataLengthError):
            ScheduleEntry(0x10, FrameDirection.MASTER_TO_SLAVE, dlc, 10.0)

    def test_schedule_entry_non_positive_timing_rejected(self) -> None:
        with pytest.raises(ValueError):
            ScheduleEntry(0x10, FrameDirection.MASTER_TO_SLAVE, 4, 0.0)
        with pytest.raises(ValueError):
            ScheduleEntry(0x10, FrameDirection.MASTER_TO_SLAVE, 4, 10.0, response_timeout_ms=0.0)

    @pytest.mark.parametrize("temp_c", [-45.0, -40.0, 0.0, 85.0, 100.0])
    def test_temperature_clamping_boundaries(self, temp_c: float) -> None:
        raw = encode_temperature_c(temp_c)
        assert 0 <= raw <= 250
        decoded = decode_temperature_c(raw)
        assert -40.0 <= decoded <= 85.0

    def test_lcm_and_dcm_valid_and_invalid_signal_boundaries(self) -> None:
        lcm = LightingControlModule()
        assert lcm.handle_master_frame(LINFrame.build(0x10, [0, 0, 0, 0])) is True
        assert lcm.handle_master_frame(LINFrame.build(0x10, [int(HeadlightMode.AUTO), 100, 0x03, 0])) is True
        assert lcm.handle_master_frame(LINFrame.build(0x10, [5, 100, 0, 0])) is False
        assert lcm.handle_master_frame(LINFrame.build(0x10, [0, 101, 0, 0])) is False

        dcm = DoorControlModule()
        assert dcm.handle_master_frame(LINFrame.build(0x30, [int(LockCommand.NO_ACTION), 0, 0])) is True
        assert dcm.handle_master_frame(LINFrame.build(0x30, [int(LockCommand.LOCK), 100, 1])) is True
        assert dcm.handle_master_frame(LINFrame.build(0x30, [3, 50, 0])) is False
        assert dcm.handle_master_frame(LINFrame.build(0x30, [1, 101, 0])) is False
        assert dcm.handle_master_frame(LINFrame.build(0x30, [1, 50, 2])) is False

    def test_tsm_over_temp_threshold_exact_boundary(self) -> None:
        tsm = TemperatureSensorModule(
            initial_cabin_c=55.0,
            initial_ambient_c=20.0,
            over_temp_threshold_c=55.0,
            auto_drift=False,
        )
        assert tsm.get_status_summary()["over_temp"] is True
        tsm.set_temperatures(54.5, 20.0)
        assert tsm.get_status_summary()["over_temp"] is False
