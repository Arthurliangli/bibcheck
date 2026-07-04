"""Renders findings as a colored, severity-grouped terminal report."""
from __future__ import annotations

from rich.console import Console
from rich.table import Table

from bibcheck.models import Finding

SEVERITY_ORDER = {"error": 0, "warning": 1, "info": 2}
SEVERITY_COLOR = {"error": "red", "warning": "yellow", "info": "cyan"}
SEVERITY_LABEL = {"error": "ERROR", "warning": "WARN", "info": "INFO"}


def render_terminal_report(findings: list[Finding], console: Console | None = None) -> None:
    """Print a colored, severity-grouped report of findings to the terminal."""
    console = console or Console()

    if not findings:
        console.print("[bold green]No issues found.[/bold green]")
        return

    ordered = sorted(findings, key=lambda f: SEVERITY_ORDER[f.severity])

    table = Table(show_header=True, header_style="bold")
    table.add_column("Severity")
    table.add_column("Entry")
    table.add_column("Message")
    table.add_column("Location")

    for finding in ordered:
        color = SEVERITY_COLOR[finding.severity]
        label = SEVERITY_LABEL[finding.severity]
        table.add_row(
            f"[{color}]{label}[/{color}]",
            finding.entry_key or "-",
            finding.message,
            finding.location or "-",
        )

    console.print(table)

    counts = {sev: sum(1 for f in findings if f.severity == sev) for sev in SEVERITY_ORDER}
    summary = ", ".join(f"{counts[sev]} {sev}" for sev in SEVERITY_ORDER if counts[sev])
    console.print(f"\n[bold]{len(findings)} finding(s):[/bold] {summary}")
