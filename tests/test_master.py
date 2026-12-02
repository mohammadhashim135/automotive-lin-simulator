"""Phase 3 tests: LIN Master node, schedule tables, and error tracking."""

import pytest

from communication.types import BusTransaction, FrameDirection, TransactionStatus
from master import (
    LINMaster,
    MasterState,
    ScheduleEntry,
    ScheduleManager,
    ScheduleTable,
)
from protocol import ChecksumType, LINHeader, LINVersion, compute_checksum


class FakeBus:
    """Deterministic stub bus for isolated LINMaster unit testing."""

    def __init__(self, status_sequence: list[TransactionStatus] | None = None) -> None:
        self.calls: list[dict[str, object]] = []
        self._statuses = list(status_sequence or [TransactionStatus.OK])
        self._seq = 0

    def execute_slot(
        self,
        header: LINHeader,
        direction: FrameDirection,
        expected_dlc: int,
        checksum_type: ChecksumType,
        response_timeout_ms: float,
        sim_time_ms: float,
        schedule_name: str,
        lin_version: LINVersion,
        master_data: bytes | None = None,
    ) -> BusTransaction:
        self._seq += 1
        status = self._statuses[(self._seq - 1) % len(self._statuses)]
        self.calls.append(
            {
                "frame_id": header.frame_id,
                "pid": header.pid,
                "direction": direction,
                "expected_dlc": expected_dlc,
                "checksum_type": checksum_type,
                "response_timeout_ms": response_timeout_ms,
                "sim_time_ms": sim_time_ms,
                "schedule_name": schedule_name,
                "master_data": master_data,
            }
        )
        data = master_data if direction == FrameDirection.MASTER_TO_SLAVE else bytes([0x11] * expected_dlc)
        if status == TransactionStatus.TIMEOUT:
            data = None
            chk = None
        else:
            chk = compute_checksum(header.pid, data, checksum_type) if data else None
        return BusTransaction(
            sequence_id=self._seq,
            timestamp_iso="2026-12-02T00:00:00+00:00",
            sim_time_ms=sim_time_ms,
            schedule_name=schedule_name,
            frame_id=header.frame_id,
            pid=header.pid,
            direction=direction,
            publisher="LIN_Master" if direction == FrameDirection.MASTER_TO_SLAVE else "MockSlave",
            data=data,
            checksum=chk,
            checksum_type=checksum_type,
            status=status,
            response_time_ms=1.5 if status == TransactionStatus.OK else response_timeout_ms + 1.0,
            error_detail="" if status == TransactionStatus.OK else f"Simulated {status.value}",
        )


class TestScheduleModels:
    """ScheduleTable and ScheduleManager tests."""

    def test_schedule_table_round_robin_skips_disabled(self) -> None:
        table = ScheduleTable(
            name="Test",
            entries=[
                ScheduleEntry(0x10, FrameDirection.MASTER_TO_SLAVE, 4, 10.0, "LightingCmd"),
                ScheduleEntry(0x20, FrameDirection.SLAVE_TO_MASTER, 4, 10.0, "TempStatus", enabled=False),
                ScheduleEntry(0x31, FrameDirection.SLAVE_TO_MASTER, 4, 15.0, "DoorStatus"),
            ],
        )
        assert table.total_cycle_ms() == pytest.approx(25.0)
        assert [table.next_entry().frame_id for _ in range(4)] == [0x10, 0x31, 0x10, 0x31]
        table.reset_cursor()
        assert table.next_entry().frame_id == 0x10

    def test_schedule_manager_switches_tables_and_checksum_types(self) -> None:
        t1 = ScheduleTable(
            name="Normal",
            entries=[ScheduleEntry(0x10, FrameDirection.MASTER_TO_SLAVE, 4, 10.0)],
            lin_version=LINVersion.LIN_2_2,
        )
        t2 = ScheduleTable(
            name="Diag",
            entries=[ScheduleEntry(0x3C, FrameDirection.MASTER_TO_SLAVE, 8, 20.0)],
            lin_version=LINVersion.LIN_2_2,
        )
        mgr = ScheduleManager([t1, t2], active_name="Normal")
        assert mgr.active_name == "Normal"
        assert mgr.active_table.entries[0].resolve_checksum_type(LINVersion.LIN_2_2) == ChecksumType.ENHANCED
        mgr.set_active_table("Diag")
        assert mgr.active_name == "Diag"
        assert mgr.active_table.entries[0].resolve_checksum_type(LINVersion.LIN_2_2) == ChecksumType.CLASSIC


class TestLINMaster:
    """LINMaster communication, caching, and error recording tests."""

    def test_master_executes_schedule_and_caches_rx(self) -> None:
        bus = FakeBus([TransactionStatus.OK, TransactionStatus.OK])
        table = ScheduleTable(
            name="Main",
            entries=[
                ScheduleEntry(0x10, FrameDirection.MASTER_TO_SLAVE, 4, 10.0, "LightCmd"),
                ScheduleEntry(0x20, FrameDirection.SLAVE_TO_MASTER, 4, 10.0, "TempStatus"),
            ],
        )
        master = LINMaster.from_single_table(bus, table)
        master.set_tx_payload(0x10, [0x02, 0x64, 0x01, 0x00])

        tx1 = master.step(0.0)
        tx2 = master.step(10.0)

        assert master.state == MasterState.RUNNING
        assert tx1 is not None and tx1.frame_id == 0x10
        assert bus.calls[0]["master_data"] == bytes([0x02, 0x64, 0x01, 0x00])
        assert tx2 is not None and tx2.frame_id == 0x20
        assert master.get_rx_payload(0x20) == bytes([0x11, 0x11, 0x11, 0x11])
        assert master.stats.frames_ok == 2
        assert master.stats.total_errors == 0

    def test_master_records_timeout_and_protocol_errors(self) -> None:
        bus = FakeBus(
            [
                TransactionStatus.TIMEOUT,
                TransactionStatus.CHECKSUM_ERROR,
                TransactionStatus.PID_ERROR,
                TransactionStatus.LENGTH_ERROR,
                TransactionStatus.UNEXPECTED_RESPONSE,
            ]
        )
        table = ScheduleTable(
            name="ErrTable",
            entries=[ScheduleEntry(0x20, FrameDirection.SLAVE_TO_MASTER, 4, 10.0)],
        )
        master = LINMaster.from_single_table(bus, table)
        for idx in range(5):
            master.step(idx * 10.0)

        assert master.stats.slots_executed == 5
        assert master.stats.frames_ok == 0
        assert master.stats.timeouts == 1
        assert master.stats.checksum_errors == 1
        assert master.stats.pid_errors == 1
        assert master.stats.length_errors == 1
        assert master.stats.unexpected_responses == 1
        assert master.stats.total_errors == 5
        assert len(master.error_history) == 5

        master.reset()
        assert master.state == MasterState.STOPPED
        assert master.stats.slots_executed == 0
        assert master.error_history == []
        assert master.rx_cache == {}

    def test_master_pause_stops_stepping(self) -> None:
        bus = FakeBus()
        table = ScheduleTable(
            name="Main",
            entries=[ScheduleEntry(0x10, FrameDirection.MASTER_TO_SLAVE, 4, 10.0)],
        )
        master = LINMaster.from_single_table(bus, table)
        master.start()
        master.pause()
        assert master.step(0.0) is None
        assert master.stats.slots_executed == 0
