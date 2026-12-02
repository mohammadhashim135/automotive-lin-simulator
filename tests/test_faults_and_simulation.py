"""Phase 6 tests: Master-slave integration, virtual bus, all 7 fault types, and SimulationEngine."""

from pathlib import Path

import pytest

from communication import TransactionStatus
from faults import FaultType
from simulation import SimulationEngine, SimulationState
from slaves import HeadlightMode, LockCommand, SlaveOperatingState, decode_temperature_c


CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"


class TestMasterSlaveCommunication:
    """End-to-end master-slave communication tests through VirtualLINBus."""

    def test_normal_operation_full_cycle(self) -> None:
        engine = SimulationEngine.from_config_dir(CONFIG_DIR)
        engine.set_lighting_command(HeadlightMode.HIGH_BEAM, 90, hazard=True, dome=True)
        engine.set_door_command(LockCommand.LOCK, 20, child_lock=True)
        engine.set_environment_temps(24.0, 15.5)

        txs = engine.run_cycles(2)
        assert len(txs) == 10  # 5 entries * 2 cycles
        assert all(tx.status == TransactionStatus.OK for tx in txs)
        assert engine.sim_time_ms == pytest.approx(120.0)
        assert engine.master.stats.frames_ok == 10
        assert engine.master.stats.total_errors == 0

        # Verify LCM received command and reported status back to master cache
        lcm_rx = engine.master.get_rx_payload(0x11)
        assert lcm_rx is not None
        assert lcm_rx[0] == int(HeadlightMode.HIGH_BEAM)
        assert lcm_rx[1] == 90
        assert lcm_rx[2] == 0x03

        # Verify TSM telemetry reached master cache
        tsm_rx = engine.master.get_rx_payload(0x20)
        assert tsm_rx is not None
        assert abs(decode_temperature_c(tsm_rx[0]) - 24.0) <= 1.0

        # Verify DCM updated lock & moved window 5% + 5% = 10% across 2 polls
        dcm_rx = engine.master.get_rx_payload(0x31)
        assert dcm_rx is not None
        assert dcm_rx[1] == 0x11
        assert dcm_rx[2] == 10

    def test_diagnostic_schedule_uses_classic_checksum_on_0x3c(self) -> None:
        engine = SimulationEngine.from_config_dir(CONFIG_DIR)
        engine.set_active_schedule("Diagnostic_Check")
        txs = engine.run_cycles(1)
        assert txs[0].frame_id == 0x3C
        assert txs[0].checksum_type.value == "CLASSIC"
        assert all(tx.status == TransactionStatus.OK for tx in txs)


