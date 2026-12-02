"""Streamlit Cockpit Dashboard for the Automotive LIN Communication & ECU Testing Simulator."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import time

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from communication import TransactionStatus
from dashboard.theme import (
    LUXURY_COCKPIT_CSS,
    render_banner,
    render_dcm_card,
    render_kpi_strip,
    render_lcm_card,
    render_sidebar_signature,
    render_topology_strip,
    render_tsm_card,
    render_wire_dissector,
)
from faults import FaultType
from protocol import frame_max_ms, header_nominal_ms, response_max_ms
from reports import run_pytest_and_generate_reports
from simulation import SimulationEngine, SimulationState
from slaves import HeadlightMode, LockCommand, SlaveOperatingState

CONFIG_DIR = PROJECT_ROOT / "config"
REPORTS_DIR = PROJECT_ROOT / "reports"
LOGS_DIR = PROJECT_ROOT / "logs"

st.set_page_config(
    page_title="Automotive LIN Telemetry Cockpit",
    page_icon=str(PROJECT_ROOT / "dashboard" / "favicon.svg"),
    layout="wide",
    initial_sidebar_state="expanded",
)


def _get_engine() -> SimulationEngine:
    if "lin_engine" not in st.session_state:
        st.session_state["lin_engine"] = SimulationEngine.from_config_dir(
            config_dir=CONFIG_DIR,
            log_dir=LOGS_DIR,
        )
    return st.session_state["lin_engine"]


def _load_latest_test_report() -> dict[str, object] | None:
    report_path = REPORTS_DIR / "pytest_report.json"
    if not report_path.exists():
        return None
    try:
        return json.loads(report_path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _style_status(val: str) -> str:
    if val == "OK":
        return "color: #2DD4BF; font-weight: 600;"
    if val == "TIMEOUT":
        return "color: #F59E0B; font-weight: 600;"
    return "color: #FB7185; font-weight: 600;"


def main() -> None:
    st.markdown(LUXURY_COCKPIT_CSS, unsafe_allow_html=True)
    engine = _get_engine()

    # ------------------------------------------------------------------
    # Sidebar: Master Lifecycle, Schedule, and Fault Injection Console
    # ------------------------------------------------------------------
    with st.sidebar:
        st.markdown("## Cockpit Controls")
        c1, c2, c3 = st.columns(3)
        if c1.button("Start", type="primary", use_container_width=True):
            engine.start()
        if c2.button("Stop", use_container_width=True):
            engine.stop()
        if c3.button("Reset", use_container_width=True):
            engine.reset()
            st.rerun()

        s1, s2 = st.columns(2)
        if s1.button("Step 1 Slot", use_container_width=True):
            if engine.state == SimulationState.PAUSED:
                engine.start()
            engine.step()
            engine.pause()
        if s2.button("Run 1 Cycle", use_container_width=True):
            if engine.state == SimulationState.PAUSED:
                engine.start()
            engine.run_cycles(1)
            engine.pause()

        tick_interval = st.slider("Live Refresh (s)", 0.2, 2.0, 0.5, 0.1)
        slots_per_tick = st.slider("Slots per Tick", 1, 5, 1, 1)

        st.divider()
        st.markdown("## Schedule Table")
        table_names = engine.master.schedule_manager.table_names()
        active_idx = table_names.index(engine.master.schedule_manager.active_name)
        selected_table = st.selectbox("Active Schedule", table_names, index=active_idx)
        if selected_table != engine.master.schedule_manager.active_name:
            engine.set_active_schedule(selected_table)

        st.divider()
        st.markdown("## Fault Injection Console")
        fault_options = [ft.value for ft in FaultType]
        chosen_fault = st.selectbox("Fault Scenario", fault_options)
        frame_choices = {
            "Any Frame": None,
            "0x10 • LCM Command": 0x10,
            "0x11 • LCM Status": 0x11,
            "0x20 • TSM Telemetry": 0x20,
            "0x30 • DCM Command": 0x30,
            "0x31 • DCM Status": 0x31,
            "0x3C • Diagnostic Req": 0x3C,
        }
        chosen_frame_label = st.selectbox("Target Frame", list(frame_choices.keys()))
        chosen_frame_id = frame_choices[chosen_frame_label]
        count_choice = st.selectbox("Injection Duration", ["1 (One-Shot)", "3 Cycles", "Persistent"])
        count_val = 1 if count_choice.startswith("1") else (3 if count_choice.startswith("3") else None)

        fault_params: dict[str, object] = {}
        if chosen_fault == FaultType.COMMUNICATION_TIMEOUT.value:
            fault_params["delay_ms"] = st.number_input("Delay Beyond Window (ms)", 5.0, 200.0, 25.0, 5.0)
        elif chosen_fault == FaultType.INCORRECT_FRAME_LENGTH.value:
            fault_params["forced_dlc"] = int(st.number_input("Forced DLC (Bytes)", 1, 8, 2, 1))

        f1, f2 = st.columns(2)
        if f1.button("Inject Fault", type="primary", use_container_width=True):
            engine.inject_fault(
                fault_type=FaultType(chosen_fault),
                frame_id=chosen_frame_id,
                count=count_val,
                params=fault_params,
            )
            st.toast(f"Armed {chosen_fault} ({chosen_frame_label})")
        if f2.button("Clear Rules", use_container_width=True):
            engine.clear_fault_rules()

        if st.button("Send Unsolicited Slave Frame", use_container_width=True):
            engine.bus.send_unsolicited_slave_response(
                slave_name=engine.tsm.name,
                frame_id=0x20,
                data=[0x7D, 0x74, 0x00, 0x99],
                sim_time_ms=engine.sim_time_ms,
            )

        active_rules = engine.bus.fault_injector.active_rules()
        if active_rules:
            st.caption(f"Armed Fault Rules: {len(active_rules)}")
            for rule in active_rules:
                fid_txt = f"0x{rule.frame_id:02X}" if rule.frame_id is not None else "ANY"
                rem_txt = "∞" if rule.remaining_count is None else str(rule.remaining_count)
                st.markdown(f"`{rule.fault_type.value}` · `{fid_txt}` · `x{rem_txt}`")

        st.divider()
        st.markdown(render_sidebar_signature(), unsafe_allow_html=True)

    # Advance live simulation when RUNNING
    if engine.state == SimulationState.RUNNING:
        engine.run_steps(slots_per_tick)

    # ------------------------------------------------------------------
    # Cockpit Banner, KPI Telemetry Strip, and Latest Wire Frame Dissector
    # ------------------------------------------------------------------
    snap = engine.get_snapshot()
    m_stats = snap["master_stats"]  # type: ignore[assignment]
    st.markdown(
        render_banner(
            sim_state=str(snap["simulation_state"]),
            master_state=str(snap["master_state"]),
            active_schedule=str(snap["active_schedule"]),
            total_errors=int(m_stats["total_errors"]),
        ),
        unsafe_allow_html=True,
    )
    active_baud = engine.master.schedule_manager.active_table.baud_rate
    st.markdown(
        render_topology_strip(
            master_state=str(snap["master_state"]),
            baud_rate=active_baud,
            slaves=snap["slaves"],  # type: ignore[arg-type]
        ),
        unsafe_allow_html=True,
    )
    st.markdown(render_kpi_strip(snap), unsafe_allow_html=True)

    latest_tx_dict = engine.bus.transactions[-1].to_dict() if engine.bus.transactions else None
    st.markdown(render_wire_dissector(latest_tx_dict), unsafe_allow_html=True)

    # ------------------------------------------------------------------
    # Main Cockpit Views
    # ------------------------------------------------------------------
    tab_live, tab_ecus, tab_sched, tab_errors, tab_tests = st.tabs(
        [
            "Live Bus Monitor",
            "Virtual ECUs & Actuators",
            "Schedule & Protocol",
            "Errors, Timeouts & Faults",
            "Automated Test Suite",
        ]
    )

    with tab_live:
        f_col1, f_col2 = st.columns([2, 1])
        with f_col1:
            filter_mode = st.radio(
                "Stream Filter",
                ["All Frames", "Valid (OK) Only", "Errors & Timeouts Only"],
                horizontal=True,
            )
        with f_col2:
            id_filter = st.selectbox(
                "Frame ID Filter",
                ["All IDs", "0x10", "0x11", "0x20", "0x30", "0x31", "0x3C"],
            )

        txs = engine.bus.transactions
        if filter_mode == "Valid (OK) Only":
            txs = [tx for tx in txs if tx.status == TransactionStatus.OK]
        elif filter_mode == "Errors & Timeouts Only":
            txs = [tx for tx in txs if tx.status != TransactionStatus.OK]
        if id_filter != "All IDs":
            target_fid = int(id_filter, 16)
            txs = [tx for tx in txs if tx.frame_id == target_fid]

        if txs:
            rows = []
            for tx in reversed(txs[-250:]):
                d = tx.to_dict()
                d["break"] = "13b/1b"
                d["sync"] = "0x55"
                rows.append(d)

            df_tx = pd.DataFrame(rows)[
                [
                    "sequence_id",
                    "sim_time_ms",
                    "schedule_name",
                    "break",
                    "sync",
                    "frame_id",
                    "pid",
                    "direction",
                    "publisher",
                    "dlc",
                    "data_hex",
                    "checksum",
                    "checksum_type",
                    "response_time_ms",
                    "status",
                    "error_detail",
                ]
            ]
            styled_df = df_tx.style.map(_style_status, subset=["status"])
            st.dataframe(styled_df, use_container_width=True, hide_index=True, height=430)
        else:
            st.info(
                "No LIN frames match the current filter. Use **Start**, **Step 1 Slot**, or **Run 1 Cycle** in the sidebar."
            )

    with tab_ecus:
        c_lcm, c_tsm, c_dcm = st.columns(3)
        state_choices = [s.value for s in SlaveOperatingState]

        with c_lcm:
            st.markdown(render_lcm_card(engine.lcm.get_status_summary()), unsafe_allow_html=True)
            with st.expander("Command & Operating State • LCM", expanded=True):
                lcm_state = st.selectbox(
                    "LCM State",
                    state_choices,
                    index=state_choices.index(engine.lcm.state.value),
                )
                if lcm_state != engine.lcm.state.value:
                    engine.set_slave_state(engine.lcm.name, SlaveOperatingState(lcm_state))

                mode_names = [m.name for m in HeadlightMode]
                sel_mode = st.selectbox(
                    "Headlight Mode",
                    mode_names,
                    index=mode_names.index(engine.lcm.headlight_mode.name),
                )
                sel_bright = st.slider("Illumination (%)", 0, 100, engine.lcm.brightness_pct)
                chk1, chk2 = st.columns(2)
                sel_hazard = chk1.checkbox("Hazard", value=engine.lcm.hazard_active)
                sel_dome = chk2.checkbox("Dome Light", value=engine.lcm.dome_light_active)
                if st.button("Transmit 0x10 Command", use_container_width=True):
                    engine.set_lighting_command(
                        HeadlightMode[sel_mode], sel_bright, hazard=sel_hazard, dome=sel_dome
                    )

        with c_tsm:
            st.markdown(render_tsm_card(engine.tsm.get_status_summary()), unsafe_allow_html=True)
            with st.expander("Environment & Operating State • TSM", expanded=True):
                tsm_state = st.selectbox(
                    "TSM State",
                    state_choices,
                    index=state_choices.index(engine.tsm.state.value),
                )
                if tsm_state != engine.tsm.state.value:
                    engine.set_slave_state(engine.tsm.name, SlaveOperatingState(tsm_state))

                cabin_c = st.slider("Cabin Temp (°C)", -40.0, 85.0, float(engine.tsm.cabin_temp_c), 0.5)
                ambient_c = st.slider(
                    "Ambient Temp (°C)", -40.0, 85.0, float(engine.tsm.ambient_temp_c), 0.5
                )
                if cabin_c != engine.tsm.cabin_temp_c or ambient_c != engine.tsm.ambient_temp_c:
                    engine.set_environment_temps(cabin_c, ambient_c)

        with c_dcm:
            st.markdown(
                render_dcm_card(engine.dcm.get_status_summary(), engine.dcm.door_ajar_mask),
                unsafe_allow_html=True,
            )
            with st.expander("Actuators & Operating State • DCM", expanded=True):
                dcm_state = st.selectbox(
                    "DCM State",
                    state_choices,
                    index=state_choices.index(engine.dcm.state.value),
                )
                if dcm_state != engine.dcm.state.value:
                    engine.set_slave_state(engine.dcm.name, SlaveOperatingState(dcm_state))

                lock_names = [cmd.name for cmd in LockCommand]
                sel_lock = st.selectbox(
                    "Central Locking", lock_names, index=2 if engine.dcm.locked else 1
                )
                sel_win = st.slider("Window Target (%)", 0, 100, engine.dcm.window_target_pct)
                sel_child = st.checkbox("Child Safety Lock", value=engine.dcm.child_lock_enabled)
                d1, d2, d3, d4 = st.columns(4)
                ajar_mask = (
                    (0x01 if d1.checkbox("FL Ajar", value=bool(engine.dcm.door_ajar_mask & 0x01)) else 0)
                    | (0x02 if d2.checkbox("FR Ajar", value=bool(engine.dcm.door_ajar_mask & 0x02)) else 0)
                    | (0x04 if d3.checkbox("RL Ajar", value=bool(engine.dcm.door_ajar_mask & 0x04)) else 0)
                    | (0x08 if d4.checkbox("RR Ajar", value=bool(engine.dcm.door_ajar_mask & 0x08)) else 0)
                )
                if ajar_mask != engine.dcm.door_ajar_mask:
                    engine.dcm.set_door_ajar(ajar_mask)
                if st.button("Transmit 0x30 Command", use_container_width=True):
                    engine.set_door_command(LockCommand[sel_lock], sel_win, child_lock=sel_child)

    with tab_sched:
        active_tbl = engine.master.schedule_manager.active_table
        st.subheader(f"Active Schedule Matrix · {active_tbl.name}")
        p1, p2, p3, p4 = st.columns(4)
        p1.metric("LIN Revision", active_tbl.lin_version.value)
        p2.metric("Nominal Baud", f"{active_tbl.baud_rate:,} bps")
        p3.metric("Cycle Period", f"{active_tbl.total_cycle_ms():.1f} ms")
        p4.metric("Header Nominal", f"{header_nominal_ms(active_tbl.baud_rate):.2f} ms")

        sched_rows = []
        for idx, entry in enumerate(active_tbl.entries, start=1):
            sched_rows.append(
                {
                    "Slot #": idx,
                    "Frame Name": entry.name,
                    "Frame ID": f"0x{entry.frame_id:02X}",
                    "Direction": entry.direction.value,
                    "DLC": entry.dlc,
                    "Slot Window (ms)": entry.slot_ms,
                    "Response Max (ms)": round(response_max_ms(entry.dlc, active_tbl.baud_rate), 3),
                    "Frame Max (ms)": round(frame_max_ms(entry.dlc, active_tbl.baud_rate), 3),
                    "Timeout Threshold (ms)": entry.resolve_timeout_ms(active_tbl.baud_rate),
                    "Checksum Type": entry.resolve_checksum_type(active_tbl.lin_version).value,
                    "Enabled": entry.enabled,
                }
            )
        st.dataframe(pd.DataFrame(sched_rows), use_container_width=True, hide_index=True)

    with tab_errors:
        col_err1, col_err2 = st.columns([1, 1.35])
        with col_err1:
            st.subheader("Communication Error Counters")
            err_df = pd.DataFrame(
                [
                    {"Error Category": "Timeouts (Missing / Late)", "Count": m_stats["timeouts"]},
                    {"Error Category": "Checksum Mismatch", "Count": m_stats["checksum_errors"]},
                    {"Error Category": "PID Parity Violations", "Count": m_stats["pid_errors"]},
                    {"Error Category": "Frame Length Mismatch", "Count": m_stats["length_errors"]},
                    {"Error Category": "Unexpected / Collision", "Count": m_stats["unexpected_responses"]},
                    {"Error Category": "Invalid Payload Semantics", "Count": m_stats["payload_errors"]},
                ]
            )
            st.dataframe(err_df, use_container_width=True, hide_index=True)

            st.subheader("Timeout Events")
            timeout_txs = [
                tx.to_dict()
                for tx in reversed(engine.bus.transactions)
                if tx.status == TransactionStatus.TIMEOUT
            ]
            if timeout_txs:
                st.dataframe(
                    pd.DataFrame(timeout_txs)[
                        ["sequence_id", "sim_time_ms", "frame_id", "publisher", "response_time_ms", "error_detail"]
                    ],
                    use_container_width=True,
                    hide_index=True,
                )
            else:
                st.caption("No timeout events detected.")

        with col_err2:
            st.subheader("Timestamped Fault Log")
            events = engine.bus.fault_log.recent(150)
            if events:
                st.dataframe(
                    pd.DataFrame([e.to_dict() for e in reversed(events)]),
                    use_container_width=True,
                    hide_index=True,
                    height=420,
                )
            else:
                st.success("No faults recorded during current session.")

    with tab_tests:
        t_head1, t_head2 = st.columns([3, 1])
        with t_head1:
            st.subheader("Automated pytest Validation Suite & Reports")
        with t_head2:
            if st.button("Run Full pytest Suite", type="primary", use_container_width=True):
                with st.spinner("Executing pytest suite and generating HTML/JSON/MD reports..."):
                    summary = run_pytest_and_generate_reports(PROJECT_ROOT, REPORTS_DIR)
                st.success(
                    f"Completed: {summary['passed']}/{summary['total']} passed in {summary['duration_sec']}s"
                )

        report = _load_latest_test_report()
        if report:
            t1, t2, t3, t4, t5 = st.columns(5)
            t1.metric("Total Tests", int(report["total"]))
            t2.metric("Passed", int(report["passed"]))
            t3.metric("Failed", int(report["failed"]))
            t4.metric("Skipped", int(report["skipped"]))
            t5.metric("Duration (s)", float(report["duration_sec"]))
            st.caption(
                f"Generated UTC: `{report.get('generated_at_utc', '')}` · "
                f"HTML: `{report.get('html_report', '')}` · Markdown: `{report.get('markdown_report', '')}`"
            )
            tests_list = report.get("tests", [])
            if tests_list:
                df_tests = pd.DataFrame(tests_list)
                st.dataframe(
                    df_tests.style.map(
                        lambda v: "color: #2DD4BF; font-weight: 600;" if v == "PASSED" else "color: #FB7185; font-weight: 600;",
                        subset=["status"],
                    ),
                    use_container_width=True,
                    hide_index=True,
                    height=390,
                )
        else:
            st.info("No test report found yet. Click **Run Full pytest Suite** to generate reports.")

    if engine.state == SimulationState.RUNNING:
        time.sleep(tick_interval)
        st.rerun()


if __name__ == "__main__":
    main()
