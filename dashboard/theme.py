"""Modern cool automotive cockpit theme (glacier-cyan, cobalt, and titanium) + SVG/HTML cards."""

from __future__ import annotations

import html
from typing import Any


LUXURY_COCKPIT_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500;600&display=swap');

:root {
    --bg-obsidian: #06090F;
    --bg-panel: #0D131F;
    --bg-panel-elev: #131B2B;
    --accent: #38BDF8;
    --accent-bright: #BAE6FD;
    --accent-deep: #2563EB;
    --accent-border: rgba(56, 189, 248, 0.22);
    --platinum: #EDF2F8;
    --muted: #8A99B0;
    --ok: #2DD4BF;
    --warn: #F59E0B;
    --err: #FB7185;
}

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
}

.stApp {
    background:
        radial-gradient(ellipse at 15% -10%, rgba(56, 189, 248, 0.11) 0%, transparent 46%),
        radial-gradient(ellipse at 88% 0%, rgba(37, 99, 235, 0.14) 0%, transparent 48%),
        linear-gradient(180deg, #080C14 0%, #06090F 65%, #04060A 100%);
    color: var(--platinum);
}

.block-container {
    padding-top: 2.6rem !important;
    padding-bottom: 1.75rem !important;
    padding-left: 1.75rem !important;
    padding-right: 1.75rem !important;
    max-width: 100% !important;
    width: 100% !important;
}

header[data-testid="stHeader"] {
    background: transparent !important;
    height: 2.5rem !important;
}

.stAppDeployButton {
    display: none !important;
}

footer { visibility: hidden; }

/* Sidebar Styling */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #090E18 0%, #06090F 100%);
    border-right: 1px solid rgba(56, 189, 248, 0.18);
}

section[data-testid="stSidebar"] h2,
section[data-testid="stSidebar"] h3 {
    font-size: 0.72rem !important;
    letter-spacing: 0.15em;
    text-transform: uppercase;
    color: var(--accent-bright) !important;
    font-weight: 600;
    margin-top: 0.35rem !important;
}

/* Bottom Sidebar Signature Plaque */
.sidebar-signature {
    position: relative;
    padding: 0.85rem 0.95rem;
    margin-top: 0.35rem;
    border-radius: 12px;
    background: linear-gradient(145deg, rgba(19, 27, 43, 0.92) 0%, rgba(9, 13, 22, 0.98) 100%);
    border: 1px solid rgba(56, 189, 248, 0.28);
    box-shadow: 0 10px 26px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(186, 230, 253, 0.10);
}

.sig-top {
    display: flex;
    align-items: center;
    gap: 0.65rem;
}

.sig-crest {
    width: 34px;
    height: 34px;
    border-radius: 9px;
    border: 1px solid rgba(56, 189, 248, 0.55);
    background: linear-gradient(135deg, rgba(56, 189, 248, 0.18), rgba(37, 99, 235, 0.22));
    display: flex;
    align-items: center;
    justify-content: center;
    font-family: 'Space Grotesk', sans-serif;
    font-size: 0.84rem;
    font-weight: 700;
    letter-spacing: 0.06em;
    color: var(--accent-bright);
    flex-shrink: 0;
}

.sig-eyebrow {
    font-size: 0.58rem;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: var(--accent);
    font-weight: 600;
}

.sig-name {
    font-family: 'Space Grotesk', sans-serif;
    font-size: 1.0rem;
    font-weight: 600;
    color: var(--platinum);
    line-height: 1.2;
}

.sig-divider {
    height: 1px;
    background: linear-gradient(90deg, rgba(56, 189, 248, 0.45), transparent);
    margin: 0.55rem 0 0.4rem 0;
}

.sig-meta {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.63rem;
    color: var(--muted);
    letter-spacing: 0.04em;
}

