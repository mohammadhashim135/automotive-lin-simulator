"""Smoke tests for the Streamlit LIN Telemetry Cockpit Dashboard."""

from pathlib import Path

from streamlit.testing.v1 import AppTest


APP_PATH = Path(__file__).resolve().parent.parent / "dashboard" / "app.py"


def test_dashboard_renders_and_steps_cleanly() -> None:
    at = AppTest.from_file(str(APP_PATH), default_timeout=15)
    at.run()
    assert not at.exception
    assert any("Mohammad Hashim" in m.value for m in at.sidebar.markdown)

    # Click "Run 1 Cycle" button in sidebar
    cycle_btn = next(b for b in at.sidebar.button if b.label == "Run 1 Cycle")
    cycle_btn.click().run()
    assert not at.exception

    # Click "Inject Fault" button in sidebar and step 1 slot
    inject_btn = next(b for b in at.sidebar.button if b.label == "Inject Fault")
    inject_btn.click().run()
    assert not at.exception

    step_btn = next(b for b in at.sidebar.button if b.label == "Step 1 Slot")
    step_btn.click().run()
    assert not at.exception

    # Click Reset
    reset_btn = next(b for b in at.sidebar.button if b.label == "Reset")
    reset_btn.click().run()
    assert not at.exception
