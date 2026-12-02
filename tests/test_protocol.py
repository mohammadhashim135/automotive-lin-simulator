"""Phase 2 tests: LIN protocol parity, checksums, frame encoding/decoding, and boundaries."""

import pytest

from protocol import (
    ChecksumMismatchError,
    ChecksumType,
    FrameDecodeError,
    InvalidBreakFieldError,
    InvalidDataLengthError,
    InvalidFrameIDError,
    InvalidPayloadByteError,
    InvalidPIDError,
    InvalidSyncFieldError,
    LINFrame,
    LINHeader,
    LINVersion,
    bit_time_ms,
    compute_checksum,
    compute_classic_checksum,
    compute_enhanced_checksum,
    compute_parity_bits,
    compute_pid,
    decode_wire_frame,
    encode_header_bytes,
    encode_software_packet,
    encode_wire_frame,
    extract_frame_id,
    frame_max_ms,
    header_nominal_ms,
    response_max_ms,
    response_nominal_ms,
    select_checksum_type,
    validate_checksum,
    validate_frame,
    validate_pid,
)


class TestParityAndPID:
    """Identifier parity and PID validation tests."""

    @pytest.mark.parametrize("frame_id", range(0x00, 0x40))
    def test_all_64_frame_ids_roundtrip(self, frame_id: int) -> None:
        pid = compute_pid(frame_id)
        assert 0x00 <= pid <= 0xFF
        assert extract_frame_id(pid) == frame_id
        assert validate_pid(pid) == frame_id

    @pytest.mark.parametrize(
        ("frame_id", "expected_pid"),
        [
            (0x00, 0x80),  # P0=0, P1=1 -> 0x80
            (0x3C, 0x3C),  # Diagnostic Master Req: P0=0, P1=0 -> 0x3C
            (0x3D, 0x7D),  # Diagnostic Slave Resp: P0=1, P1=0 -> 0x7D
            (0x10, 0x50),  # ID4=1 -> P0=1, P1=~(1)=0 -> 0x50
            (0x20, 0x20),  # ID5=1 -> P0=0, P1=~(1)=0 -> 0x20
            (0x3F, 0xBF),  # All bits 1 -> P0=0, P1=1 -> 0xBF
        ],
    )
    def test_known_pid_vectors(self, frame_id: int, expected_pid: int) -> None:
        assert compute_pid(frame_id) == expected_pid
        p0, p1 = compute_parity_bits(frame_id)
        assert ((expected_pid >> 6) & 1) == p0
        assert ((expected_pid >> 7) & 1) == p1

    def test_corrupted_parity_bits_rejected(self) -> None:
        pid = compute_pid(0x11)
        # Flip P0
        with pytest.raises(InvalidPIDError):
            validate_pid(pid ^ 0x40)
        # Flip P1
        with pytest.raises(InvalidPIDError):
            validate_pid(pid ^ 0x80)

    @pytest.mark.parametrize("bad_id", [-1, 0x40, 0xFF, 999, "16", True])
    def test_invalid_frame_ids(self, bad_id: object) -> None:
        with pytest.raises(InvalidFrameIDError):
            compute_pid(bad_id)  # type: ignore[arg-type]


class TestChecksumCalculation:
    """Classic and Enhanced checksum tests."""

    def test_classic_checksum_simple_and_carry_wrap(self) -> None:
        # 0x01 + 0x02 + 0x03 = 0x06 -> ~0x06 = 0xF9
        assert compute_classic_checksum([0x01, 0x02, 0x03]) == 0xF9
        # Carry wrap: 0xFF + 0x02 = 0x101 -> (0x01 + 1) = 0x02 -> ~0x02 = 0xFD
        assert compute_classic_checksum([0xFF, 0x02]) == 0xFD
        # All 0xFF bytes (8 bytes): sum stays 0xFF after carry-adds -> ~0xFF = 0x00
        assert compute_classic_checksum([0xFF] * 8) == 0x00

    def test_enhanced_checksum_includes_pid(self) -> None:
        pid = compute_pid(0x10)  # 0x50
        data = bytes([0x01, 0x02])
        # 0x50 + 0x01 + 0x02 = 0x53 -> ~0x53 = 0xAC
        assert compute_enhanced_checksum(pid, data) == 0xAC
        # Classic over same data would be ~(0x03) = 0xFC
        assert compute_classic_checksum(data) == 0xFC

    def test_checksum_type_selection_by_version_and_id(self) -> None:
        for fid in (0x00, 0x10, 0x3B):
            assert select_checksum_type(fid, LINVersion.LIN_2_2) == ChecksumType.ENHANCED
            assert select_checksum_type(fid, LINVersion.LIN_1_3) == ChecksumType.CLASSIC
        for diag_id in (0x3C, 0x3D, 0x3E, 0x3F):
            assert select_checksum_type(diag_id, LINVersion.LIN_2_2) == ChecksumType.CLASSIC
            assert select_checksum_type(diag_id, LINVersion.LIN_2_0) == ChecksumType.CLASSIC

    def test_validate_checksum_pass_and_fail(self) -> None:
        pid = compute_pid(0x20)
        data = b"\x64\x50\x00\x01"
        chk = compute_checksum(pid, data, ChecksumType.ENHANCED)
        assert validate_checksum(pid, data, chk, ChecksumType.ENHANCED) is True
        assert validate_checksum(pid, data, chk ^ 0x01, ChecksumType.ENHANCED) is False
        with pytest.raises(ChecksumMismatchError):
            validate_checksum(
                pid, data, chk ^ 0x01, ChecksumType.ENHANCED, raise_on_error=True
            )


