from io import StringIO

from rich.console import Console

from bibcheck.models import Finding
from bibcheck.report.terminal import render_terminal_report


def make_finding(severity: str, key: str, message: str) -> Finding:
    return Finding(
        severity=severity,
        entry_key=key,
        checker="test_checker",
        message=message,
        location="refs.bib",
        fixable=False,
    )


def test_prints_no_issues_message_when_empty():
    buffer = StringIO()
    console = Console(file=buffer, force_terminal=False, width=120)

    render_terminal_report([], console=console)

    assert "No issues found" in buffer.getvalue()


def test_prints_findings_grouped_with_summary():
    buffer = StringIO()
    console = Console(file=buffer, force_terminal=False, width=120)
    findings = [
        make_finding("warning", "b2021", "some warning"),
        make_finding("error", "a2020", "some error"),
    ]

    render_terminal_report(findings, console=console)
    output = buffer.getvalue()

    assert "ERROR" in output
    assert "WARN" in output
    assert "a2020" in output
    assert "b2021" in output
    assert "2 finding(s)" in output
    assert "1 error" in output
    assert "1 warning" in output
