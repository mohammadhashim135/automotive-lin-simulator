# Automotive LIN Communication & ECU Testing Simulator

> **Software-Based LIN 2.2A / 1.3 Master–Slave Network Simulation, Fault Injection Engine, Automated `pytest` Validation Suite, and Interactive Streamlit Telemetry Cockpit**

A complete, hardware-independent automotive embedded software engineering project that models deterministic **LIN (Local Interconnect Network)** master–slave communication across virtual vehicle body-comfort ECUs — running 100% locally without physical LIN transceivers, USB-to-LIN interfaces, or hardware benches.

---

## Key Highlights

- **Pure-Software LIN Protocol Engine**: Models Break (`>=13` dominant + `>=1` delimiter bits), Sync (`0x55`), Protected Identifier (6-bit ID + `P0`/`P1` parity), Data (`1–8` bytes), and Classic / Enhanced checksums with automatic version- and ID-aware checksum selection.
- **Master-Controlled Schedule Execution**: Multi-table cyclic scheduler (`Normal_Operation`, `Fast_Sensor_Poll`, `Diagnostic_Check`) with timeout detection, RX/TX caching, and categorized error tracking.
- **Three Virtual Automotive ECUs**:
  - **Lighting Control Module (`LCM`, NAD `0x01`)** — Headlights, ambient dimming, hazard/dome flags, bulb fault status.
  - **Temperature Sensor Module (`TSM`, NAD `0x02`)** — Cabin & exterior ambient temperature telemetry (`0.5 °C/bit`, `-40 °C` offset), over-temperature alerts, sample counter.
  - **Door Control Module (`DCM`, NAD `0x03`)** — Central locking, incremental window actuator, child lock, 4-door ajar mask, anti-pinch fault tracking.
- **7-Mode Fault Simulation & Timestamped Logging**: Inject one-shot, counted, or persistent faults with JSONL and human-readable bus traces.
- **150 Automated `pytest` Tests + Reports**: Exhaustive parity, checksum, codec, schedule, timeout, fault-injection, boundary-value, CLI, and UI smoke tests emitting HTML, Markdown, JSON, and JUnit XML reports.
- **Full-Width Streamlit Telemetry Cockpit**: Real-time bus monitor, wire-frame dissector, live network topology strip, interactive ECU actuator controls, fault injection console, timeout tracker, and embedded `pytest` runner.

---

## System Architecture

```mermaid
flowchart TB
    subgraph UI["Presentation & Entrypoints"]
        CLI["main.py (CLI Runner)"]
        DASH["dashboard/app.py (Streamlit Telemetry Cockpit)"]
        TESTS["tests/ (150 pytest Cases)"]
    end

    subgraph SIM["Simulation Orchestration (simulation/)"]
        ENG["SimulationEngine (Virtual Clock • Lifecycle • ECU APIs)"]
    end

    subgraph NET["LIN Network & Virtual Channel"]
        MASTER["master/ (LINMaster • ScheduleManager • ScheduleTable)"]
        BUS["communication/ (VirtualLINBus • CommLogger)"]
        FAULTS["faults/ (FaultInjector • FaultLog)"]
        subgraph SLAVES["slaves/ (Virtual ECUs)"]
            LCM["LightingControlModule (0x10 RX / 0x11 TX)"]
            TSM["TemperatureSensorModule (0x20 TX)"]
            DCM["DoorControlModule (0x30 RX / 0x31 TX)"]
        end
    end

    subgraph PROTO["Core Protocol Layer (protocol/)"]
        FRAME["BreakField • LINHeader • LINFrame"]
        PARITY["PID Parity (P0, P1)"]
        CHK["Classic & Enhanced Checksum"]
        CODEC["Encoder • Decoder • Validator • Timing"]
    end

    subgraph ART["Configs, Logs & Reports"]
        CFG["config/ (network_config.json • schedule_tables.json)"]
        LOGS["logs/ (lin_bus.log • lin_bus.jsonl • faults.jsonl)"]
        REP["reports/ (pytest_report.html • .md • .json • .xml)"]
    end

    CLI --> ENG
    DASH --> ENG
    TESTS --> PROTO
    TESTS --> ENG
    ENG --> MASTER
    ENG --> BUS
    ENG --> SLAVES
    MASTER <--> BUS
    BUS <--> FAULTS
    FAULTS <--> SLAVES
    MASTER --> PROTO
    SLAVES --> PROTO
    CFG --> ENG
    BUS --> LOGS
    FAULTS --> LOGS
    TESTS --> REP
```

