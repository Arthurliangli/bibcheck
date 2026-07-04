"""Renders findings as machine-readable JSON."""
from __future__ import annotations

import json
from dataclasses import asdict

from bibcheck.models import Finding


def render_json_report(findings: list[Finding]) -> str:
    """Serialize findings to a JSON string: a top-level list of Finding objects."""
    return json.dumps([asdict(f) for f in findings], indent=2)
