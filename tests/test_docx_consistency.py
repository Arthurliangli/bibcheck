from bibcheck.checkers.docx_consistency import DocxConsistencyChecker
from bibcheck.models import DocxCitation


def make_citation(
    manager: str, raw_id: str, title: str, year: str, field_index: int
) -> DocxCitation:
    return DocxCitation(
        manager=manager,
        raw_id=raw_id,
        title=title,
        year=year,
        authors="Someone",
        source_file="paper.docx",
        field_index=field_index,
    )


def test_flags_mixed_reference_managers():
    citations = [
        make_citation("endnote", "1", "A Great Paper", "2020", 0),
        make_citation("zotero_mendeley", "ITEM-2", "A Different Paper", "2021", 1),
    ]
    checker = DocxConsistencyChecker()

    findings = checker.run(citations)

    mixed_manager_findings = [f for f in findings if "multiple reference managers" in f.message]
    assert len(mixed_manager_findings) == 1
    assert mixed_manager_findings[0].severity == "warning"
    assert "endnote" in mixed_manager_findings[0].message
    assert "zotero_mendeley" in mixed_manager_findings[0].message


def test_no_mixed_manager_finding_when_single_manager_used():
    citations = [
        make_citation("endnote", "1", "A Great Paper", "2020", 0),
        make_citation("endnote", "2", "A Different Paper", "2021", 1),
    ]
    checker = DocxConsistencyChecker()

    findings = checker.run(citations)

    assert not any("multiple reference managers" in f.message for f in findings)


def test_flags_cross_manager_duplicate_same_title_and_year():
    citations = [
        make_citation("endnote", "1", "Board Diversity and Firm Performance", "2020", 0),
        make_citation("zotero_mendeley", "ITEM-2", "board diversity and firm performance", "2020", 1),
    ]
    checker = DocxConsistencyChecker()

    findings = checker.run(citations)

    duplicate_findings = [f for f in findings if "appear to cite the same paper" in f.message]
    assert len(duplicate_findings) == 1
    assert duplicate_findings[0].severity == "warning"
    assert duplicate_findings[0].fixable is False


def test_does_not_flag_cross_manager_pair_with_different_titles():
    citations = [
        make_citation("endnote", "1", "Board Diversity and Firm Performance", "2020", 0),
        make_citation("zotero_mendeley", "ITEM-2", "CEO Turnover and Subsidiary Exit", "2021", 1),
    ]
    checker = DocxConsistencyChecker()

    findings = checker.run(citations)

    assert not any("appear to cite the same paper" in f.message for f in findings)


def test_does_not_flag_same_manager_pair_as_cross_manager_duplicate():
    citations = [
        make_citation("endnote", "1", "Board Diversity and Firm Performance", "2020", 0),
        make_citation("endnote", "2", "board diversity and firm performance", "2020", 1),
    ]
    checker = DocxConsistencyChecker()

    findings = checker.run(citations)

    assert not any("appear to cite the same paper" in f.message for f in findings)


def test_empty_citation_list_produces_no_findings():
    checker = DocxConsistencyChecker()

    findings = checker.run([])

    assert findings == []
