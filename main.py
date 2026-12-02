"""CLI entrypoint for the Automotive LIN Communication & ECU Testing Simulator."""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
import subprocess
import sys

from communication import CommLogger
from faults import FaultType
from reports import run_pytest_and_generate_reports
from simulation import SimulationEngine
from slaves import HeadlightMode, LockCommand

PROJECT_ROOT = Path(__file__).resolve().parent
CONFIG_DIR = PROJECT_ROOT / "config"
LOGS_DIR = PROJECT_ROOT / "logs"
REPORTS_DIR = PROJECT_ROOT / "reports"


def run_demo_simulation(
    cycles: int = 3,
    inject_demo_faults: bool = True,
    log_dir: Path = LOGS_DIR,
    prefix: str = "",
) -> dict[str, object]:
    """Run a realistic end-to-end LIN simulation scenario and write logs."""
    engine = SimulationEngine.from_config_dir(CONFIG_DIR)

    # Configure realistic vehicle state commands
    engine.set_lighting_command(HeadlightMode.LOW_BEAM, 85, hazard=False, dome=True)
    engine.set_door_command(LockCommand.LOCK, 25, child_lock=True)
    engine.set_environment_temps(cabin_c=23.5, ambient_c=16.0)

    # Phase A: Clean cycles on Normal_Operation
    engine.run_cycles(cycles)

    # Phase B: Switch to Diagnostic_Check (demonstrates 0x3C Classic checksum)
    engine.set_active_schedule("Diagnostic_Check")
    engine.run_cycles(1)

    # Phase C: Switch back to Normal_Operation and inject representative faults
    engine.set_active_schedule("Normal_Operation")
    if inject_demo_faults:
        engine.inject_fault(FaultType.MISSING_SLAVE_RESPONSE, frame_id=0x20, count=1)
        engine.inject_fault(FaultType.INCORRECT_CHECKSUM, frame_id=0x11, count=1)
        engine.inject_fault(FaultType.INVALID_PID, frame_id=0x10, count=1)
        engine.inject_fault(
            FaultType.INCORRECT_FRAME_LENGTH,
            frame_id=0x31,
            count=1,
            params={"forced_dlc": 2},
        )
        engine.inject_fault(
            FaultType.COMMUNICATION_TIMEOUT,
            frame_id=0x20,
            count=1,
            params={"delay_ms": 30.0},
        )
        engine.inject_fault(FaultType.INVALID_PAYLOAD, frame_id=0x30, count=1)
        engine.run_cycles(2)
        engine.bus.send_unsolicited_slave_response(
            slave_name=engine.dcm.name,
            frame_id=0x31,
            data=[0x00, 0x01, 0x19, 0x00],
            sim_time_ms=engine.sim_time_ms,
        )

    # Write formatted logs
    log_dir.mkdir(parents=True, exist_ok=True)
    bus_txt_path = log_dir / f"{prefix}lin_bus.log"
    bus_jsonl_path = log_dir / f"{prefix}lin_bus.jsonl"
    faults_jsonl_path = log_dir / f"{prefix}faults.jsonl"

    bus_txt_path.write_text(
        "\n".join(CommLogger.format_transaction(tx) for tx in engine.bus.transactions) + "\n",
        encoding="utf-8",
    )
    bus_jsonl_path.write_text(
        "\n".join(json.dumps(tx.to_dict()) for tx in engine.bus.transactions) + "\n",
        encoding="utf-8",
    )
    faults_jsonl_path.write_text(
        "\n".join(json.dumps(ev.to_dict()) for ev in engine.bus.fault_log.events) + "\n",
        encoding="utf-8",
    )
    return engine.get_snapshot()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Automotive LIN Communication & ECU Testing Simulator"
    )
    sub = parser.add_subparsers(dest="command", required=False)

    sim_parser = sub.add_parser("simulate", help="Run a CLI LIN simulation scenario")
    sim_parser.add_argument("--cycles", type=int, default=3, help="Initial clean cycles")
    sim_parser.add_argument(
        "--no-faults",
        action="store_true",
        help="Run without injecting demonstration faults",
    )

    sub.add_parser("generate-samples", help="Generate sample bus & fault logs into logs/")
    sub.add_parser("test-report", help="Run pytest suite and generate reports into reports/")
    sub.add_parser("dashboard", help="Launch the Streamlit LIN monitoring dashboard")

    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    cmd = args.command or "simulate"
    if cmd == "simulate":
        snap = run_demo_simulation(
            cycles=args.cycles,
            inject_demo_faults=not args.no_faults,
        )
        print(json.dumps(snap, indent=2))
        return 0

    if cmd == "generate-samples":
        snap = run_demo_simulation(cycles=3, inject_demo_faults=True, prefix="sample_")
        print("Generated sample logs in logs/:")
        print(json.dumps(snap, indent=2))
        return 0

    if cmd == "test-report":
        summary = run_pytest_and_generate_reports(PROJECT_ROOT, REPORTS_DIR)
        print(json.dumps({k: v for k, v in summary.items() if k != "tests"}, indent=2))
        return int(summary["exit_code"])

    if cmd == "dashboard":
        app_path = PROJECT_ROOT / "dashboard" / "app.py"
        return subprocess.call([sys.executable, "-m", "streamlit", "run", str(app_path)])

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
