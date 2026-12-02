# Simulated Features vs. Physical LIN Hardware Validation

This simulator models the **logical LIN 2.2A / 1.3 protocol, master–slave scheduling, ECU application state machines, and fault handling** completely in software. It intentionally avoids conflating a software frame model with physical 12V single-wire LIN bus signaling.

## Comparison Matrix

| Layer / Feature | Simulated in Software (This Project) | Requires Physical LIN Hardware |
| :--- | :--- | :--- |
| **Break Field** | `BreakField(dominant_bits >= 13, delimiter_bits >= 1)` validated structurally | Physical transceiver pulling the 12V bus low for ≥ 13 bit times & UART framing-error detection |
| **Sync Field (`0x55`)** | Byte value checked equal to `0x55` | Auto-baud measurement from falling-to-falling edges (`0x55` = alternating `01010101`) to compensate RC oscillator drift |
| **PID Parity (`P0`, `P1`)** | Exact bit-accurate LIN 2.x parity math & error injection | Same algorithm, exercised against real electromagnetic interference (EMI) on the wire |
| **Classic & Enhanced Checksum** | Exact 8-bit carry-add modulo-255 arithmetic; auto-selected by ID (`0x00–0x3B` Enhanced, `0x3C–0x3F` Classic) & LIN version | Identical calculation on MCU UART/LIN peripheral |
| **Master Schedule Tables** | Deterministic cyclic slots (`slot_ms`) advancing a virtual monotonic clock | Hardware timer interrupts, real-time OS task jitter, wakeup pulse (`250 µs–5 ms` dominant) |
| **Timeouts & Faults** | Software-injected missing response, timeout delay, bad checksum, bad PID, bad DLC, bus collision, invalid payload | Short-to-GND, short-to-VBAT, open wire, bus capacitance slew-rate degradation, ground offset |
| **ECU Behaviour (`LCM`, `TSM`, `DCM`)** | Software state machines & signal encoding (`0.5 °C/bit`, lock/window state, lighting flags) | Physical NTC thermistors, H-bridge window motors with stall-current anti-pinch, LED/bulb drivers |
| **Validation & Monitoring** | `pytest` automated suite + `VirtualLINBus` + Streamlit Dashboard | Vector CANoe/LINoe, Peak PCAN-LIN, Microchip LIN Analyzer, logic analyzer / oscilloscope |

## Recommended Physical Hardware Migration Path

To validate against real ECUs later without rewriting protocol/application logic:
1. Keep `protocol/` and `master/schedule.py` unchanged.
2. Implement a hardware adapter class conforming to `MasterBusProtocol` (in `communication/types.py`) backed by `python-can`/PCAN-LIN, SocketLIN, or a USB-UART + LIN transceiver (e.g., TJA1020/MCP2003).
3. Run the same schedule tables and fault assertions against physical hardware on a test bench.