See [docs/architecture.md](docs/architecture.md) for the slot execution sequence diagram.

---

## LIN Protocol Implementation & Timing Assumptions

### 1. Software Frame Structure (`protocol/`)
| Field | Origin | Model in Software | Validation Rules |
| :--- | :--- | :--- | :--- |
| **Break Field** | Master | `BreakField(dominant_bits=13, delimiter_bits=1)` | `dominant_bits >= 13`, `delimiter_bits >= 1` |
| **Sync Field** | Master | `0x55` byte | Strictly equal to `0x55` |
| **Protected ID (PID)** | Master | 6-bit ID (`0x00`–`0x3F`) + `P0`, `P1` parity bits | `P0 = ID0 ^ ID1 ^ ID2 ^ ID4`, `P1 = ~(ID1 ^ ID3 ^ ID4 ^ ID5) & 1` |
| **Data Field** | Master or Slave | `1..8` payload bytes (`0x00`–`0xFF`) | Length `1..8` and matches scheduled `DLC` |
| **Checksum** | Publisher | 1-byte inverted carry-add modulo-255 sum | Classic (`Data` only) or Enhanced (`PID + Data`) |

### 2. Automatic Checksum Selection
- **LIN 1.3**: Always **Classic Checksum** across all IDs (`0x00`–`0x3F`).
- **LIN 2.0 / 2.1 / 2.2A**:
  - Frame IDs `0x00`–`0x3B` → **Enhanced Checksum** (covers `PID + Data`).
  - Diagnostic / reserved IDs `0x3C`–`0x3F` → **Classic Checksum** (covers `Data` only, per LIN 2.x spec).

### 3. Simulated Timing Assumptions
- Nominal baud rate defaults to **`19,200 bps`** ($T_{\text{bit}} \approx 52.08\,\mu\text{s}$), configurable per schedule table.
- Analytical frame timing (`protocol/timing.py`):
  - $T_{\text{Header}} = (13 + 1 + 10 + 10) \cdot T_{\text{bit}} \approx 1.77\,\text{ms}$
  - $T_{\text{Response\_Nominal}}(N) = 10 \cdot (N + 1) \cdot T_{\text{bit}}$
  - $T_{\text{Response\_Max}}(N) = 1.4 \times T_{\text{Response\_Nominal}}(N)$ (slot timeout threshold floored at `5.0 ms` unless overridden).
- **Deterministic Virtual Clock**: `SimulationEngine.step()` advances `sim_time_ms` by each slot's `slot_ms` (`10–20 ms`), eliminating OS scheduler jitter during automated tests.

> **Important Distinction**: This project models logical protocol state machines and byte-level framing in software. It does **not** emulate physical 12V dominant/recessive wire voltage waveforms, transceiver slew rates, or RC oscillator drift. See [docs/hardware_vs_simulation.md](docs/hardware_vs_simulation.md) for the complete comparison.

---

## Virtual ECUs & Frame Allocation

