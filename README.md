# 🚘 Automotive LIN Simulator

### A virtual vehicle network. Real protocol rules. Zero hardware required.

Explore master–slave communication across virtual body ECUs, inject communication faults, and inspect every frame in a terminal or interactive telemetry cockpit.

<p align="center">
  <strong>LIN 2.2A / 1.3</strong> &nbsp;·&nbsp;
  <strong>Python</strong> &nbsp;·&nbsp;
  <strong>Streamlit</strong> &nbsp;·&nbsp;
  <strong>pytest</strong>
</p>

---

## 🚦 What is this?

This is a hardware-independent **Software-in-the-Loop (SIL) simulator** for automotive LIN networks. A virtual master runs configurable schedule tables, sends protocol-valid frames over a software bus, and communicates with three virtual ECUs. Fault injection lets you explore timeouts, corrupted frames, and invalid payloads. A deterministic virtual clock keeps runs repeatable.

Run scenarios from the command line, inspect traffic in the Streamlit cockpit, or use the protocol and ECU modules as a starting point for embedded network experiments.

> **Scope:** The simulator models protocol behavior and byte-level frames. It does not model physical bus voltages, transceiver behavior, or electrical noise.

## ✨ Highlights

| | Capability | What you can explore |
|---|---|---|
| 🚌 | **LIN protocol engine** | Break, sync, protected identifier parity, frame encoding, and Classic / Enhanced checksums. |
| ⏱️ | **Master scheduler** | Cyclic schedule tables, slot timing, response timeouts, and cached TX/RX data. |
| 🚗 | **Three virtual ECUs** | Lighting controls, cabin and ambient temperatures, door locks, and window actuation. |
| 🧪 | **Fault injection** | Missing responses, checksum and PID corruption, bad lengths, timeouts, unexpected responses, and invalid payloads. |
| 📊 | **Telemetry cockpit** | Monitor bus traffic, inspect frames, operate ECU controls, and inject faults interactively. |
| ✅ | **Repeatable validation** | 150 pytest cases covering protocol rules, boundaries, simulation, CLI, and dashboard behavior. |

## 🧭 How it fits together

```mermaid
flowchart LR
    C["JSON configuration<br/>network + schedules"] --> M["LIN master<br/>schedule runner"]
    M <--> B["Virtual LIN bus<br/>frames + logs"]
    B <--> E["Virtual ECUs<br/>LCM · TSM · DCM"]
    F["Fault injector"] --> B
    M --> P["Protocol layer<br/>PID · checksum · codec"]
    E --> P
    B --> L["Trace logs"]
    M --> D["CLI / Streamlit cockpit"]
    M --> T["pytest validation"]
```

## 🚀 Quick start

### Requirements

- Python 3.10 or newer
- pip

### Install

```bash
git clone https://github.com/mohammadhashim135/automotive-lin-simulator.git
cd automotive-lin-simulator

python3 -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Run a simulation

```bash
# Three clean cycles, followed by diagnostic and demo fault scenarios
python main.py simulate --cycles 3

# Run clean bus traffic only
python main.py simulate --cycles 3 --no-faults

# Write sample bus and fault traces
python main.py generate-samples
```

### Open the telemetry cockpit

```bash
python main.py dashboard
# Or: streamlit run dashboard/app.py
```

Streamlit prints the local URL (usually `http://localhost:8501`).

## 🚙 Virtual ECUs

| ECU | Address | Simulated behavior |
|---|---:|---|
| **Lighting Control Module (LCM)** | `0x01` | Headlight mode and brightness, hazard and dome flags, bulb fault status. |
| **Temperature Sensor Module (TSM)** | `0x02` | Cabin and ambient temperature telemetry, over-temperature status, sample counter. |
| **Door Control Module (DCM)** | `0x03` | Central locking, window position, child lock, door-ajar mask, anti-pinch status. |

Slaves support `ACTIVE`, `DEGRADED`, `SLEEP`, and `OFFLINE` states. The configured schedule tables are `Normal_Operation`, `Fast_Sensor_Poll`, and `Diagnostic_Check`.

### Frame allocation

| ID | Publisher → subscriber | DLC | Use |
|---:|---|---:|---|
| `0x10` | Master → LCM | 4 | Lighting command |
| `0x11` | LCM → Master | 4 | Lighting status |
| `0x20` | TSM → Master | 4 | Temperature telemetry |
| `0x30` | Master → DCM | 3 | Door and window command |
| `0x31` | DCM → Master | 4 | Door status |
| `0x3C` | Master → all slaves | 8 | Diagnostic sleep / wakeup request |

## 🔬 Protocol model

- **PID parity:** 6-bit frame ID plus LIN `P0` and `P1` parity bits.
- **Checksums:** LIN 1.3 uses Classic checksum; LIN 2.x uses Enhanced checksum for IDs `0x00–0x3B` and Classic for diagnostic/reserved IDs `0x3C–0x3F`.
- **Timing:** At the default `19,200 bps`, the bit time is approximately `52.08 µs`. Response timeout thresholds are derived from nominal response time and configurable slot timing.
- **Virtual time:** `SimulationEngine.step()` advances by the scheduled slot duration, making automated runs deterministic.

The simulator represents logical protocol state and byte-level framing; physical 12 V waveforms, transceiver slew rates, and oscillator drift are outside its model. See [the hardware comparison](docs/hardware_vs_simulation.md).

## 🧰 Run validation

```bash
# Run pytest
pytest

# Or run the project report command
python main.py test-report
```

The test suite can generate HTML, Markdown, JSON, and JUnit XML reports under `reports/`.

## 🗂️ Project map

```text
automotive-lin-simulator/
├── communication/   # Virtual bus, transactions, and logging
├── config/          # Network settings and schedule tables
├── dashboard/       # Streamlit cockpit and theme
├── docs/            # Architecture and engineering notes
├── faults/          # Fault rules and timestamped fault log
├── master/          # LIN master, schedules, and config loader
├── protocol/        # Frames, PID parity, checksums, codec, timing
├── simulation/      # Orchestration and deterministic virtual clock
├── slaves/          # Lighting, temperature, and door ECUs
├── tests/           # pytest validation suite
├── logs/            # Bus traces and fault logs
└── main.py          # CLI entry point
```

## 📚 Further reading

- [Architecture and execution flow](docs/architecture.md)
- [Simulation vs. physical LIN hardware](docs/hardware_vs_simulation.md)
- [Automotive LIN and ECU validation Q&A](docs/interview_qa.md)

---

Developed by [Mohammad Hashim](https://github.com/mohammadhashim135).
