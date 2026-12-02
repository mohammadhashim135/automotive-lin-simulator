"""Simulation orchestration engine coordinating master, slaves, bus, and faults."""

from enum import Enum
from pathlib import Path

from communication import BusTransaction, CommLogger, VirtualLINBus
from faults import FaultInjector, FaultLog, FaultRule, FaultType
from master import LINMaster, ScheduleManager, load_network_config, load_schedule_manager
from slaves import (
    DoorControlModule,
    HeadlightMode,
    LightingControlModule,
    LockCommand,
    SlaveOperatingState,
    TemperatureSensorModule,
)


class SimulationState(str, Enum):
    """Lifecycle state of the LIN network simulation."""

    STOPPED = "STOPPED"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"


class SimulationEngine:
    """High-level orchestrator for the software-based LIN network simulation."""

    def __init__(
        self,
        master: LINMaster,
        bus: VirtualLINBus,
        lcm: LightingControlModule,
        tsm: TemperatureSensorModule,
        dcm: DoorControlModule,
        default_tx_buffers: dict[int, bytes] | None = None,
    ) -> None:
        self.master = master
        self.bus = bus
        self.lcm = lcm
        self.tsm = tsm
        self.dcm = dcm
        self._default_tx_buffers = dict(default_tx_buffers or {})
        self.state = SimulationState.STOPPED
        self.sim_time_ms = 0.0
        self.step_count = 0

        for fid, payload in self._default_tx_buffers.items():
            self.master.set_tx_payload(fid, payload)

    @classmethod
    def from_config_dir(
        cls,
        config_dir: str | Path = "config",
        log_dir: str | Path | None = None,
    ) -> "SimulationEngine":
        """Construct a ready-to-run SimulationEngine from JSON config files."""
        cfg_path = Path(config_dir)
        schedule_mgr: ScheduleManager = load_schedule_manager(cfg_path / "schedule_tables.json")
        net_cfg = load_network_config(cfg_path / "network_config.json")

        default_schedule = net_cfg.get("default_schedule")
        if default_schedule and default_schedule in schedule_mgr.table_names():
            schedule_mgr.set_active_table(default_schedule)

        fault_injector = FaultInjector()
        fault_log = FaultLog(Path(log_dir) / "faults.jsonl" if log_dir else None)
        comm_logger = (
            CommLogger(
                jsonl_path=Path(log_dir) / "lin_bus.jsonl",
                text_log_path=Path(log_dir) / "lin_bus.log",
            )
            if log_dir
            else None
        )
        bus = VirtualLINBus(
            fault_injector=fault_injector,
            fault_log=fault_log,
            comm_logger=comm_logger,
        )

        # Instantiate virtual ECUs
        lcm = LightingControlModule()
        tsm = TemperatureSensorModule()
        dcm = DoorControlModule()

        # Apply optional temperature config overrides
        for slave_cfg in net_cfg.get("slaves", []):
            if slave_cfg.get("type") == "TemperatureSensorModule":
                tsm = TemperatureSensorModule(
                    name=str(slave_cfg.get("name", "Temperature_Sensor_Module")),
                    nad=int(str(slave_cfg.get("nad", "0x02")), 0),
                    initial_cabin_c=float(slave_cfg.get("initial_cabin_c", 22.5)),
                    initial_ambient_c=float(slave_cfg.get("initial_ambient_c", 18.0)),
                    over_temp_threshold_c=float(slave_cfg.get("over_temp_threshold_c", 55.0)),
                )

        bus.register_slave(lcm)
        bus.register_slave(tsm)
        bus.register_slave(dcm)

        master = LINMaster(bus=bus, schedule_manager=schedule_mgr)
        default_tx = net_cfg.get("parsed_default_master_tx", {})
        return cls(
            master=master,
            bus=bus,
            lcm=lcm,
            tsm=tsm,
            dcm=dcm,
            default_tx_buffers=default_tx,
        )

    def start(self) -> None:
        """Start or resume the simulation."""
        self.state = SimulationState.RUNNING
        self.master.start()

    def pause(self) -> None:
        """Pause the simulation without resetting state."""
        self.state = SimulationState.PAUSED
        self.master.pause()

    def stop(self) -> None:
        """Stop the simulation."""
        self.state = SimulationState.STOPPED
        self.master.stop()

    def reset(self) -> None:
        """Reset clock, master, bus, fault logs, and all slave ECUs."""
        self.state = SimulationState.STOPPED
        self.sim_time_ms = 0.0
        self.step_count = 0
        self.bus.reset(clear_fault_log=True)
        self.master.reset()
        for fid, payload in self._default_tx_buffers.items():
            self.master.set_tx_payload(fid, payload)

    def step(self) -> BusTransaction | None:
        """Execute a single schedule slot and advance the virtual simulation clock."""
        if self.state == SimulationState.PAUSED:
            return None
        if self.state == SimulationState.STOPPED:
            self.start()

        table = self.master.schedule_manager.active_table
        entry = table.next_entry()
        if entry is None:
            return None

        tx = self.master.execute_entry(entry, self.sim_time_ms)
        self.sim_time_ms += entry.slot_ms
        self.step_count += 1
        return tx

    def run_steps(self, num_steps: int) -> list[BusTransaction]:
        """Run a fixed number of deterministic schedule slots."""
        if num_steps < 0:
            raise ValueError(f"num_steps must be non-negative, got {num_steps}")
        if self.state == SimulationState.PAUSED:
            self.start()
        results: list[BusTransaction] = []
        for _ in range(num_steps):
            tx = self.step()
            if tx is not None:
                results.append(tx)
        return results

    def run_cycles(self, num_cycles: int) -> list[BusTransaction]:
        """Run N complete schedule table cycles."""
        if num_cycles < 0:
            raise ValueError(f"num_cycles must be non-negative, got {num_cycles}")
        enabled_count = len(self.master.schedule_manager.active_table.enabled_entries())
        return self.run_steps(num_cycles * enabled_count)

    def set_active_schedule(self, name: str) -> None:
        """Switch active master schedule table."""
        self.master.schedule_manager.set_active_table(name)

    def set_lighting_command(
        self,
        mode: HeadlightMode,
        brightness_pct: int,
        hazard: bool = False,
        dome: bool = False,
    ) -> None:
        """Update Master TX payload for Lighting Control Module (0x10)."""
        flags = (0x01 if hazard else 0x00) | (0x02 if dome else 0x00)
        self.master.set_tx_payload(
            LightingControlModule.CMD_FRAME_ID,
            bytes([int(mode), brightness_pct & 0xFF, flags, 0x00]),
        )

    def set_door_command(
        self,
        lock_cmd: LockCommand,
        window_target_pct: int,
        child_lock: bool = False,
    ) -> None:
        """Update Master TX payload for Door Control Module (0x30)."""
        self.master.set_tx_payload(
            DoorControlModule.CMD_FRAME_ID,
            bytes([int(lock_cmd), window_target_pct & 0xFF, 1 if child_lock else 0]),
        )

    def set_environment_temps(self, cabin_c: float, ambient_c: float) -> None:
        """Update simulated cabin and ambient temperatures on TSM."""
        self.tsm.set_temperatures(cabin_c, ambient_c)

    def set_slave_state(self, slave_name: str, state: SlaveOperatingState) -> None:
        """Change operating state of a registered slave ECU."""
        self.bus.get_slave(slave_name).set_state(state)

    def inject_fault(
        self,
        fault_type: FaultType,
        frame_id: int | None = None,
        target_node: str | None = None,
        count: int | None = 1,
        params: dict[str, object] | None = None,
    ) -> FaultRule:
        """Inject a fault rule into the virtual bus."""
        return self.bus.fault_injector.inject_fault(
            fault_type=fault_type,
            frame_id=frame_id,
            target_node=target_node,
            count=count,
            params=params,
        )

    def clear_fault_rules(self) -> None:
        """Clear pending fault injection rules."""
        self.bus.fault_injector.clear_rules()

    def get_snapshot(self) -> dict[str, object]:
        """Return a complete state snapshot for CLI or Streamlit UI."""
        return {
            "simulation_state": self.state.value,
            "sim_time_ms": round(self.sim_time_ms, 2),
            "step_count": self.step_count,
            "active_schedule": self.master.schedule_manager.active_name,
            "master_state": self.master.state.value,
            "master_stats": {
                "slots_executed": self.master.stats.slots_executed,
                "frames_ok": self.master.stats.frames_ok,
                "timeouts": self.master.stats.timeouts,
                "checksum_errors": self.master.stats.checksum_errors,
                "pid_errors": self.master.stats.pid_errors,
                "length_errors": self.master.stats.length_errors,
                "unexpected_responses": self.master.stats.unexpected_responses,
                "payload_errors": self.master.stats.payload_errors,
                "total_errors": self.master.stats.total_errors,
            },
            "slaves": [slave.get_status_summary() for slave in self.bus.slaves],
            "active_fault_rules": len(self.bus.fault_injector.active_rules()),
            "fault_events_count": len(self.bus.fault_log.events),
        }
