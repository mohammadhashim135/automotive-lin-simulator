"""Phase 5 tests: Schedule table JSON configs and ScheduleManager loader."""

from pathlib import Path
import json

import pytest

from master.config_loader import load_network_config, load_schedule_manager, parse_frame_id
from protocol import ChecksumType, LINVersion


CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"


class TestScheduleAndNetworkConfig:
    """Verify bundled JSON configs load cleanly and enforce protocol rules."""

    def test_load_bundled_schedule_tables(self) -> None:
        mgr = load_schedule_manager(CONFIG_DIR / "schedule_tables.json")
        assert mgr.active_name == "Normal_Operation"
        assert set(mgr.table_names()) == {
            "Normal_Operation",
            "Fast_Sensor_Poll",
            "Diagnostic_Check",
        }
        normal = mgr.get_table("Normal_Operation")
        assert len(normal.entries) == 5
        assert normal.total_cycle_ms() == pytest.approx(60.0)

        diag = mgr.set_active_table("Diagnostic_Check")
        assert diag.entries[0].frame_id == 0x3C
        assert diag.entries[0].resolve_checksum_type(LINVersion.LIN_2_2) == ChecksumType.CLASSIC

    def test_load_bundled_network_config(self) -> None:
        cfg = load_network_config(CONFIG_DIR / "network_config.json")
        assert cfg["baud_rate"] == 19200
        assert len(cfg["slaves"]) == 3
        tx = cfg["parsed_default_master_tx"]
        assert tx[0x10] == bytes([2, 75, 0, 0])
        assert tx[0x30] == bytes([2, 0, 0])

    def test_parse_frame_id_formats(self) -> None:
        assert parse_frame_id("0x10") == 16
        assert parse_frame_id(32) == 32
        with pytest.raises(ValueError):
            parse_frame_id(True)

    def test_invalid_schedule_config_raises(self, tmp_path: Path) -> None:
        bad_file = tmp_path / "bad_schedules.json"
        bad_file.write_text(json.dumps({"tables": []}), encoding="utf-8")
        with pytest.raises(ValueError):
            load_schedule_manager(bad_file)