| Frame ID | PID | Direction | Publisher | Subscriber | DLC | Checksum (LIN 2.2) | Byte-Level Signal Map |
| :---: | :---: | :--- | :--- | :--- | :---: | :--- | :--- |
| `0x10` | `0x50` | Master → Slave | Master | `LCM` (`0x01`) | 4 | Enhanced | `[0]` Headlight mode (`0..4`), `[1]` Brightness (`0..100%`), `[2]` Flags (`bit0=Hazard, bit1=Dome`), `[3]` Reserved |
| `0x11` | `0x91` | Slave → Master | `LCM` (`0x01`) | Master | 4 | Enhanced | `[0]` Active mode, `[1]` Actual brightness %, `[2]` Status (`bit2=BulbFault`), `[3]` ECU state code |
| `0x20` | `0x20` | Slave → Master | `TSM` (`0x02`) | Master | 4 | Enhanced | `[0]` Cabin temp (`0.5 °C/bit, -40 °C`), `[1]` Ambient temp, `[2]` Status (`0x01=OverTemp, 0x02=Fault`), `[3]` Counter |
| `0x30` | `0xF0` | Master → Slave | Master | `DCM` (`0x03`) | 3 | Enhanced | `[0]` Lock cmd (`0=None, 1=Unlock, 2=Lock`), `[1]` Window target (`0..100%`), `[2]` Child lock (`0/1`) |
| `0x31` | `0xB1` | Slave → Master | `DCM` (`0x03`) | Master | 4 | Enhanced | `[0]` Door ajar mask (`FL/FR/RL/RR`), `[1]` Lock + child lock state, `[2]` Window pos %, `[3]` Fault flags |
| `0x3C` | `0x3C` | Master → All | Master | All Slaves | 8 | **Classic** | Broadcast Diagnostic Master Request (`byte[0]=0x00` Go-To-Sleep, `byte[0]=0xFF` Wakeup) |

Each slave supports configurable operating states: `ACTIVE`, `DEGRADED`, `SLEEP`, and `OFFLINE`.

---

## Fault Simulation Modes (`faults/`)

| Fault Mode | Simulated Condition | Master / Bus Outcome |
| :--- | :--- | :--- |
| `MISSING_SLAVE_RESPONSE` | Suppresses target slave response (or slave `OFFLINE`/`SLEEP`) | `TransactionStatus.TIMEOUT` + FaultLog |
| `INCORRECT_CHECKSUM` | Corrupts frame checksum byte (`XOR` mask) | `TransactionStatus.CHECKSUM_ERROR` + FaultLog |
| `INVALID_PID` | Corrupts `P0`/`P1` parity bit in header PID | Slaves reject header + `TransactionStatus.PID_ERROR` |
| `INCORRECT_FRAME_LENGTH` | Truncates/pads payload DLC relative to expected length | `TransactionStatus.LENGTH_ERROR` + FaultLog |
| `COMMUNICATION_TIMEOUT` | Delays slave response beyond `response_timeout_ms` | Late frame discarded + `TransactionStatus.TIMEOUT` |
| `UNEXPECTED_SLAVE_RESPONSE` | Unscheduled/colliding response or unsolicited frame | `TransactionStatus.UNEXPECTED_RESPONSE` + FaultLog |
| `INVALID_PAYLOAD` | Out-of-range signal bytes (e.g., brightness `>100%`, lock cmd `254`) | Rejected by semantic validator + `TransactionStatus.PAYLOAD_ERROR` |

---

## Folder Structure

```text
automotive-lin-simulator/
├── .streamlit/
│   └── config.toml                 # Cool dark cockpit theme configuration
├── config/
│   ├── network_config.json         # Baud rate, LIN version, ECU NADs, default TX payloads
│   └── schedule_tables.json        # Normal_Operation, Fast_Sensor_Poll, Diagnostic_Check
├── protocol/                       # Frame models, PID parity, Classic/Enhanced checksum, codec, timing
├── master/                         # LINMaster, ScheduleTable, ScheduleManager, JSON config loader
├── slaves/                         # LINSlave ABC + Lighting, Temperature, Door virtual ECUs
├── communication/                  # VirtualLINBus, transaction records, JSONL/text CommLogger
├── faults/                         # FaultInjector rules engine & timestamped FaultLog
├── simulation/                     # SimulationEngine orchestrator & virtual monotonic clock
├── dashboard/
│   ├── app.py                      # Full-width Streamlit Telemetry Cockpit
│   └── theme.py                    # CSS styling, SVG ring gauges, topology & wire dissectors
├── tests/                          # 150 automated pytest test cases
├── logs/                           # Sample bus traces & timestamped fault logs
├── reports/                        # pytest HTML, JSON, Markdown, and JUnit XML reports
├── docs/                           # Architecture diagrams, HW vs simulation, interview Q&A
├── main.py                         # Unified CLI entrypoint
├── pytest.ini                      # pytest configuration
├── requirements.txt                # Minimal dependencies (pytest, pytest-html, streamlit, pandas)
└── README.md
```

