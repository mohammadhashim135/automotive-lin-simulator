# System Architecture — Automotive LIN Communication & ECU Testing Simulator

## 1. Layered Software Architecture

```mermaid
flowchart TB
    subgraph UI["Presentation & Entrypoints"]
        CLI["main.py (CLI Runner)"]
        DASH["dashboard/app.py (Streamlit Dashboard)"]
        TESTS["tests/ (pytest Validation Suite)"]
    end

    subgraph SIM["Simulation Orchestration (simulation/)"]
        ENG["SimulationEngine (Virtual Clock, Lifecycle, ECU Helpers)"]
    end

    subgraph NET["Network Nodes & Virtual Channel"]
        MASTER["master/ (LINMaster, ScheduleTable, ScheduleManager)"]
        BUS["communication/ (VirtualLINBus, CommLogger)"]
        FAULTS["faults/ (FaultInjector, FaultLog)"]
        subgraph SLAVES["slaves/ (Virtual ECUs)"]
            LCM["LightingControlModule (0x10 / 0x11)"]
            TSM["TemperatureSensorModule (0x20)"]
            DCM["DoorControlModule (0x30 / 0x31)"]
        end
    end

    subgraph PROTO["Core LIN Protocol Layer (protocol/)"]
        FRAME["LINHeader / LINFrame / BreakField"]
        PARITY["PID Parity (P0, P1)"]
        CHK["Classic & Enhanced Checksum"]
        TIMING["Simulated UART Timing Math"]
        CODEC["Wire Frame Encoder / Decoder / Validator"]
    end

    subgraph ARTIFACTS["Configuration, Logs & Reports"]
        CFG["config/ (network_config.json, schedule_tables.json)"]
        LOGS["logs/ (sample_lin_bus.log, sample_lin_bus.jsonl, sample_faults.jsonl)"]
        REP["reports/ (pytest_report.html, pytest_report.json, pytest_report.md)"]
    end

    CLI --> ENG
    DASH --> ENG
    TESTS --> PROTO
    TESTS --> ENG

    ENG --> MASTER
    ENG --> SLAVES
    ENG --> BUS
    ENG --> FAULTS

    MASTER <--> BUS
    BUS <--> FAULTS
    FAULTS <--> SLAVES

    MASTER --> PROTO
    SLAVES --> PROTO
    BUS --> LOGS
    FAULTS --> LOGS
    CFG --> ENG
    TESTS --> REP
```

## 2. Master–Slave Slot Execution Sequence

```mermaid
sequenceDiagram
    participant M as LINMaster
    participant B as VirtualLINBus
    participant F as FaultInjector
    participant S as Virtual Slave ECU

    M->>M: Select next enabled ScheduleEntry
    M->>B: execute_slot(LINHeader[Break, 0x55, PID], direction, dlc, timeout_ms)
    B->>F: Check INVALID_PID rule
    alt PID Fault Active
        F-->>B: Corrupt PID bit
        B->>S: Deliver corrupted header
        S-->>B: Reject InvalidPIDError
        B-->>M: TransactionStatus.PID_ERROR
    else Valid Header
        alt SLAVE_TO_MASTER
            B->>S: handle_header_request(header)
            S-->>B: SlaveResponse(data)
            B->>F: Check MISSING / TIMEOUT / LENGTH / PAYLOAD / CHECKSUM
            B-->>M: BusTransaction (OK or specific error)
        else MASTER_TO_SLAVE
            B->>F: Check UNEXPECTED / LENGTH / PAYLOAD / CHECKSUM
            B->>S: handle_master_frame(LINFrame)
            S-->>B: Accepted / Invalid Request
            B-->>M: BusTransaction (OK or specific error)
        end
    end
```

## 3. Timing Assumptions (Software Simulation)

- **Nominal Baud Rate**: Default `19200 bps` ($T_{\text{bit}} \approx 52.08\,\mu\text{s}$), configurable in `config/schedule_tables.json`.
- **Header Duration**: $T_{\text{Header}} = (13_{\text{break}} + 1_{\text{delim}} + 10_{\text{sync}} + 10_{\text{pid}}) \cdot T_{\text{bit}} = 34 \cdot T_{\text{bit}} \approx 1.77\,\text{ms}$.
- **Response Timeout**: $T_{\text{Response\_Max}} = 1.4 \times 10 \cdot (\text{DLC} + 1) \cdot T_{\text{bit}}$ (floored at `5.0 ms` per slot unless overridden in `ScheduleEntry`).
- **Deterministic Virtual Clock**: `SimulationEngine.step()` advances `sim_time_ms` by `entry.slot_ms`, guaranteeing 100% reproducible timestamps and zero OS-scheduler timing jitter during `pytest` runs.
