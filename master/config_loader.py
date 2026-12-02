"""JSON configuration loaders for LIN network and schedule tables."""

import json
from pathlib import Path
from typing import Any

from communication.types import FrameDirection
from master.schedule import ScheduleEntry, ScheduleManager, ScheduleTable
from protocol.constants import DEFAULT_BAUD_RATE, ChecksumType, LINVersion


def parse_frame_id(raw_id: int | str) -> int:
    """Parse an integer or hex string frame ID (e.g. '0x10' or 16)."""
    if isinstance(raw_id, int) and not isinstance(raw_id, bool):
        return raw_id
    if isinstance(raw_id, str):
        return int(raw_id.strip(), 0)
    raise ValueError(f"Invalid frame_id format: {raw_id!r}")


def load_schedule_manager(config_path: str | Path) -> ScheduleManager:
    """Load and validate ScheduleTable definitions from a JSON file."""
    path = Path(config_path)
    raw: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))

    tables_raw = raw.get("tables")
    if not isinstance(tables_raw, list) or not tables_raw:
        raise ValueError(f"Schedule config {path} must define a non-empty 'tables' list")

    tables: list[ScheduleTable] = []
    for tbl in tables_raw:
        lin_ver = LINVersion(tbl.get("lin_version", LINVersion.LIN_2_2.value))
        baud_rate = int(tbl.get("baud_rate", DEFAULT_BAUD_RATE))
        entries: list[ScheduleEntry] = []
        for item in tbl.get("entries", []):
            chk_raw = item.get("checksum_type")
            entries.append(
                ScheduleEntry(
                    frame_id=parse_frame_id(item["frame_id"]),
                    direction=FrameDirection(item["direction"]),
                    dlc=int(item["dlc"]),
                    slot_ms=float(item.get("slot_ms", 10.0)),
                    name=str(item.get("name", "")),
                    checksum_type=ChecksumType(chk_raw) if chk_raw else None,
                    response_timeout_ms=(
                        float(item["response_timeout_ms"])
                        if item.get("response_timeout_ms") is not None
                        else None
                    ),
                    enabled=bool(item.get("enabled", True)),
                )
            )
        tables.append(
            ScheduleTable(
                name=str(tbl["name"]),
                entries=entries,
                lin_version=lin_ver,
                baud_rate=baud_rate,
            )
        )

    active_name = raw.get("active_table")
    return ScheduleManager(tables=tables, active_name=active_name)


def load_network_config(config_path: str | Path) -> dict[str, Any]:
    """Load network configuration JSON and parse default master TX buffers."""
    path = Path(config_path)
    raw: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    if "network_name" not in raw or "slaves" not in raw:
        raise ValueError(f"Network config {path} missing required keys ('network_name', 'slaves')")
    parsed_tx: dict[int, bytes] = {}
    for fid_key, payload_list in raw.get("default_master_tx", {}).items():
        parsed_tx[parse_frame_id(fid_key)] = bytes(int(b) for b in payload_list)
    raw["parsed_default_master_tx"] = parsed_tx
    return raw