class TestAllSevenFaultModes:
    """Explicit fault injection and detection tests for every required fault type."""

    def test_fault_1_missing_slave_response(self) -> None:
        engine = SimulationEngine.from_config_dir(CONFIG_DIR)
        engine.inject_fault(FaultType.MISSING_SLAVE_RESPONSE, frame_id=0x20, count=1)
        txs = engine.run_cycles(1)
        tsm_tx = next(tx for tx in txs if tx.frame_id == 0x20)
        assert tsm_tx.status == TransactionStatus.TIMEOUT
        assert engine.master.stats.timeouts == 1
        assert engine.bus.fault_log.events[-1].fault_type == FaultType.MISSING_SLAVE_RESPONSE

    def test_fault_2_incorrect_checksum(self) -> None:
        engine = SimulationEngine.from_config_dir(CONFIG_DIR)
        engine.inject_fault(FaultType.INCORRECT_CHECKSUM, frame_id=0x11, count=1)
        txs = engine.run_cycles(1)
        lcm_tx = next(tx for tx in txs if tx.frame_id == 0x11)
        assert lcm_tx.status == TransactionStatus.CHECKSUM_ERROR
        assert engine.master.stats.checksum_errors == 1
        assert engine.bus.fault_log.events[-1].fault_type == FaultType.INCORRECT_CHECKSUM

    def test_fault_3_invalid_pid(self) -> None:
        engine = SimulationEngine.from_config_dir(CONFIG_DIR)
        engine.inject_fault(FaultType.INVALID_PID, frame_id=0x10, count=1)
        txs = engine.run_cycles(1)
        assert txs[0].status == TransactionStatus.PID_ERROR
        assert engine.master.stats.pid_errors == 1
        assert engine.bus.fault_log.events[-1].fault_type == FaultType.INVALID_PID

    def test_fault_4_incorrect_frame_length(self) -> None:
        engine = SimulationEngine.from_config_dir(CONFIG_DIR)
        engine.inject_fault(
            FaultType.INCORRECT_FRAME_LENGTH,
            frame_id=0x31,
            count=1,
            params={"forced_dlc": 2},
        )
        txs = engine.run_cycles(1)
        dcm_tx = next(tx for tx in txs if tx.frame_id == 0x31)
        assert dcm_tx.status == TransactionStatus.LENGTH_ERROR
        assert dcm_tx.data is not None and len(dcm_tx.data) == 2
        assert engine.master.stats.length_errors == 1
        assert engine.bus.fault_log.events[-1].fault_type == FaultType.INCORRECT_FRAME_LENGTH

    def test_fault_5_communication_timeout(self) -> None:
        engine = SimulationEngine.from_config_dir(CONFIG_DIR)
        engine.inject_fault(
            FaultType.COMMUNICATION_TIMEOUT,
            frame_id=0x20,
            count=1,
            params={"delay_ms": 25.0},
        )
        txs = engine.run_cycles(1)
        tsm_tx = next(tx for tx in txs if tx.frame_id == 0x20)
        assert tsm_tx.status == TransactionStatus.TIMEOUT
        assert tsm_tx.response_time_ms > 25.0
        assert engine.master.stats.timeouts == 1
        assert engine.bus.fault_log.events[-1].fault_type == FaultType.COMMUNICATION_TIMEOUT

    def test_fault_6_unexpected_slave_response_and_unsolicited(self) -> None:
        engine = SimulationEngine.from_config_dir(CONFIG_DIR)
        engine.inject_fault(
            FaultType.UNEXPECTED_SLAVE_RESPONSE,
            frame_id=0x10,
            count=1,
            params={"slave_name": "Door_Control_Module"},
        )
        txs = engine.run_cycles(1)
        assert txs[0].status == TransactionStatus.UNEXPECTED_RESPONSE
        assert engine.master.stats.unexpected_responses == 1

        # Also test direct unsolicited transmission without master header
        unsolicited = engine.bus.send_unsolicited_slave_response(
            "Temperature_Sensor_Module", 0x20, [0x80, 0x70, 0x00, 0x01], engine.sim_time_ms
        )
        assert unsolicited.status == TransactionStatus.UNEXPECTED_RESPONSE
        assert len(engine.bus.fault_log.events) == 2

    def test_fault_7_invalid_payload_master_and_slave(self) -> None:
        engine = SimulationEngine.from_config_dir(CONFIG_DIR)
        # Master -> Slave invalid payload on 0x10
        engine.inject_fault(FaultType.INVALID_PAYLOAD, frame_id=0x10, count=1)
        # Slave -> Master invalid payload on 0x20
        engine.inject_fault(FaultType.INVALID_PAYLOAD, frame_id=0x20, count=1)
        txs = engine.run_cycles(1)
        assert txs[0].status == TransactionStatus.PAYLOAD_ERROR
        tsm_tx = next(tx for tx in txs if tx.frame_id == 0x20)
        assert tsm_tx.status == TransactionStatus.PAYLOAD_ERROR
        assert engine.master.stats.payload_errors == 2


class TestLifecycleAndLogging:
    """SimulationEngine lifecycle, offline slave timeout, and file logging tests."""

    def test_offline_slave_causes_natural_timeout_until_restored(self) -> None:
        engine = SimulationEngine.from_config_dir(CONFIG_DIR)
        engine.set_slave_state("Temperature_Sensor_Module", SlaveOperatingState.OFFLINE)
        txs = engine.run_cycles(1)
        tsm_tx = next(tx for tx in txs if tx.frame_id == 0x20)
        assert tsm_tx.status == TransactionStatus.TIMEOUT

        engine.set_slave_state("Temperature_Sensor_Module", SlaveOperatingState.ACTIVE)
        txs2 = engine.run_cycles(1)
        tsm_tx2 = next(tx for tx in txs2 if tx.frame_id == 0x20)
        assert tsm_tx2.status == TransactionStatus.OK

    def test_pause_reset_and_disk_logging(self, tmp_path: Path) -> None:
        log_dir = tmp_path / "logs"
        engine = SimulationEngine.from_config_dir(CONFIG_DIR, log_dir=log_dir)
        engine.run_steps(3)
        assert engine.step_count == 3
        engine.pause()
        assert engine.state == SimulationState.PAUSED
        assert engine.step() is None

        engine.inject_fault(FaultType.INCORRECT_CHECKSUM, frame_id=0x11, count=1)
        engine.start()
        engine.run_cycles(1)

        assert (log_dir / "lin_bus.jsonl").exists()
        assert (log_dir / "lin_bus.log").exists()
        assert (log_dir / "faults.jsonl").exists()

        engine.reset()
        assert engine.state == SimulationState.STOPPED
        assert engine.sim_time_ms == 0.0
        assert engine.step_count == 0
        assert engine.bus.transactions == []
        assert engine.bus.fault_log.events == []
