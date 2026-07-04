from bibcheck.checkers.missing_fields import MissingFieldsChecker
from bibcheck.models import Entry


def test_flags_missing_required_field():
    entry = Entry(
        key="smith2020",
        entry_type="article",
        fields={"author": "Smith, John", "title": "A Paper", "year": "2020"},
        source_file="refs.bib",
    )
    checker = MissingFieldsChecker()

    findings = checker.run([entry], [])

    assert len(findings) == 1
    assert findings[0].severity == "error"
    assert findings[0].entry_key == "smith2020"
    assert "journal" in findings[0].message
    assert "volume" in findings[0].message


def test_passes_when_all_required_fields_present():
    entry = Entry(
        key="smith2020",
        entry_type="article",
        fields={
            "author": "Smith, John",
            "title": "A Paper",
            "year": "2020",
            "journal": "Journal of Testing",
            "volume": "5",
        },
        source_file="refs.bib",
    )
    checker = MissingFieldsChecker()

    findings = checker.run([entry], [])

    assert findings == []


def test_unknown_entry_type_uses_default_required_fields():
    entry = Entry(
        key="misc1",
        entry_type="online",
        fields={"author": "Smith, John", "title": "A Page"},
        source_file="refs.bib",
    )
    checker = MissingFieldsChecker()

    findings = checker.run([entry], [])

    assert len(findings) == 1
    assert "year" in findings[0].message