/* Header Banner */
.cockpit-banner {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 1.25rem 1.6rem;
    margin-bottom: 0.95rem;
    border-radius: 16px;
    background:
        radial-gradient(circle at 90% 15%, rgba(56, 189, 248, 0.12), transparent 42%),
        linear-gradient(135deg, rgba(17, 24, 39, 0.96) 0%, rgba(10, 14, 23, 0.98) 100%);
    border: 1px solid rgba(56, 189, 248, 0.24);
    box-shadow:
        0 18px 42px rgba(0, 0, 0, 0.52),
        inset 0 1px 0 rgba(186, 230, 253, 0.10);
}

.cockpit-eyebrow {
    font-size: 0.66rem;
    letter-spacing: 0.22em;
    text-transform: uppercase;
    color: var(--accent);
    margin-bottom: 0.25rem;
    font-weight: 600;
}

.cockpit-title {
    font-family: 'Space Grotesk', sans-serif;
    font-size: 1.85rem;
    font-weight: 600;
    letter-spacing: -0.015em;
    color: var(--platinum);
    line-height: 1.12;
}

.cockpit-subtitle {
    font-size: 0.80rem;
    color: var(--muted);
    margin-top: 0.35rem;
}

.cockpit-subtitle code {
    color: var(--accent-bright);
    background: rgba(56, 189, 248, 0.10);
    border: 1px solid rgba(56, 189, 248, 0.22);
    padding: 0.1rem 0.42rem;
    border-radius: 5px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.74rem;
}

.status-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.46rem 1.0rem;
    border-radius: 999px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.73rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    border: 1px solid rgba(56, 189, 248, 0.25);
    background: rgba(6, 9, 15, 0.84);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.05);
}

.status-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    display: inline-block;
}

.dot-ok { background: var(--ok); box-shadow: 0 0 12px var(--ok); }
.dot-warn { background: var(--warn); box-shadow: 0 0 12px var(--warn); }
.dot-err { background: var(--err); box-shadow: 0 0 12px var(--err); }
.dot-muted { background: var(--muted); }

/* Bus Topology Strip */
.topo-strip {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.7rem;
    padding: 0.68rem 1.1rem;
    margin-bottom: 0.95rem;
    border-radius: 12px;
    background: rgba(13, 19, 31, 0.86);
    border: 1px solid rgba(255, 255, 255, 0.08);
}

.topo-node {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.4rem 0.78rem;
    border-radius: 8px;
    background: rgba(19, 27, 43, 0.92);
    border: 1px solid rgba(56, 189, 248, 0.18);
    font-size: 0.75rem;
}

.topo-node-id {
    font-family: 'JetBrains Mono', monospace;
    color: var(--accent-bright);
    font-weight: 600;
    font-size: 0.69rem;
}

.topo-wire {
    flex: 1;
    height: 2px;
    background: linear-gradient(90deg, rgba(37, 99, 235, 0.35), rgba(56, 189, 248, 0.85), rgba(37, 99, 235, 0.35));
    position: relative;
}

.topo-wire-lbl {
    position: absolute;
    top: -10px;
    left: 50%;
    transform: translateX(-50%);
    background: #0D131F;
    padding: 0 0.45rem;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.61rem;
    letter-spacing: 0.08em;
    color: var(--accent);
    white-space: nowrap;
}

/* KPI Strip */
.kpi-grid {
    display: grid;
    grid-template-columns: repeat(6, minmax(0, 1fr));
    gap: 0.72rem;
    margin-bottom: 0.95rem;
}

@media (max-width: 1100px) {
    .kpi-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
    .topo-strip { flex-wrap: wrap; }
    .topo-wire { display: none; }
}

.kpi-card {
    background: linear-gradient(165deg, rgba(19, 27, 43, 0.94), rgba(11, 16, 26, 0.98));
    border: 1px solid rgba(56, 189, 248, 0.16);
    border-radius: 13px;
    padding: 0.88rem 1rem;
    box-shadow: 0 10px 24px rgba(0, 0, 0, 0.34), inset 0 1px 0 rgba(255, 255, 255, 0.04);
}

.kpi-label {
    font-size: 0.63rem;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--muted);
    margin-bottom: 0.35rem;
}

.kpi-value {
    font-family: 'JetBrains Mono', monospace;
    font-size: 1.32rem;
    font-weight: 600;
    color: var(--platinum);
    line-height: 1.15;
}

