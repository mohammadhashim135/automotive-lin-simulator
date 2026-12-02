"""Integration tests for main.py CLI entrypoint."""

from pathlib import Path

from main import main, run_demo_simulation


def test_cli_demo_simulation_writes_logs(tmp_path: Path) -> None:
    snap = run_demo_simulation(cycles=2, inject_demo_faults=True, log_dir=tmp_path, prefix="test_")
    assert snap["master_stats"]["slots_executed"] == 24  # 2*5 + 1*4 + 2*5
    assert snap["master_stats"]["total_errors"] == 6
    assert snap["fault_events_count"] == 7
    assert (tmp_path / "test_lin_bus.log").exists()
    assert (tmp_path / "test_lin_bus.jsonl").exists()
    assert (tmp_path / "test_faults.jsonl").exists()


def test_cli_simulate_no_faults() -> None:
    rc = main(["simulate", "--cycles", "1", "--no-faults"])
    assert rc == 0
