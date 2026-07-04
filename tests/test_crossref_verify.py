from bibcheck.checkers.crossref_verify import CrossrefVerifyChecker
from bibcheck.crossref.client import CrossrefResult, CrossrefUnavailableError
from bibcheck.models import Entry


class FakeClient:
    def __init__(self, result=None, raise_unavailable=False):
        self.result = result
        self.raise_unavailable = raise_unavailable

    def lookup(self, doi, title, authors):
        if self.raise_unavailable:
            raise CrossrefUnavailableError("network down")
        return self.result


def make_entry(key: str, title: str, year: str) -> Entry:
    return Entry(
        key=key,
        entry_type="article",
        fields={"title": title, "year": year, "author": "Smith, John"},
        source_file="refs.bib",
    )


def test_flags_year_mismatch():
    entry = make_entry("smith2020", "A Great Paper", "2019")
    client = FakeClient(result=CrossrefResult(found=True, title="A Great Paper", year="2020"))
    checker = CrossrefVerifyChecker(client=client)

    findings = checker.run([entry], [])

    assert len(findings) == 1
    assert findings[0].severity == "error"
    assert "2019" in findings[0].message
    assert "2020" in findings[0].message


def test_flags_title_mismatch():
    entry = make_entry("smith2020", "A Totally Different Title About Nothing", "2020")
    client = FakeClient(result=CrossrefResult(found=True, title="A Great Paper", year="2020"))
    checker = CrossrefVerifyChecker(client=client)

    findings = checker.run([entry], [])

    assert any(f.severity == "warning" and "title differs" in f.message for f in findings)


def test_no_findings_when_entry_matches_crossref():
    entry = make_entry("smith2020", "A Great Paper", "2020")
    client = FakeClient(result=CrossrefResult(found=True, title="A Great Paper", year="2020"))
    checker = CrossrefVerifyChecker(client=client)

    findings = checker.run([entry], [])

    assert findings == []


def test_skips_entry_not_found_on_crossref():
    entry = make_entry("obscure2020", "An Obscure Working Paper", "2020")
    client = FakeClient(result=CrossrefResult(found=False))
    checker = CrossrefVerifyChecker(client=client)

    findings = checker.run([entry], [])

    assert findings == []


def test_degrades_to_warning_when_crossref_unreachable():
    entry = make_entry("smith2020", "A Great Paper", "2020")
    client = FakeClient(raise_unavailable=True)
    checker = CrossrefVerifyChecker(client=client)

    findings = checker.run([entry], [])

    assert len(findings) == 1
    assert findings[0].severity == "warning"
    assert "unreachable" in findings[0].message
    assert findings[0].entry_key is None


def test_skips_entries_with_no_title():
    entry = make_entry("notitle2020", "", "2020")
    client = FakeClient(result=CrossrefResult(found=True))
    checker = CrossrefVerifyChecker(client=client)

    findings = checker.run([entry], [])

    assert findings == []
