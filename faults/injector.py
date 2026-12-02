"""Fault injection controller and timestamped fault logger."""

from datetime import datetime, timezone
import json
import logging
from pathlib import Path

from faults.models import FaultEvent, FaultRule, FaultType

logger = logging.getLogger(__name__)


class FaultLog:
    """Maintains an in-memory and optional JSONL disk log of fault events."""

    def __init__(self, jsonl_path: str | Path | None = None) -> None:
        self.jsonl_path = Path(jsonl_path) if jsonl_path else None
        self.events: list[FaultEvent] = []
        self._seq = 0
        if self.jsonl_path:
            self.jsonl_path.parent.mkdir(parents=True, exist_ok=True)

    def record(
        self,
        fault_type: FaultType,
        frame_id: int,
        source_node: str,
        target_node: str,
        details: str,
        sim_time_ms: float,
    ) -> FaultEvent:
        """Record a timestamped fault event."""
        self._seq += 1
        event = FaultEvent(
            event_id=self._seq,
            timestamp_iso=datetime.now(timezone.utc).isoformat(),
            sim_time_ms=sim_time_ms,
            fault_type=fault_type,
            frame_id=frame_id,
            source_node=source_node,
            target_node=target_node,
            details=details,
        )
        self.events.append(event)
        logger.warning(
            "FAULT #%d [%s] frame=0x%02X %s->%s: %s",
            event.event_id,
            event.fault_type.value,
            event.frame_id,
            event.source_node,
            event.target_node,
            event.details,
        )
        if self.jsonl_path:
            with self.jsonl_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(event.to_dict()) + "\n")
        return event

    def recent(self, limit: int = 100) -> list[FaultEvent]:
        """Return up to the latest N fault events."""
        return self.events[-limit:]

    def clear(self) -> None:
        """Clear in-memory fault events."""
        self.events.clear()
        self._seq = 0


class FaultInjector:
    """Rule-based fault injector for virtual LIN bus and ECU testing."""

    def __init__(self) -> None:
        self._rules: dict[str, FaultRule] = {}
        self._counter = 0

    def inject_fault(
        self,
        fault_type: FaultType,
        frame_id: int | None = None,
        target_node: str | None = None,
        count: int | None = 1,
        params: dict[str, object] | None = None,
        rule_id: str | None = None,
    ) -> FaultRule:
        """Register a one-shot, counted, or persistent fault rule."""
        self._counter += 1
        rid = rule_id or f"fault_{self._counter}_{fault_type.value.lower()}"
        rule = FaultRule(
            rule_id=rid,
            fault_type=fault_type,
            frame_id=frame_id,
            target_node=target_node,
            remaining_count=count,
            enabled=True,
            params=dict(params or {}),
        )
        self._rules[rid] = rule
        return rule

    def match_and_consume(
        self,
        fault_type: FaultType,
        frame_id: int,
        target_node: str | None = None,
    ) -> FaultRule | None:
        """Return first matching active rule and consume one trigger count."""
        for rule in self._rules.values():
            if rule.matches(fault_type=fault_type, frame_id=frame_id, target_node=target_node):
                rule.consume()
                return rule
        return None

    def active_rules(self) -> list[FaultRule]:
        """Return currently enabled fault rules."""
        return [r for r in self._rules.values() if r.enabled]

    def remove_rule(self, rule_id: str) -> bool:
        """Remove a rule by ID."""
        return self._rules.pop(rule_id, None) is not None

    def clear_rules(self) -> None:
        """Remove all fault rules."""
        self._rules.clear()
