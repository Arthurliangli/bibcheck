import json
import zipfile
from pathlib import Path

from bibcheck.parser.docx_parser import extract_docx_citations


def _make_docx(tmp_path: Path, document_xml_body: str, filename: str = "paper.docx") -> Path:
    """Write a minimal .docx (zip) containing the given word/document.xml body."""
    docx_path = tmp_path / filename
    with zipfile.ZipFile(docx_path, "w") as archive:
        archive.writestr(
            "word/document.xml",
            f'<?xml version="1.0"?><w:document><w:body>{document_xml_body}</w:body></w:document>',
        )
    return docx_path


def _en_cite_field(record_number: str, author: str, year: str, title: str) -> str:
    """Build a synthetic EN.CITE field's instrText content, split across two runs like real Word output."""
    return (
        '<w:r><w:instrText xml:space="preserve"> ADDIN EN.CITE '
        f"&lt;EndNote&gt;&lt;Cite&gt;&lt;Author&gt;{author}&lt;/Author&gt;"
        f"&lt;Year&gt;{year}&lt;/Year&gt;&lt;rec-number&gt;{record_number}&lt;/rec-number&gt;"
        f"&lt;record&gt;&lt;titles&gt;&lt;title&gt;{title}&lt;/title&gt;&lt;/titles&gt;&lt;/record&gt;"
        "&lt;/Cite&gt;&lt;/EndNote&gt;</w:instrText></w:r>"
    )


def _csl_citation_field(item_id: str, family: str, given: str, year: str, title: str) -> str:
    """Build a synthetic CSL_CITATION field's instrText content (Zotero/Mendeley-style JSON payload)."""
    payload = {
        "citationItems": [
            {
                "id": item_id,
                "itemData": {
                    "title": title,
                    "author": [{"family": family, "given": given}],
                    "issued": {"date-parts": [[int(year)]]},
                },
            }
        ]
    }
    return (
        '<w:r><w:instrText xml:space="preserve"> ADDIN CSL_CITATION '
        f"{json.dumps(payload)}</w:instrText></w:r>"
    )


def test_extracts_single_endnote_citation(tmp_path: Path):
    body = f"<w:p>{_en_cite_field('1', 'Smith, John', '2020', 'A Great Paper')}</w:p>"
    docx_path = _make_docx(tmp_path, body)

    citations = extract_docx_citations(docx_path)

    assert len(citations) == 1
    assert citations[0].manager == "endnote"
    assert citations[0].raw_id == "1"
    assert citations[0].title == "A Great Paper"
    assert citations[0].year == "2020"
    assert citations[0].authors == "Smith, John"


def test_extracts_single_zotero_citation(tmp_path: Path):
    body = f"<w:p>{_csl_citation_field('ITEM-1', 'Jones', 'Ann', '2021', 'Another Paper')}</w:p>"
    docx_path = _make_docx(tmp_path, body)

    citations = extract_docx_citations(docx_path)

    assert len(citations) == 1
    assert citations[0].manager == "zotero_mendeley"
    assert citations[0].raw_id == "ITEM-1"
    assert citations[0].title == "Another Paper"
    assert citations[0].year == "2021"
    assert "Jones" in citations[0].authors


def test_extracts_multiple_citations_in_document_order(tmp_path: Path):
    body = (
        f"<w:p>{_en_cite_field('1', 'Smith, John', '2020', 'A Great Paper')}</w:p>"
        f"<w:p>{_csl_citation_field('ITEM-2', 'Jones', 'Ann', '2021', 'Another Paper')}</w:p>"
    )
    docx_path = _make_docx(tmp_path, body)

    citations = extract_docx_citations(docx_path)

    assert len(citations) == 2
    assert citations[0].manager == "endnote"
    assert citations[1].manager == "zotero_mendeley"


def test_document_with_no_citations_returns_empty_list(tmp_path: Path):
    docx_path = _make_docx(tmp_path, "<w:p><w:r><w:t>No citations here.</w:t></w:r></w:p>")

    citations = extract_docx_citations(docx_path)

    assert citations == []


def test_malformed_csl_json_is_skipped_not_fatal(tmp_path: Path):
    body = (
        '<w:p><w:r><w:instrText xml:space="preserve"> ADDIN CSL_CITATION '
        "{not valid json}</w:instrText></w:r></w:p>"
    )
    docx_path = _make_docx(tmp_path, body)

    citations = extract_docx_citations(docx_path)

    assert citations == []


def test_raises_clear_error_on_invalid_docx(tmp_path: Path):
    import pytest

    bad_path = tmp_path / "not_a_docx.docx"
    bad_path.write_text("this is not a zip file at all", encoding="utf-8")

    with pytest.raises(Exception):
        extract_docx_citations(bad_path)