.kpi-sub {
    font-size: 0.71rem;
    color: var(--accent-bright);
    margin-top: 0.26rem;
    font-family: 'JetBrains Mono', monospace;
}

/* Wire Frame Dissector */
.wire-strip {
    background: linear-gradient(90deg, rgba(13, 19, 31, 0.97), rgba(18, 26, 42, 0.97));
    border: 1px solid rgba(56, 189, 248, 0.22);
    border-radius: 13px;
    padding: 0.88rem 1.12rem;
    margin-bottom: 1rem;
    box-shadow: 0 10px 26px rgba(0, 0, 0, 0.34);
}

.wire-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 0.62rem;
}

.wire-title {
    font-size: 0.68rem;
    letter-spacing: 0.15em;
    text-transform: uppercase;
    color: var(--accent-bright);
    font-weight: 600;
}

.wire-fields {
    display: grid;
    grid-template-columns: 1fr 0.85fr 1.55fr 2.4fr 1.45fr;
    gap: 0.58rem;
}

@media (max-width: 1000px) {
    .wire-fields { grid-template-columns: 1fr; }
}

.wire-cell {
    background: rgba(6, 9, 15, 0.84);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-top: 2px solid rgba(56, 189, 248, 0.45);
    border-radius: 8px;
    padding: 0.5rem 0.72rem;
}

.wire-cell-lbl {
    font-size: 0.59rem;
    letter-spacing: 0.13em;
    text-transform: uppercase;
    color: var(--muted);
}

.wire-cell-val {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.85rem;
    font-weight: 600;
    color: var(--platinum);
    margin-top: 0.18rem;
}

/* ECU Instrument Cards */
.ecu-card {
    background:
        radial-gradient(circle at 90% 8%, rgba(56, 189, 248, 0.08), transparent 42%),
        linear-gradient(165deg, rgba(19, 27, 43, 0.96) 0%, rgba(10, 14, 23, 0.99) 100%);
    border: 1px solid rgba(56, 189, 248, 0.22);
    border-radius: 15px;
    padding: 1.12rem 1.18rem;
    margin-bottom: 0.85rem;
    box-shadow: 0 14px 32px rgba(0, 0, 0, 0.40), inset 0 1px 0 rgba(255, 255, 255, 0.05);
}

.ecu-top {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    border-bottom: 1px solid rgba(255, 255, 255, 0.07);
    padding-bottom: 0.68rem;
    margin-bottom: 0.78rem;
}

.ecu-nad {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.65rem;
    letter-spacing: 0.14em;
    color: var(--accent);
    text-transform: uppercase;
}

.ecu-name {
    font-family: 'Space Grotesk', sans-serif;
    font-size: 1.2rem;
    font-weight: 600;
    color: var(--platinum);
}

.ecu-dial-row {
    display: flex;
    align-items: center;
    gap: 0.95rem;
    margin-bottom: 0.75rem;
}

.ecu-metric-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 0.28rem 0;
    font-size: 0.81rem;
}

.ecu-metric-k { color: var(--muted); }

.ecu-metric-v {
    font-family: 'JetBrains Mono', monospace;
    font-weight: 600;
    color: var(--platinum);
}

.gauge-track {
    width: 100%;
    height: 7px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.08);
    overflow: hidden;
    margin: 0.4rem 0 0.65rem 0;
}

