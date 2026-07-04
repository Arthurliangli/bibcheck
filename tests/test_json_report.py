import json

from bibcheck.models import Finding
from bibcheck.report.json_report import render_json_report


def test_renders_empty_list():
    assert json.loads(render_json_report([])) == []


def test_renders_finding_fields():
    finding = Finding(
        severity="error",
        entry_key="smith2020",
        checker="missing_fields",
        message="missing journal",
        location="refs.bib",
        fixable=False,
        fix_preview=None,
    )

    output = json.loads(render_json_report([finding]))

    assert len(output) == 1
    assert output[0]["severity"] == "error"
    assert output[0]["entry_key"] == "smith2020"
    assert output[0]["checker"] == "missing_fields"
    assert output[0]["fixable"] is False
