"""Automated pytest runner that generates JSON, HTML, and Markdown test reports."""

from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET


def run_pytest_and_generate_reports(
    project_root: str | Path = ".",
    reports_dir: str | Path = "reports",
) -> dict[str, object]:
    """Execute the pytest suite and emit HTML, JSON, and Markdown reports."""
    root = Path(project_root).resolve()
    rep_dir = Path(reports_dir)
    if not rep_dir.is_absolute():
        rep_dir = root / rep_dir
    rep_dir.mkdir(parents=True, exist_ok=True)

    html_path = rep_dir / "pytest_report.html"
    junit_path = rep_dir / "pytest_junit.xml"
    json_path = rep_dir / "pytest_report.json"
    md_path = rep_dir / "pytest_report.md"

    cmd = [
        sys.executable,
        "-m",
        "pytest",
        f"--html={html_path}",
        "--self-contained-html",
        f"--junitxml={junit_path}",
        "-v",
    ]
    proc = subprocess.run(cmd, cwd=root, capture_output=True, text=True)

    summary = _parse_junit_xml(junit_path)
    summary["generated_at_utc"] = datetime.now(timezone.utc).isoformat()
    summary["exit_code"] = proc.returncode
    summary["html_report"] = str(html_path.relative_to(root))
    summary["markdown_report"] = str(md_path.relative_to(root))

    json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    md_path.write_text(_render_markdown_report(summary), encoding="utf-8")
    return summary


def _parse_junit_xml(junit_path: Path) -> dict[str, object]:
    if not junit_path.exists():
        return {
            "total": 0,
            "passed": 0,
            "failed": 0,
            "errors": 0,
            "skipped": 0,
            "duration_sec": 0.0,
            "tests": [],
        }

    tree = ET.parse(junit_path)
    root = tree.getroot()
    suites = root.findall("testsuite") if root.tag == "testsuites" else [root]

    total = 0
    failures = 0
    errors = 0
    skipped = 0
    duration = 0.0
    cases: list[dict[str, object]] = []

    for suite in suites:
        total += int(suite.attrib.get("tests", 0))
        failures += int(suite.attrib.get("failures", 0))
        errors += int(suite.attrib.get("errors", 0))
        skipped += int(suite.attrib.get("skipped", 0))
        duration += float(suite.attrib.get("time", 0.0))

        for tc in suite.findall("testcase"):
            status = "PASSED"
            message = ""
            if tc.find("failure") is not None:
                status = "FAILED"
                message = tc.find("failure").attrib.get("message", "")  # type: ignore[union-attr]
            elif tc.find("error") is not None:
                status = "ERROR"
                message = tc.find("error").attrib.get("message", "")  # type: ignore[union-attr]
            elif tc.find("skipped") is not None:
                status = "SKIPPED"
                message = tc.find("skipped").attrib.get("message", "")  # type: ignore[union-attr]

            cases.append(
                {
                    "classname": tc.attrib.get("classname", ""),
                    "name": tc.attrib.get("name", ""),
                    "time_sec": round(float(tc.attrib.get("time", 0.0)), 4),
                    "status": status,
                    "message": message,
                }
            )

    passed = max(0, total - failures - errors - skipped)
    return {
        "total": total,
        "passed": passed,
        "failed": failures,
        "errors": errors,
        "skipped": skipped,
        "duration_sec": round(duration, 4),
        "tests": cases,
    }


def _render_markdown_report(summary: dict[str, object]) -> str:
    lines = [
        "# Automotive LIN Simulator — Automated Test Report",
        "",
        f"- **Generated (UTC):** {summary['generated_at_utc']}",
        f"- **Total Tests:** {summary['total']}",
        f"- **Passed:** {summary['passed']}",
        f"- **Failed:** {summary['failed']}",
        f"- **Errors:** {summary['errors']}",
        f"- **Skipped:** {summary['skipped']}",
        f"- **Duration (s):** {summary['duration_sec']}",
        "",
        "| Suite / Module | Test Case | Status | Time (s) |",
        "| :--- | :--- | :---: | ---: |",
    ]
    for tc in summary.get("tests", []):  # type: ignore[attr-defined]
        lines.append(
            f"| `{tc['classname']}` | `{tc['name']}` | **{tc['status']}** | {tc['time_sec']} |"
        )
    return "\n".join(lines) + "\n"
