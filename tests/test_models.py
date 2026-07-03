from bibcheck.models import Citation, Entry, Finding


def test_entry_holds_key_type_fields_and_source():
    entry = Entry(
        key="smith2020",
        entry_type="article",
        fields={"title": "A Paper", "year": "2020"},
        source_file="refs.bib",
    )

    assert entry.key == "smith2020"
    assert entry.entry_type == "article"
    assert entry.fields["title"] == "A Paper"
    assert entry.source_file == "refs.bib"
    assert entry.line is None


def test_citation_holds_key_source_and_line():
    citation = Citation(key="smith2020", source_file="paper.tex", line=10)

    assert citation.key == "smith2020"
    assert citation.source_file == "paper.tex"
    assert citation.line == 10


def test_finding_defaults_fix_preview_to_none():
    finding = Finding(
        severity="error",
        entry_key="smith2020",
        checker="missing_fields",
        message="missing journal",
        location="refs.bib",
        fixable=False,
    )

    assert finding.severity == "error"
    assert finding.fix_preview is None
