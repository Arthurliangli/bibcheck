from bibcheck.checkers.cite_mismatch import CiteMismatchChecker
from bibcheck.models import Citation, Entry


def make_entry(key: str) -> Entry:
    return Entry(
        key=key,
        entry_type="article",
        fields={"author": "A", "title": "T", "year": "2020", "journal": "J", "volume": "1"},
        source_file="refs.bib",
    )


def test_flags_cited_key_with_no_entry():
    citation = Citation(key="missing2020", source_file="paper.tex", line=10)
    checker = CiteMismatchChecker()

    findings = checker.run([], [citation])

    assert len(findings) == 1
    assert findings[0].severity == "error"
    assert "missing2020" in findings[0].message
    assert "paper.tex:10" in findings[0].message


def test_flags_entry_never_cited():
    entry = make_entry("unused2020")
    checker = CiteMismatchChecker()

    findings = checker.run([entry], [])

    assert len(findings) == 1
    assert findings[0].severity == "warning"
    assert findings[0].entry_key == "unused2020"


def test_no_findings_when_cite_and_entry_match():
    entry = make_entry("smith2020")
    citation = Citation(key="smith2020", source_file="paper.tex", line=5)
    checker = CiteMismatchChecker()

    findings = checker.run([entry], [citation])

    assert findings == []


def test_multiple_citations_of_same_missing_key_produce_one_finding():
    citation_a = Citation(key="missing2020", source_file="paper.tex", line=10)
    citation_b = Citation(key="missing2020", source_file="intro.tex", line=3)
    checker = CiteMismatchChecker()

    findings = checker.run([], [citation_a, citation_b])

    assert len(findings) == 1
    assert findings[0].severity == "error"
    assert "missing2020" in findings[0].message
    assert "paper.tex:10" in findings[0].message
    assert "intro.tex:3" in findings[0].message
