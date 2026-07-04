from bibcheck.checkers.duplicates import DuplicatesChecker
from bibcheck.models import Entry


def make_entry(key: str, title: str, year: str, source_file: str = "refs.bib") -> Entry:
    return Entry(
        key=key,
        entry_type="article",
        fields={"title": title, "year": year, "author": "A", "journal": "J", "volume": "1"},
        source_file=source_file,
    )


def test_flags_near_identical_titles_same_year():
    entry_a = make_entry("smith2020", "Board Diversity and Firm Performance", "2020")
    entry_b = make_entry("smithj2020", "Board diversity and firm performance", "2020")
    checker = DuplicatesChecker()

    findings = checker.run([entry_a, entry_b], [])

    assert len(findings) == 1
    assert findings[0].severity == "warning"
    assert findings[0].fixable is True
    assert findings[0].fix_preview == "merge smithj2020 into smith2020"


def test_does_not_flag_different_titles():
    entry_a = make_entry("smith2020", "Board Diversity and Firm Performance", "2020")
    entry_b = make_entry("jones2021", "CEO Turnover and Subsidiary Exit", "2021")
    checker = DuplicatesChecker()

    findings = checker.run([entry_a, entry_b], [])

    assert findings == []


def test_does_not_flag_similar_title_different_year():
    entry_a = make_entry("smith2020", "Board Diversity and Firm Performance", "2020")
    entry_b = make_entry("smith2015", "Board Diversity and Firm Performance", "2015")
    checker = DuplicatesChecker()

    findings = checker.run([entry_a, entry_b], [])

    assert findings == []


def test_skips_entries_with_no_title():
    entry_a = make_entry("smith2020", "", "2020")
    entry_b = make_entry("jones2021", "", "2021")
    checker = DuplicatesChecker()

    findings = checker.run([entry_a, entry_b], [])

    assert findings == []


def test_high_confidence_cross_file_duplicate_is_not_fixable():
    """Cross-file duplicates should still be reported, but never marked fixable:
    the CLI's --fix scoping only rewrites one bib file at a time, so a
    'fixable' cross-file merge would silently no-op while claiming success."""
    entry_a = make_entry("smith2020", "Board Diversity and Firm Performance", "2020", source_file="refs_a.bib")
    entry_b = make_entry("smithj2020", "Board diversity and firm performance", "2020", source_file="refs_b.bib")
    checker = DuplicatesChecker()

    findings = checker.run([entry_a, entry_b], [])

    assert len(findings) == 1
    assert findings[0].severity == "warning"
    assert findings[0].fixable is False
    assert findings[0].fix_preview is None