.gauge-fill-blue {
    height: 100%;
    border-radius: 999px;
    background: linear-gradient(90deg, #2563EB, #38BDF8, #BAE6FD);
}

.gauge-fill-cool {
    height: 100%;
    border-radius: 999px;
    background: linear-gradient(90deg, #38BDF8, #2DD4BF, #F59E0B, #FB7185);
}

.door-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 0.38rem;
    margin: 0.55rem 0;
}

.door-chip {
    text-align: center;
    padding: 0.34rem 0.25rem;
    border-radius: 6px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.69rem;
    font-weight: 600;
    border: 1px solid rgba(255, 255, 255, 0.1);
}

.door-closed { background: rgba(45, 212, 191, 0.12); color: var(--ok); }
.door-ajar { background: rgba(251, 113, 133, 0.18); color: var(--err); border-color: rgba(251, 113, 133, 0.45); }

/* Tabs & Buttons */
button[data-baseweb="tab"] {
    font-size: 0.76rem !important;
    letter-spacing: 0.09em;
    text-transform: uppercase;
    font-weight: 600 !important;
}

div.stButton > button[kind="primary"] {
    background: linear-gradient(135deg, #38BDF8 0%, #2563EB 100%);
    color: #FFFFFF;
    border: none;
    font-weight: 600;
    letter-spacing: 0.03em;
    box-shadow: 0 4px 16px rgba(56, 189, 248, 0.25);
}

div.stButton > button[kind="primary"]:hover {
    background: linear-gradient(135deg, #7DD3FC 0%, #3B82F6 100%);
    color: #FFFFFF;
}
</style>
"""


def render_sidebar_signature() -> str:
    """Render cool brushed-titanium signature plaque at the bottom of the sidebar."""
    return """
    <div class="sidebar-signature">
        <div class="sig-top">
            <div class="sig-crest">MH</div>
            <div>
                <div class="sig-eyebrow">Designed &amp; Engineered By</div>
                <div class="sig-name">Mohammad Hashim</div>
            </div>
        </div>
    </div>
    """


def render_banner(sim_state: str, master_state: str, active_schedule: str, total_errors: int) -> str:
    """Render top modern automotive cockpit header HTML."""
    if total_errors > 0 and sim_state == "RUNNING":
        dot_cls = "dot-warn"
        badge_txt = f"BUS ACTIVE • {total_errors} FAULT(S)"
    elif sim_state == "RUNNING":
        dot_cls = "dot-ok"
        badge_txt = "BUS ACTIVE • NOMINAL"
    elif sim_state == "PAUSED":
        dot_cls = "dot-warn"
        badge_txt = "BUS PAUSED"
    else:
        dot_cls = "dot-muted"
        badge_txt = "BUS STANDBY"

    return f"""
    <div class="cockpit-banner">
        <div>
            <div class="cockpit-eyebrow">Automotive Body-Comfort Sub-Network • Software HIL</div>
            <div class="cockpit-title">Automotive LIN Communication &amp; ECU Telemetry Cockpit</div>
            <div class="cockpit-subtitle">
                Master-Controlled Virtual Channel &nbsp;•&nbsp; Schedule: <code>{html.escape(active_schedule)}</code>
                &nbsp;•&nbsp; Master: <code>{html.escape(master_state)}</code>
            </div>
        </div>
        <div class="status-pill">
            <span class="status-dot {dot_cls}"></span>
            <span>{badge_txt}</span>
        </div>
    </div>
    """


def _dot_for_state(state: str) -> str:
    return {
        "ACTIVE": "dot-ok",
        "RUNNING": "dot-ok",
        "DEGRADED": "dot-warn",
        "PAUSED": "dot-warn",
        "SLEEP": "dot-muted",
        "STOPPED": "dot-muted",
        "OFFLINE": "dot-err",
    }.get(state, "dot-muted")


def render_topology_strip(master_state: str, baud_rate: int, slaves: list[dict[str, Any]]) -> str:
    """Render live single-wire LIN bus topology bar connecting Master to all 3 ECUs."""
    node_html = [
        f'<div class="topo-node">'
        f'<span class="status-dot {_dot_for_state(master_state)}"></span>'
        f'<span class="topo-node-id">MASTER</span>'
        f'<span>Body Controller</span>'
        f'</div>'
    ]
    for idx, sl in enumerate(slaves):
        short_name = str(sl["name"]).replace("_", " ").replace(" Module", "")
        node_html.append(
            f'<div class="topo-wire">'
            f'<span class="topo-wire-lbl">{"LIN 19.2k" if idx == 0 else f"{baud_rate // 1000:.1f}k"}</span>'
            f'</div>'
            f'<div class="topo-node">'
            f'<span class="status-dot {_dot_for_state(str(sl["state"]))}"></span>'
            f'<span class="topo-node-id">{html.escape(str(sl["nad"]))}</span>'
            f'<span>{html.escape(short_name)}</span>'
            f'</div>'
        )
    return f'<div class="topo-strip">{"".join(node_html)}</div>'


def render_kpi_strip(snap: dict[str, Any]) -> str:
    """Render 6 cool telemetry KPI cards."""
    ms = snap["master_stats"]
    slots = int(ms["slots_executed"])
    ok = int(ms["frames_ok"])
    health_pct = f"{(ok / slots * 100.0):.1f}%" if slots > 0 else "100.0%"
    return f"""
    <div class="kpi-grid">
        <div class="kpi-card">
            <div class="kpi-label">Virtual Bus Clock</div>
            <div class="kpi-value">{snap['sim_time_ms']:.1f} ms</div>
            <div class="kpi-sub">Step #{snap['step_count']}</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-label">Active Schedule</div>
            <div class="kpi-value" style="font-size:0.95rem;padding-top:0.2rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{html.escape(str(snap['active_schedule']))}</div>
            <div class="kpi-sub">Master: {html.escape(str(snap['master_state']))}</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-label">Slots Executed</div>
            <div class="kpi-value">{slots}</div>
            <div class="kpi-sub">Bus Health: {health_pct}</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-label">Valid Frames (OK)</div>
            <div class="kpi-value" style="color:#2DD4BF;">{ok}</div>
            <div class="kpi-sub">PID + Checksum Pass</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-label">Timeout Events</div>
            <div class="kpi-value" style="color:{'#F59E0B' if ms['timeouts'] else '#EDF2F8'};">{ms['timeouts']}</div>
            <div class="kpi-sub">Missing / Late Resp</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-label">Comm Errors</div>
            <div class="kpi-value" style="color:{'#FB7185' if ms['total_errors'] else '#EDF2F8'};">{ms['total_errors']}</div>
            <div class="kpi-sub">Armed Rules: {snap['active_fault_rules']}</div>
        </div>
    </div>
    """


def render_wire_dissector(tx_dict: dict[str, Any] | None) -> str:
    """Render latest LIN frame broken into Break, Sync, PID, Data, and Checksum."""
    if not tx_dict:
        return """
        <div class="wire-strip">
            <div class="wire-header">
                <span class="wire-title">Latest LIN Wire Frame Dissector</span>
                <span style="font-size:0.74rem;color:#8A99B0;">Awaiting first master header...</span>
            </div>
            <div class="wire-fields">
                <div class="wire-cell"><div class="wire-cell-lbl">Break Field</div><div class="wire-cell-val">13b Dom / 1b Rec</div></div>
                <div class="wire-cell"><div class="wire-cell-lbl">Sync Field</div><div class="wire-cell-val">0x55</div></div>
                <div class="wire-cell"><div class="wire-cell-lbl">Frame ID / PID</div><div class="wire-cell-val">--</div></div>
                <div class="wire-cell"><div class="wire-cell-lbl">Data Payload</div><div class="wire-cell-val">--</div></div>
                <div class="wire-cell"><div class="wire-cell-lbl">Checksum</div><div class="wire-cell-val">--</div></div>
            </div>
        </div>
        """

    status = str(tx_dict["status"])
    status_color = "#2DD4BF" if status == "OK" else ("#F59E0B" if status == "TIMEOUT" else "#FB7185")
    return f"""
    <div class="wire-strip">
        <div class="wire-header">
            <span class="wire-title">
                Frame #{tx_dict['sequence_id']} &nbsp;•&nbsp; {html.escape(str(tx_dict['publisher']))}
                &nbsp;({html.escape(str(tx_dict['direction']))})
            </span>
            <span style="font-family:'JetBrains Mono',monospace;font-size:0.75rem;color:{status_color};font-weight:600;">
                {html.escape(status)} &nbsp;•&nbsp; {tx_dict['response_time_ms']} ms
            </span>
        </div>
        <div class="wire-fields">
            <div class="wire-cell">
                <div class="wire-cell-lbl">Break Field</div>
                <div class="wire-cell-val">13b Dom / 1b Rec</div>
            </div>
            <div class="wire-cell">
                <div class="wire-cell-lbl">Sync Field</div>
                <div class="wire-cell-val">0x55</div>
            </div>
            <div class="wire-cell">
                <div class="wire-cell-lbl">Frame ID / PID</div>
                <div class="wire-cell-val">{html.escape(str(tx_dict['frame_id']))} &rarr; {html.escape(str(tx_dict['pid']))}</div>
            </div>
            <div class="wire-cell">
                <div class="wire-cell-lbl">Data Field ({tx_dict['dlc']} Bytes)</div>
                <div class="wire-cell-val">{html.escape(str(tx_dict['data_hex']))}</div>
            </div>
            <div class="wire-cell">
                <div class="wire-cell-lbl">Checksum ({html.escape(str(tx_dict['checksum_type']))})</div>
                <div class="wire-cell-val">{html.escape(str(tx_dict['checksum']))}</div>
            </div>
        </div>
    </div>
    """


def _state_badge_html(state: str) -> str:
    return (
        f'<span class="status-pill" style="padding:0.25rem 0.65rem;font-size:0.67rem;">'
        f'<span class="status-dot {_dot_for_state(state)}"></span>{html.escape(state)}</span>'
    )


def _svg_ring_dial(pct: float, label: str, accent: str = "#38BDF8") -> str:
    """Render a sleek circular SVG instrument gauge."""
    clamped = max(0.0, min(100.0, pct))
    circumference = 2 * 3.14159 * 24
    offset = circumference * (1.0 - clamped / 100.0)
    return f"""
    <svg width="62" height="62" viewBox="0 0 62 62" style="flex-shrink:0;">
        <circle cx="31" cy="31" r="24" fill="none" stroke="rgba(255,255,255,0.08)" stroke-width="5" />
        <circle cx="31" cy="31" r="24" fill="none" stroke="{accent}" stroke-width="5"
                stroke-linecap="round"
                stroke-dasharray="{circumference:.2f}" stroke-dashoffset="{offset:.2f}"
                transform="rotate(-90 31 31)" />
        <text x="31" y="34" text-anchor="middle" fill="#EDF2F8"
              font-family="JetBrains Mono, monospace" font-size="11" font-weight="600">{html.escape(label)}</text>
    </svg>
    """


def render_lcm_card(summary: dict[str, Any]) -> str:
    bright = int(summary["brightness_pct"])
    dial = _svg_ring_dial(bright, f"{bright}%", "#38BDF8")
    return f"""
    <div class="ecu-card">
        <div class="ecu-top">
            <div>
                <div class="ecu-nad">NAD {html.escape(str(summary['nad']))} &nbsp;•&nbsp; RX 0x10 / TX 0x11</div>
                <div class="ecu-name">Lighting Control Module</div>
            </div>
            {_state_badge_html(str(summary['state']))}
        </div>
        <div class="ecu-dial-row">
            {dial}
            <div style="flex:1;">
                <div class="ecu-metric-row"><span class="ecu-metric-k">Headlight Mode</span><span class="ecu-metric-v">{html.escape(str(summary['headlight_mode']))}</span></div>
                <div class="ecu-metric-row"><span class="ecu-metric-k">Hazard / Dome</span><span class="ecu-metric-v">{'ON' if summary['hazard_active'] else 'OFF'} / {'ON' if summary['dome_light_active'] else 'OFF'}</span></div>
            </div>
        </div>
        <div class="gauge-track"><div class="gauge-fill-blue" style="width:{bright}%;"></div></div>
        <div class="ecu-metric-row"><span class="ecu-metric-k">Bulb Integrity</span><span class="ecu-metric-v" style="color:{'#FB7185' if summary['bulb_fault'] else '#2DD4BF'};">{'FAULT' if summary['bulb_fault'] else 'NOMINAL'}</span></div>
        <div class="ecu-metric-row"><span class="ecu-metric-k">TX / RX / Rejected</span><span class="ecu-metric-v">{summary['published']} / {summary['received']} / {summary['invalid_requests']}</span></div>
    </div>
    """


def render_tsm_card(summary: dict[str, Any]) -> str:
    cabin = float(summary["cabin_temp_c"])
    ambient = float(summary["ambient_temp_c"])
    pct = max(0.0, min(100.0, (cabin + 40.0) / 125.0 * 100.0))
    accent = "#FB7185" if summary["over_temp"] else "#2DD4BF"
    dial = _svg_ring_dial(pct, f"{cabin:.0f}°", accent)
    return f"""
    <div class="ecu-card">
        <div class="ecu-top">
            <div>
                <div class="ecu-nad">NAD {html.escape(str(summary['nad']))} &nbsp;•&nbsp; TX 0x20</div>
                <div class="ecu-name">Temperature Sensor Module</div>
            </div>
            {_state_badge_html(str(summary['state']))}
        </div>
        <div class="ecu-dial-row">
            {dial}
            <div style="flex:1;">
                <div class="ecu-metric-row"><span class="ecu-metric-k">Cabin Climate</span><span class="ecu-metric-v">{cabin:.1f} &deg;C</span></div>
                <div class="ecu-metric-row"><span class="ecu-metric-k">Exterior Ambient</span><span class="ecu-metric-v">{ambient:.1f} &deg;C</span></div>
            </div>
        </div>
        <div class="gauge-track"><div class="gauge-fill-cool" style="width:{pct:.1f}%;"></div></div>
        <div class="ecu-metric-row"><span class="ecu-metric-k">Thermal Status</span><span class="ecu-metric-v" style="color:{'#FB7185' if summary['over_temp'] else '#2DD4BF'};">{'OVER-TEMP' if summary['over_temp'] else 'NOMINAL'}</span></div>
        <div class="ecu-metric-row"><span class="ecu-metric-k">Sample Counter · TX / Err</span><span class="ecu-metric-v">#{summary['sample_counter']} · {summary['published']} / {summary['invalid_requests']}</span></div>
    </div>
    """


def render_dcm_card(summary: dict[str, Any], ajar_mask_int: int) -> str:
    win_pos = int(summary["window_pos_pct"])
    dial = _svg_ring_dial(win_pos, f"{win_pos}%", "#38BDF8")
    doors = [("FL", 0x01), ("FR", 0x02), ("RL", 0x04), ("RR", 0x08)]
    chips = []
    for label, bit in doors:
        is_open = bool(ajar_mask_int & bit)
        cls = "door-ajar" if is_open else "door-closed"
        state_txt = "AJAR" if is_open else "SHUT"
        chips.append(f'<div class="door-chip {cls}">{label}: {state_txt}</div>')
    return f"""
    <div class="ecu-card">
        <div class="ecu-top">
            <div>
                <div class="ecu-nad">NAD {html.escape(str(summary['nad']))} &nbsp;•&nbsp; RX 0x30 / TX 0x31</div>
                <div class="ecu-name">Door Control Module</div>
            </div>
            {_state_badge_html(str(summary['state']))}
        </div>
        <div class="ecu-dial-row">
            {dial}
            <div style="flex:1;">
                <div class="ecu-metric-row"><span class="ecu-metric-k">Central Locking</span><span class="ecu-metric-v">{'LOCKED' if summary['locked'] else 'UNLOCKED'}</span></div>
                <div class="ecu-metric-row"><span class="ecu-metric-k">Window Target</span><span class="ecu-metric-v">{summary['window_target_pct']}%</span></div>
            </div>
        </div>
        <div class="door-grid">{''.join(chips)}</div>
        <div class="ecu-metric-row"><span class="ecu-metric-k">Child Lock / Anti-Pinch</span><span class="ecu-metric-v">{'ON' if summary['child_lock'] else 'OFF'} / {'FAULT' if summary['anti_pinch_fault'] else 'OK'}</span></div>
        <div class="ecu-metric-row"><span class="ecu-metric-k">TX / RX / Rejected</span><span class="ecu-metric-v">{summary['published']} / {summary['received']} / {summary['invalid_requests']}</span></div>
    </div>
    """
