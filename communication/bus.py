"""Virtual software LIN bus channel mediating master-slave communication."""

from datetime import datetime, timezone

from communication.logger import CommLogger
from communication.types import BusTransaction, FrameDirection, TransactionStatus
from faults.injector import FaultInjector, FaultLog
from faults.models import FaultType
from protocol import (
    ChecksumType,
    LINFrame,
    LINHeader,
    LINVersion,
    compute_checksum,
    validate_checksum,
)
from slaves.base import LINSlave, SlaveResponse


class VirtualLINBus:
    """Software-simulated LIN communication channel with fault-injection hooks."""

    def __init__(
        self,
        fault_injector: FaultInjector | None = None,
        fault_log: FaultLog | None = None,
        comm_logger: CommLogger | None = None,
        max_history: int = 2000,
    ) -> None:
        self.fault_injector = fault_injector or FaultInjector()
        self.fault_log = fault_log or FaultLog()
        self.comm_logger = comm_logger
        self.max_history = max_history
        self._slaves: dict[str, LINSlave] = {}
        self._transactions: list[BusTransaction] = []
        self._seq = 0

    @property
    def slaves(self) -> list[LINSlave]:
        """Return all registered virtual slave ECUs."""
        return list(self._slaves.values())

    @property
    def transactions(self) -> list[BusTransaction]:
        """Return recorded bus transactions."""
        return list(self._transactions)

    def register_slave(self, slave: LINSlave) -> None:
        """Attach a slave ECU to the virtual LIN channel."""
        self._slaves[slave.name] = slave

    def get_slave(self, name: str) -> LINSlave:
        """Retrieve a registered slave ECU by name."""
        if name not in self._slaves:
            raise KeyError(f"Slave {name!r} is not registered on the bus")
        return self._slaves[name]

    def _record_transaction(self, tx: BusTransaction) -> BusTransaction:
        self._transactions.append(tx)
        if len(self._transactions) > self.max_history:
            self._transactions = self._transactions[-self.max_history :]
        if self.comm_logger:
            self.comm_logger.log(tx)
        return tx

    def _now_iso(self) -> str:
        return datetime.now(timezone.utc).isoformat()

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
        """Execute one master-controlled LIN bus slot with protocol checks & fault injection."""
        self._seq += 1
        seq = self._seq
        frame_id = header.frame_id

        # 1. Header PID parity corruption fault
        pid_rule = self.fault_injector.match_and_consume(FaultType.INVALID_PID, frame_id)
        if pid_rule is not None:
            bad_pid = header.pid ^ int(pid_rule.params.get("xor_mask", 0x40))
            corrupted_header = LINHeader(
                pid=bad_pid,
                sync_field=header.sync_field,
                break_field=header.break_field,
            )
            for slave in self._slaves.values():
                slave.handle_header_request(corrupted_header, lin_version, sim_time_ms)
            detail = (
                f"Corrupted PID 0x{bad_pid:02X} (expected 0x{header.pid:02X}) "
                f"for frame 0x{frame_id:02X}"
            )
            self.fault_log.record(
                fault_type=FaultType.INVALID_PID,
                frame_id=frame_id,
                source_node="LIN_Master",
                target_node="ALL_SLAVES",
                details=detail,
                sim_time_ms=sim_time_ms,
            )
            return self._record_transaction(
                BusTransaction(
                    sequence_id=seq,
                    timestamp_iso=self._now_iso(),
                    sim_time_ms=sim_time_ms,
                    schedule_name=schedule_name,
                    frame_id=frame_id,
                    pid=bad_pid,
                    direction=direction,
                    publisher="LIN_Master",
                    data=None,
                    checksum=None,
                    checksum_type=checksum_type,
                    status=TransactionStatus.PID_ERROR,
                    error_detail=detail,
                    fault_injected=FaultType.INVALID_PID.value,
                )
            )

        header.validate()

        if direction == FrameDirection.MASTER_TO_SLAVE:
            return self._execute_master_to_slave(
                seq=seq,
                header=header,
                expected_dlc=expected_dlc,
                checksum_type=checksum_type,
                sim_time_ms=sim_time_ms,
                schedule_name=schedule_name,
                lin_version=lin_version,
                master_data=master_data or bytes(expected_dlc),
            )

        return self._execute_slave_to_master(
            seq=seq,
            header=header,
            expected_dlc=expected_dlc,
            checksum_type=checksum_type,
            response_timeout_ms=response_timeout_ms,
            sim_time_ms=sim_time_ms,
            schedule_name=schedule_name,
            lin_version=lin_version,
        )

    def _execute_master_to_slave(
        self,
        seq: int,
        header: LINHeader,
        expected_dlc: int,
        checksum_type: ChecksumType,
        sim_time_ms: float,
        schedule_name: str,
        lin_version: LINVersion,
        master_data: bytes,
    ) -> BusTransaction:
        frame_id = header.frame_id

        # Check unexpected slave response on a Master->Slave slot
        unexp_rule = self.fault_injector.match_and_consume(
            FaultType.UNEXPECTED_SLAVE_RESPONSE, frame_id
        )
        if unexp_rule is not None:
            rogue_node = str(unexp_rule.params.get("slave_name", "Rogue_Slave"))
            detail = (
                f"Unexpected slave response from {rogue_node} during "
                f"Master->Slave slot 0x{frame_id:02X}"
            )
            self.fault_log.record(
                fault_type=FaultType.UNEXPECTED_SLAVE_RESPONSE,
                frame_id=frame_id,
                source_node=rogue_node,
                target_node="LIN_Master",
                details=detail,
                sim_time_ms=sim_time_ms,
            )
            return self._record_transaction(
                BusTransaction(
                    sequence_id=seq,
                    timestamp_iso=self._now_iso(),
                    sim_time_ms=sim_time_ms,
                    schedule_name=schedule_name,
                    frame_id=frame_id,
                    pid=header.pid,
                    direction=FrameDirection.MASTER_TO_SLAVE,
                    publisher=rogue_node,
                    data=master_data,
                    checksum=None,
                    checksum_type=checksum_type,
                    status=TransactionStatus.UNEXPECTED_RESPONSE,
                    error_detail=detail,
                    fault_injected=FaultType.UNEXPECTED_SLAVE_RESPONSE.value,
                )
            )

        data = bytes(master_data)
        fault_injected: str | None = None

        len_rule = self.fault_injector.match_and_consume(FaultType.INCORRECT_FRAME_LENGTH, frame_id)
        if len_rule is not None:
            fault_injected = FaultType.INCORRECT_FRAME_LENGTH.value
            forced_dlc = len_rule.params.get("forced_dlc")
            target_len = int(forced_dlc) if forced_dlc is not None else max(1, expected_dlc - 1)
            if target_len == expected_dlc:
                target_len = expected_dlc + 1 if expected_dlc < 8 else expected_dlc - 1
            data = (data + bytes(8))[:target_len]

        payload_rule = self.fault_injector.match_and_consume(FaultType.INVALID_PAYLOAD, frame_id)
        if payload_rule is not None:
            fault_injected = FaultType.INVALID_PAYLOAD.value
            bad_bytes = payload_rule.params.get("bad_payload")
            if isinstance(bad_bytes, (list, tuple, bytes, bytearray)):
                data = bytes(bad_bytes)
            else:
                data = bytes([0xFE] * len(data))

        checksum = compute_checksum(header.pid, data, checksum_type)
        chk_rule = self.fault_injector.match_and_consume(FaultType.INCORRECT_CHECKSUM, frame_id)
        if chk_rule is not None:
            fault_injected = FaultType.INCORRECT_CHECKSUM.value
            checksum ^= int(chk_rule.params.get("xor_mask", 0xFF))

        frame = LINFrame(
            header=header,
            data=data,
            checksum=checksum,
            checksum_type=checksum_type,
            lin_version=lin_version,
        )

        notified: list[str] = []
        for slave in self._slaves.values():
            if slave.is_subscribed(frame_id):
                accepted = slave.handle_master_frame(frame, sim_time_ms)
                if accepted:
                    notified.append(slave.name)

        # Evaluate transaction status
        if len(data) != expected_dlc:
            detail = f"Incorrect frame length {len(data)} (expected {expected_dlc}) on 0x{frame_id:02X}"
            self.fault_log.record(
                fault_type=FaultType.INCORRECT_FRAME_LENGTH,
                frame_id=frame_id,
                source_node="LIN_Master",
                target_node=",".join(notified) or "SLAVES",
                details=detail,
                sim_time_ms=sim_time_ms,
            )
            status = TransactionStatus.LENGTH_ERROR
        elif not validate_checksum(header.pid, data, checksum, checksum_type):
            detail = f"Checksum mismatch (0x{checksum:02X}) on Master->Slave frame 0x{frame_id:02X}"
            self.fault_log.record(
                fault_type=FaultType.INCORRECT_CHECKSUM,
                frame_id=frame_id,
                source_node="LIN_Master",
                target_node="SLAVES",
                details=detail,
                sim_time_ms=sim_time_ms,
            )
            status = TransactionStatus.CHECKSUM_ERROR
        elif payload_rule is not None or (
            any(
                s.is_subscribed(frame_id)
                and s.invalid_requests
                and s.invalid_requests[-1].sim_time_ms == sim_time_ms
                and s.invalid_requests[-1].frame_id == frame_id
                for s in self._slaves.values()
            )
        ):
            detail = f"Invalid payload rejected by subscriber(s) on 0x{frame_id:02X}"
            self.fault_log.record(
                fault_type=FaultType.INVALID_PAYLOAD,
                frame_id=frame_id,
                source_node="LIN_Master",
                target_node="SLAVES",
                details=detail,
                sim_time_ms=sim_time_ms,
            )
            status = TransactionStatus.PAYLOAD_ERROR
        else:
            detail = ""
            status = TransactionStatus.OK

        return self._record_transaction(
            BusTransaction(
                sequence_id=seq,
                timestamp_iso=self._now_iso(),
                sim_time_ms=sim_time_ms,
                schedule_name=schedule_name,
                frame_id=frame_id,
                pid=header.pid,
                direction=FrameDirection.MASTER_TO_SLAVE,
                publisher="LIN_Master",
                data=data,
                checksum=checksum,
                checksum_type=checksum_type,
                status=status,
                response_time_ms=1.0,
                error_detail=detail,
                fault_injected=fault_injected,
                subscribers_notified=tuple(notified),
            )
        )

    def _execute_slave_to_master(
        self,
        seq: int,
        header: LINHeader,
        expected_dlc: int,
        checksum_type: ChecksumType,
        response_timeout_ms: float,
        sim_time_ms: float,
        schedule_name: str,
        lin_version: LINVersion,
    ) -> BusTransaction:
        frame_id = header.frame_id

        # Check unexpected slave response injection (bus collision or wrong node)
        unexp_rule = self.fault_injector.match_and_consume(
            FaultType.UNEXPECTED_SLAVE_RESPONSE, frame_id
        )
        if unexp_rule is not None:
            rogue_node = str(unexp_rule.params.get("slave_name", "Unassigned_Slave"))
            detail = f"Bus collision: unexpected response from {rogue_node} on ID 0x{frame_id:02X}"
            self.fault_log.record(
                fault_type=FaultType.UNEXPECTED_SLAVE_RESPONSE,
                frame_id=frame_id,
                source_node=rogue_node,
                target_node="LIN_Master",
                details=detail,
                sim_time_ms=sim_time_ms,
            )
            return self._record_transaction(
                BusTransaction(
                    sequence_id=seq,
                    timestamp_iso=self._now_iso(),
                    sim_time_ms=sim_time_ms,
                    schedule_name=schedule_name,
                    frame_id=frame_id,
                    pid=header.pid,
                    direction=FrameDirection.SLAVE_TO_MASTER,
                    publisher=rogue_node,
                    data=None,
                    checksum=None,
                    checksum_type=checksum_type,
                    status=TransactionStatus.UNEXPECTED_RESPONSE,
                    error_detail=detail,
                    fault_injected=FaultType.UNEXPECTED_SLAVE_RESPONSE.value,
                )
            )

        # Check missing slave response fault injection
        missing_rule = self.fault_injector.match_and_consume(
            FaultType.MISSING_SLAVE_RESPONSE, frame_id
        )
        if missing_rule is not None:
            detail = f"Injected missing slave response for frame 0x{frame_id:02X}"
            self.fault_log.record(
                fault_type=FaultType.MISSING_SLAVE_RESPONSE,
                frame_id=frame_id,
                source_node="NO_RESPONSE",
                target_node="LIN_Master",
                details=detail,
                sim_time_ms=sim_time_ms,
            )
            return self._record_transaction(
                BusTransaction(
                    sequence_id=seq,
                    timestamp_iso=self._now_iso(),
                    sim_time_ms=sim_time_ms,
                    schedule_name=schedule_name,
                    frame_id=frame_id,
                    pid=header.pid,
                    direction=FrameDirection.SLAVE_TO_MASTER,
                    publisher="NONE",
                    data=None,
                    checksum=None,
                    checksum_type=checksum_type,
                    status=TransactionStatus.TIMEOUT,
                    response_time_ms=response_timeout_ms,
                    error_detail=detail,
                    fault_injected=FaultType.MISSING_SLAVE_RESPONSE.value,
                )
            )

        # Poll all registered slaves
        responses: list[tuple[LINSlave, SlaveResponse]] = []
        for slave in self._slaves.values():
            resp = slave.handle_header_request(header, lin_version, sim_time_ms)
            if resp is not None:
                responses.append((slave, resp))

        if len(responses) > 1:
            names = ", ".join(s.name for s, _ in responses)
            detail = f"Multiple slaves responded to ID 0x{frame_id:02X}: {names}"
            self.fault_log.record(
                fault_type=FaultType.UNEXPECTED_SLAVE_RESPONSE,
                frame_id=frame_id,
                source_node=names,
                target_node="LIN_Master",
                details=detail,
                sim_time_ms=sim_time_ms,
            )
            return self._record_transaction(
                BusTransaction(
                    sequence_id=seq,
                    timestamp_iso=self._now_iso(),
                    sim_time_ms=sim_time_ms,
                    schedule_name=schedule_name,
                    frame_id=frame_id,
                    pid=header.pid,
                    direction=FrameDirection.SLAVE_TO_MASTER,
                    publisher=names,
                    data=None,
                    checksum=None,
                    checksum_type=checksum_type,
                    status=TransactionStatus.UNEXPECTED_RESPONSE,
                    error_detail=detail,
                )
            )

        if not responses:
            detail = f"No awake slave responded to frame 0x{frame_id:02X} within {response_timeout_ms:.2f} ms"
            self.fault_log.record(
                fault_type=FaultType.MISSING_SLAVE_RESPONSE,
                frame_id=frame_id,
                source_node="NONE",
                target_node="LIN_Master",
                details=detail,
                sim_time_ms=sim_time_ms,
            )
            return self._record_transaction(
                BusTransaction(
                    sequence_id=seq,
                    timestamp_iso=self._now_iso(),
                    sim_time_ms=sim_time_ms,
                    schedule_name=schedule_name,
                    frame_id=frame_id,
                    pid=header.pid,
                    direction=FrameDirection.SLAVE_TO_MASTER,
                    publisher="NONE",
                    data=None,
                    checksum=None,
                    checksum_type=checksum_type,
                    status=TransactionStatus.TIMEOUT,
                    response_time_ms=response_timeout_ms,
                    error_detail=detail,
                )
            )

        publisher_slave, resp = responses[0]
        response_time_ms = resp.response_time_ms
        data = bytes(resp.data)
        fault_injected: str | None = None

        # Communication timeout injection
        to_rule = self.fault_injector.match_and_consume(
            FaultType.COMMUNICATION_TIMEOUT, frame_id, target_node=publisher_slave.name
        )
        if to_rule is not None:
            extra_delay = float(to_rule.params.get("delay_ms", response_timeout_ms + 5.0))
            response_time_ms += extra_delay
            fault_injected = FaultType.COMMUNICATION_TIMEOUT.value

        if response_time_ms > response_timeout_ms:
            detail = (
                f"Communication timeout from {publisher_slave.name} on 0x{frame_id:02X}: "
                f"{response_time_ms:.2f} ms > {response_timeout_ms:.2f} ms"
            )
            self.fault_log.record(
                fault_type=FaultType.COMMUNICATION_TIMEOUT,
                frame_id=frame_id,
                source_node=publisher_slave.name,
                target_node="LIN_Master",
                details=detail,
                sim_time_ms=sim_time_ms,
            )
            return self._record_transaction(
                BusTransaction(
                    sequence_id=seq,
                    timestamp_iso=self._now_iso(),
                    sim_time_ms=sim_time_ms,
                    schedule_name=schedule_name,
                    frame_id=frame_id,
                    pid=header.pid,
                    direction=FrameDirection.SLAVE_TO_MASTER,
                    publisher=publisher_slave.name,
                    data=None,
                    checksum=None,
                    checksum_type=checksum_type,
                    status=TransactionStatus.TIMEOUT,
                    response_time_ms=response_time_ms,
                    error_detail=detail,
                    fault_injected=fault_injected,
                )
            )

        # Frame length corruption injection
        len_rule = self.fault_injector.match_and_consume(
            FaultType.INCORRECT_FRAME_LENGTH, frame_id, target_node=publisher_slave.name
        )
        if len_rule is not None:
            fault_injected = FaultType.INCORRECT_FRAME_LENGTH.value
            forced_dlc = len_rule.params.get("forced_dlc")
            target_len = int(forced_dlc) if forced_dlc is not None else max(1, expected_dlc - 1)
            if target_len == expected_dlc:
                target_len = expected_dlc + 1 if expected_dlc < 8 else expected_dlc - 1
            data = (data + bytes(8))[:target_len]

        # Invalid payload injection
        payload_rule = self.fault_injector.match_and_consume(
            FaultType.INVALID_PAYLOAD, frame_id, target_node=publisher_slave.name
        )
        if payload_rule is not None:
            fault_injected = FaultType.INVALID_PAYLOAD.value
            bad_bytes = payload_rule.params.get("bad_payload")
            if isinstance(bad_bytes, (list, tuple, bytes, bytearray)):
                data = bytes(bad_bytes)
            else:
                data = bytes([0xFE] * len(data))

        checksum = compute_checksum(header.pid, data, checksum_type)
        chk_rule = self.fault_injector.match_and_consume(
            FaultType.INCORRECT_CHECKSUM, frame_id, target_node=publisher_slave.name
        )
        if chk_rule is not None:
            fault_injected = FaultType.INCORRECT_CHECKSUM.value
            checksum ^= int(chk_rule.params.get("xor_mask", 0xFF))

        # Validate received response
        if len(data) != expected_dlc:
            detail = (
                f"Incorrect response DLC {len(data)} (expected {expected_dlc}) "
                f"from {publisher_slave.name} on 0x{frame_id:02X}"
            )
            self.fault_log.record(
                fault_type=FaultType.INCORRECT_FRAME_LENGTH,
                frame_id=frame_id,
                source_node=publisher_slave.name,
                target_node="LIN_Master",
                details=detail,
                sim_time_ms=sim_time_ms,
            )
            status = TransactionStatus.LENGTH_ERROR
        else:
            payload_err = publisher_slave.validate_payload(frame_id, data)
            if payload_err is not None:
                detail = f"Invalid payload from {publisher_slave.name} on 0x{frame_id:02X}: {payload_err}"
                self.fault_log.record(
                    fault_type=FaultType.INVALID_PAYLOAD,
                    frame_id=frame_id,
                    source_node=publisher_slave.name,
                    target_node="LIN_Master",
                    details=detail,
                    sim_time_ms=sim_time_ms,
                )
                status = TransactionStatus.PAYLOAD_ERROR
            elif not validate_checksum(header.pid, data, checksum, checksum_type):
                detail = (
                    f"Checksum error from {publisher_slave.name} on 0x{frame_id:02X}: "
                    f"received 0x{checksum:02X}"
                )
                self.fault_log.record(
                    fault_type=FaultType.INCORRECT_CHECKSUM,
                    frame_id=frame_id,
                    source_node=publisher_slave.name,
                    target_node="LIN_Master",
                    details=detail,
                    sim_time_ms=sim_time_ms,
                )
                status = TransactionStatus.CHECKSUM_ERROR
            else:
                detail = ""
                status = TransactionStatus.OK

        return self._record_transaction(
            BusTransaction(
                sequence_id=seq,
                timestamp_iso=self._now_iso(),
                sim_time_ms=sim_time_ms,
                schedule_name=schedule_name,
                frame_id=frame_id,
                pid=header.pid,
                direction=FrameDirection.SLAVE_TO_MASTER,
                publisher=publisher_slave.name,
                data=data,
                checksum=checksum,
                checksum_type=checksum_type,
                status=status,
                response_time_ms=response_time_ms,
                error_detail=detail,
                fault_injected=fault_injected,
            )
        )

    def send_unsolicited_slave_response(
        self,
        slave_name: str,
        frame_id: int,
        data: bytes | list[int],
        sim_time_ms: float,
        lin_version: LINVersion = LINVersion.LIN_2_2,
    ) -> BusTransaction:
        """Simulate an unprompted slave transmission without a Master header."""
        self._seq += 1
        header = LINHeader.from_frame_id(frame_id)
        payload = bytes(data)
        chk_type = ChecksumType.CLASSIC if lin_version == LINVersion.LIN_1_3 else ChecksumType.ENHANCED
        chk = compute_checksum(header.pid, payload, chk_type)
        detail = f"Unsolicited response from {slave_name} on 0x{frame_id:02X} without master header"
        self.fault_log.record(
            fault_type=FaultType.UNEXPECTED_SLAVE_RESPONSE,
            frame_id=frame_id,
            source_node=slave_name,
            target_node="LIN_Master",
            details=detail,
            sim_time_ms=sim_time_ms,
        )
        return self._record_transaction(
            BusTransaction(
                sequence_id=self._seq,
                timestamp_iso=self._now_iso(),
                sim_time_ms=sim_time_ms,
                schedule_name="UNSOLICITED",
                frame_id=frame_id,
                pid=header.pid,
                direction=FrameDirection.SLAVE_TO_MASTER,
                publisher=slave_name,
                data=payload,
                checksum=chk,
                checksum_type=chk_type,
                status=TransactionStatus.UNEXPECTED_RESPONSE,
                error_detail=detail,
                fault_injected=FaultType.UNEXPECTED_SLAVE_RESPONSE.value,
            )
        )

    def reset(self, clear_fault_log: bool = True) -> None:
        """Clear bus transaction history, rules, and reset all registered slaves."""
        self._transactions.clear()
        self._seq = 0
        self.fault_injector.clear_rules()
        if clear_fault_log:
            self.fault_log.clear()
        for slave in self._slaves.values():
            slave.reset()
