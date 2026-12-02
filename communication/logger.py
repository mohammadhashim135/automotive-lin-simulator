"""Communication logging for virtual LIN bus transactions."""

import json
import logging
from pathlib import Path

from communication.types import BusTransaction

logger = logging.getLogger(__name__)


class CommLogger:
    """Logs LIN bus transactions to JSONL and/or human-readable .log files."""

    def __init__(
        self,
        jsonl_path: str | Path | None = None,
        text_log_path: str | Path | None = None,
    ) -> None:
        self.jsonl_path = Path(jsonl_path) if jsonl_path else None
        self.text_log_path = Path(text_log_path) if text_log_path else None
        if self.jsonl_path:
            self.jsonl_path.parent.mkdir(parents=True, exist_ok=True)
        if self.text_log_path:
            self.text_log_path.parent.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def format_transaction(tx: BusTransaction) -> str:
        """Format a BusTransaction into a readable automotive bus trace line."""
        chk_str = f"0x{tx.checksum:02X}" if tx.checksum is not None else "--"
        err_suffix = f" | ERR={tx.error_detail}" if tx.error_detail else ""
        return (
            f"[{tx.sim_time_ms:9.2f} ms] #{tx.sequence_id:04d} "
            f"[{tx.schedule_name}] ID=0x{tx.frame_id:02X} PID=0x{tx.pid:02X} "
            f"{tx.direction.value:15s} PUB={tx.publisher:25s} "
            f"DATA=[{tx.data_hex():23s}] CHK={chk_str}({tx.checksum_type.value[:3]}) "
            f"STATUS={tx.status.value}{err_suffix}"
        )

    def log(self, tx: BusTransaction) -> None:
        """Persist transaction to configured log targets."""
        line = self.format_transaction(tx)
        logger.debug(line)
        if self.jsonl_path:
            with self.jsonl_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(tx.to_dict()) + "\n")
        if self.text_log_path:
            with self.text_log_path.open("a", encoding="utf-8") as fh:
                fh.write(line + "\n")