---

## Installation & Quick Start (macOS / Linux)

```bash
# 1. Clone or enter the repository
cd automotive-lin-simulator

# 2. Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt
```

### Run CLI Simulation
```bash
# Run 3 clean cycles + diagnostic schedule + 7 demo fault scenarios (writes logs/)
python main.py simulate --cycles 3

# Run clean bus traffic only
python main.py simulate --cycles 3 --no-faults

# Generate sample logs (logs/sample_lin_bus.log, sample_lin_bus.jsonl, sample_faults.jsonl)
python main.py generate-samples
```

### Launch the Streamlit Telemetry Cockpit
```bash
python main.py dashboard
# or: streamlit run dashboard/app.py
```

---

## Automated Testing & Reports

Run the complete validation suite and generate reports in `reports/`:

```bash
python main.py test-report
# or run pytest directly:
pytest
```

### Test Coverage Breakdown (150 Tests)
| Test Module | Cases | Coverage Focus |
| :--- | :---: | :--- |
| [tests/test_protocol.py](tests/test_protocol.py) | 100 | All 64 PID parity roundtrips, known PID vectors, Classic/Enhanced checksums, DLC `1..8` codec, corrupted headers/checksums |
| [tests/test_boundaries.py](tests/test_boundaries.py) | 18 | LIN 2.x boundary IDs (`0x3B` vs `0x3C`), out-of-range IDs/DLCs, temperature clamping (`-40..+85 °C`), ECU signal limits |
| [tests/test_faults_and_simulation.py](tests/test_faults_and_simulation.py) | 11 | Full master–slave cycles, diagnostic `0x3C` classic checksum, all 7 fault injection modes, offline/sleep timeouts, disk logs |
| [tests/test_slaves.py](tests/test_slaves.py) | 9 | LCM, TSM, DCM signal encoding/decoding, incremental window actuation, diagnostic `0x3C` sleep/wakeup, invalid-request rejection |
| [tests/test_master.py](tests/test_master.py) | 5 | Schedule round-robin skipping disabled slots, table switching, TX/RX caching, error counters, pause/reset |
| [tests/test_schedule_config.py](tests/test_schedule_config.py) | 4 | JSON schedule & network config loading and schema validation |
| [tests/test_cli.py](tests/test_cli.py) | 2 | End-to-end CLI `simulate` & log output verification |
| [tests/test_dashboard.py](tests/test_dashboard.py) | 1 | Streamlit `AppTest` render, cycle stepping, fault injection, and reset verification |

Generated report artifacts:
- [reports/pytest_report.html](reports/pytest_report.html)
- [reports/pytest_report.md](reports/pytest_report.md)
- [reports/pytest_report.json](reports/pytest_report.json)
- [reports/pytest_junit.xml](reports/pytest_junit.xml)

---

## Further Documentation

- [Architecture & Sequence Diagrams](docs/architecture.md)
- [Simulated Features vs. Physical LIN Hardware](docs/hardware_vs_simulation.md)
- [Automotive LIN & ECU Validation Interview Q&A](docs/interview_qa.md)
- Sample Traces: [sample_lin_bus.log](logs/sample_lin_bus.log) · [sample_lin_bus.jsonl](logs/sample_lin_bus.jsonl) · [sample_faults.jsonl](logs/sample_faults.jsonl)

---

**Designed & Engineered by Mohammad Hashim**