class TestFrameCodecAndBoundaries:
    """Frame encoding, decoding, validation, and boundary-value tests."""

    @pytest.mark.parametrize("dlc", range(1, 9))
    def test_encode_decode_roundtrip_all_valid_dlcs(self, dlc: int) -> None:
        data = bytes((i * 17) & 0xFF for i in range(dlc))
        frame = LINFrame.build(frame_id=0x11, data=data, lin_version=LINVersion.LIN_2_2)
        assert validate_frame(frame, expected_dlc=dlc) is True

        wire = encode_wire_frame(frame)
        assert len(wire) == dlc + 3
        decoded = decode_wire_frame(wire, lin_version=LINVersion.LIN_2_2, expected_dlc=dlc)
        assert decoded.frame_id == 0x11
        assert decoded.data == data
        assert decoded.checksum == frame.checksum
        assert decoded.checksum_type == ChecksumType.ENHANCED

    def test_diagnostic_frame_uses_classic_checksum(self) -> None:
        frame = LINFrame.build(frame_id=0x3C, data=[0x01, 0x06, 0xB2, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF])
        assert frame.checksum_type == ChecksumType.CLASSIC
        wire = encode_wire_frame(frame)
        decoded = decode_wire_frame(wire)
        assert decoded.checksum_type == ChecksumType.CLASSIC

    def test_encode_header_and_software_packet(self) -> None:
        header = LINHeader.from_frame_id(0x20)
        hdr_bytes = encode_header_bytes(header)
        assert hdr_bytes == bytes([0x55, compute_pid(0x20)])

        frame = LINFrame.build(frame_id=0x20, data=[0xAA, 0xBB])
        pkt = encode_software_packet(frame)
        assert pkt["break_bits"] == 13
        assert pkt["sync"] == 0x55
        assert pkt["frame_id"] == 0x20
        assert pkt["data"] == [0xAA, 0xBB]

    def test_invalid_break_and_sync_rejected(self) -> None:
        with pytest.raises(InvalidBreakFieldError):
            LINHeader.from_frame_id(0x10, break_bits=12)
        with pytest.raises(InvalidBreakFieldError):
            LINHeader.from_frame_id(0x10, delimiter_bits=0)
        with pytest.raises(InvalidSyncFieldError):
            LINHeader.from_frame_id(0x10, sync_field=0x54)

    def test_decode_rejects_bad_sync_pid_checksum_and_length(self) -> None:
        frame = LINFrame.build(frame_id=0x10, data=[0x10, 0x20, 0x30])
        wire = bytearray(encode_wire_frame(frame))

        # Bad sync
        bad_sync = bytes([0x54]) + bytes(wire[1:])
        with pytest.raises(InvalidSyncFieldError):
            decode_wire_frame(bad_sync)

        # Bad PID parity
        bad_pid = bytes([wire[0], wire[1] ^ 0x40]) + bytes(wire[2:])
        with pytest.raises(InvalidPIDError):
            decode_wire_frame(bad_pid)

        # Bad checksum
        bad_chk = bytes(wire[:-1]) + bytes([wire[-1] ^ 0xFF])
        with pytest.raises(ChecksumMismatchError):
            decode_wire_frame(bad_chk)

        # Expected DLC mismatch
        with pytest.raises(InvalidDataLengthError):
            decode_wire_frame(bytes(wire), expected_dlc=4)

        # Too short (< 4 bytes) and too long (> 11 bytes)
        with pytest.raises(FrameDecodeError):
            decode_wire_frame(b"\x55\x50\x01")
        with pytest.raises(InvalidDataLengthError):
            decode_wire_frame(b"\x55\x50" + b"\x00" * 9 + b"\xAA")

    @pytest.mark.parametrize("bad_len", [0, 9])
    def test_payload_length_boundaries(self, bad_len: int) -> None:
        with pytest.raises(InvalidDataLengthError):
            LINFrame.build(frame_id=0x10, data=[0x00] * bad_len)

    @pytest.mark.parametrize("bad_byte", [-1, 256, "A", True])
    def test_payload_byte_boundaries(self, bad_byte: object) -> None:
        with pytest.raises(InvalidPayloadByteError):
            compute_classic_checksum([bad_byte])  # type: ignore[list-item]

    def test_timing_calculations(self) -> None:
        assert pytest.approx(bit_time_ms(19200), rel=1e-4) == 1000.0 / 19200.0
        assert header_nominal_ms(19200) > 1.5
        assert response_max_ms(4, 19200) == pytest.approx(1.4 * response_nominal_ms(4, 19200))
        assert frame_max_ms(8, 19200) > frame_max_ms(1, 19200)
