# bibcheck v2 (.docx support) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add best-effort detection of EndNote/Zotero/Mendeley citation field codes inside `.docx` files, flagging mixed-reference-manager usage and same-paper duplicates cited via different managers.

**Architecture:** A new parser (`docx_parser.py`) extracts `DocxCitation` objects from a `.docx`'s `word/document.xml`; a new checker (`DocxConsistencyChecker`) operates on that list directly (not through the v1 `Checker` protocol, since the data shape differs) and produces `Finding` objects through the existing model; `cli.py` gains a `--docx` option and runs this pipeline in parallel to the existing `.bib`/`.tex` one, merging findings before the shared report/exit-code logic.

**Tech Stack:** Same as v1 (Python 3.10+, `rapidfuzz` for fuzzy title matching, `click`, `rich`) plus the standard-library `zipfile` and `json` modules — no new third-party dependencies.

## Global Constraints

- Diagnose-only: this feature must never write to a `.docx` file. No fixer, no `--fix` interaction.
- Best-effort extraction: a `.docx` with zero recognized citation fields produces zero `DocxCitation` objects and zero findings — this is not an error.
- A `.docx` that fails to open as a valid zip raises a clear error (fail-fast), same posture as v1's `.bib` parser.
- `DocxConsistencyChecker` does not implement the v1 `Checker` protocol (`run(entries, citations)`) — its `run` method takes `citations: list[DocxCitation]` only. It is invoked directly in `cli.py`, not registered in `ALL_CHECKER_FACTORIES`/`--only`.
- No new runtime dependencies — extraction uses only `zipfile`/`json`/`re` from the standard library.
- `--bib` changes from `required=True` to optional; the CLI must error clearly if none of `--bib`/`--docx` is given (nothing to check), rather than silently doing nothing.

---

### Task 1: `DocxCitation` data model

**Files:**
- Modify: `src/bibcheck/models.py`
- Test: `tests/test_models.py`

**Interfaces:**
- Consumes: nothing new
- Produces: `bibcheck.models.DocxCitation(manager: Literal["endnote", "zotero_mendeley"], raw_id: str, title: str | None, year: str | None, authors: str | None, source_file: str, field_index: int)` — imported by `parser/docx_parser.py` (Task 2), `checkers/docx_consistency.py` (Task 3), and `cli.py` (Task 4).

- [ ] **Step 1: Write the failing test**

Add to `tests/test_models.py` (append to the existing file, do not remove existing tests):

```python
from bibcheck.models import DocxCitation


def test_docx_citation_holds_manager_and_metadata():
    citation = DocxCitation(
        manager="endnote",
        raw_id="42",
        title="A Great Paper",
        year="2020",
        authors="Smith, John",
        source_file="paper.docx",
        field_index=0,
    )

    assert citation.manager == "endnote"
    assert citation.raw_id == "42"
    assert citation.title == "A Great Paper"
    assert citation.year == "2020"
    assert citation.authors == "Smith, John"
    assert citation.source_file == "paper.docx"
    assert citation.field_index == 0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_models.py -v`
Expected: FAIL with `ImportError: cannot import name 'DocxCitation'`

- [ ] **Step 3: Add `DocxCitation` to `src/bibcheck/models.py`**

Add this dataclass to the existing file (after the existing `Finding` dataclass, keep everything else in the file unchanged):

```python
@dataclass
class DocxCitation:
    """A single reference-manager citation field extracted from a .docx file."""

    manager: Literal["endnote", "zotero_mendeley"]
    raw_id: str
    title: str | None
    year: str | None
    authors: str | None
    source_file: str
    field_index: int
```

(`Literal` and `dataclass` are already imported at the top of `models.py` from Task 1 of the v1 plan — no new imports needed.)

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_models.py -v`
Expected: all tests pass (existing 3 + your new one = 4 passed)

- [ ] **Step 5: Commit**

```bash
git add src/bibcheck/models.py tests/test_models.py
git commit -m "feat: add DocxCitation data model for .docx support"
```

---

### Task 2: `.docx` citation field extractor

**Files:**
- Create: `src/bibcheck/parser/docx_parser.py`
- Test: `tests/test_docx_parser.py`

**Interfaces:**
- Consumes: `bibcheck.models.DocxCitation` (Task 1)
- Produces: `bibcheck.parser.docx_parser.extract_docx_citations(path: Path) -> list[DocxCitation]` — used by `checkers/docx_consistency.py` (Task 3, in its tests only) and `cli.py` (Task 4).

- [ ] **Step 1: Write the failing tests**

Create `tests/test_docx_parser.py`. This builds minimal synthetic `.docx` fixtures in `tmp_path` (a `.docx` is just a zip containing `word/document.xml`) with hand-crafted field-code XML matching the real-world `EN.CITE`/`CSL_CITATION` patterns described in the design spec:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_docx_parser.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'bibcheck.parser.docx_parser'`

- [ ] **Step 3: Write `src/bibcheck/parser/docx_parser.py`**

```python
"""Extracts reference-manager citation field codes from .docx files.

.docx citation field codes (EndNote's EN.CITE, Zotero/Mendeley's CSL_CITATION) have
no public specification -- this is a best-effort, reverse-engineered extraction based
on observed Word plugin output. A citation field this module doesn't recognize is
silently skipped, not treated as an error: partial coverage is expected, not a bug.
"""
from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path

from bibcheck.models import DocxCitation

_INSTR_TEXT_PATTERN = re.compile(r"<w:instrText[^>]*>(.*?)</w:instrText>", re.DOTALL)
_ADDIN_SPLIT_PATTERN = re.compile(r"(?=ADDIN\s)")

_EN_CITE_AUTHOR = re.compile(r"<Author>(.*?)</Author>", re.DOTALL)
_EN_CITE_YEAR = re.compile(r"<Year>(.*?)</Year>", re.DOTALL)
_EN_CITE_TITLE = re.compile(r"<title>(.*?)</title>", re.DOTALL)
_EN_CITE_REC_NUMBER = re.compile(r"<rec-number>(.*?)</rec-number>", re.DOTALL)


def extract_docx_citations(path: Path) -> list[DocxCitation]:
    """Extract every recognizable EndNote/Zotero/Mendeley citation field in a .docx file.

    Raises whatever exception zipfile/decoding raises if `path` is not a valid .docx --
    this is intentionally not caught, matching the project's fail-fast posture for
    genuinely unreadable input.
    """
    with zipfile.ZipFile(path) as archive:
        xml_text = archive.read("word/document.xml").decode("utf-8", errors="replace")

    instr_texts = _INSTR_TEXT_PATTERN.findall(xml_text)
    concatenated = "".join(instr_texts)

    citations: list[DocxCitation] = []
    field_index = 0

    for segment in _ADDIN_SPLIT_PATTERN.split(concatenated):
        stripped = segment.strip()
        if stripped.startswith("ADDIN EN.CITE"):
            citation = _parse_en_cite(segment, path, field_index)
            if citation is not None:
                citations.append(citation)
                field_index += 1
        elif stripped.startswith("ADDIN CSL_CITATION"):
            new_citations = _parse_csl_citation(segment, path, field_index)
            citations.extend(new_citations)
            field_index += len(new_citations)

    return citations


def _parse_en_cite(segment: str, path: Path, field_index: int) -> DocxCitation | None:
    title_match = _EN_CITE_TITLE.search(segment)
    year_match = _EN_CITE_YEAR.search(segment)
    author_match = _EN_CITE_AUTHOR.search(segment)
    rec_match = _EN_CITE_REC_NUMBER.search(segment)

    if not (title_match or year_match or author_match):
        return None

    return DocxCitation(
        manager="endnote",
        raw_id=rec_match.group(1).strip() if rec_match else f"endnote-{field_index}",
        title=title_match.group(1).strip() if title_match else None,
        year=year_match.group(1).strip() if year_match else None,
        authors=author_match.group(1).strip() if author_match else None,
        source_file=str(path),
        field_index=field_index,
    )


def _parse_csl_citation(segment: str, path: Path, start_index: int) -> list[DocxCitation]:
    json_start = segment.find("{")
    if json_start == -1:
        return []

    try:
        payload, _ = json.JSONDecoder().raw_decode(segment[json_start:])
    except json.JSONDecodeError:
        return []

    citations: list[DocxCitation] = []
    for offset, item in enumerate(payload.get("citationItems", [])):
        data = item.get("itemData", {})
        title = data.get("title")

        year = None
        date_parts = data.get("issued", {}).get("date-parts")
        if date_parts and date_parts[0]:
            year = str(date_parts[0][0])

        authors = None
        author_list = data.get("author")
        if author_list:
            authors = "; ".join(
                f"{a.get('family', '')}, {a.get('given', '')}".strip(", ")
                for a in author_list
            )

        citations.append(
            DocxCitation(
                manager="zotero_mendeley",
                raw_id=str(data.get("id", f"csl-{start_index + offset}")),
                title=title,
                year=year,
                authors=authors,
                source_file=str(path),
                field_index=start_index + offset,
            )
        )

    return citations
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_docx_parser.py -v`
Expected: 6 passed

- [ ] **Step 5: Commit**

```bash
git add src/bibcheck/parser/docx_parser.py tests/test_docx_parser.py
git commit -m "feat: add .docx citation field extractor (EndNote/Zotero/Mendeley)"
```

---

### Task 3: `docx_consistency` checker

**Files:**
- Create: `src/bibcheck/checkers/docx_consistency.py`
- Test: `tests/test_docx_consistency.py`

**Interfaces:**
- Consumes: `bibcheck.models.{DocxCitation, Finding}` (Task 1)
- Produces: `bibcheck.checkers.docx_consistency.DocxConsistencyChecker` (class, `name = "docx_consistency"`, `.run(citations: list[DocxCitation]) -> list[Finding]` — note this signature does NOT match the v1 `Checker` protocol's `run(entries, citations)`, by design) — called directly in `cli.py` (Task 4), not registered in `ALL_CHECKER_FACTORIES`.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_docx_consistency.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_docx_consistency.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'bibcheck.checkers.docx_consistency'`

- [ ] **Step 3: Write `src/bibcheck/checkers/docx_consistency.py`**

```python
"""Checks .docx citation fields for mixed reference-manager usage and cross-manager duplicates."""
from __future__ import annotations

from itertools import combinations

from rapidfuzz import fuzz

from bibcheck.models import DocxCitation, Finding

TITLE_SIMILARITY_THRESHOLD = 90.0


class DocxConsistencyChecker:
    """Flags mixed reference-manager usage and same-paper duplicates across managers in a .docx.

    Note: this checker's `run` signature is `(citations)`, not `(entries, citations)` --
    it does not implement the v1 Checker protocol, since .docx citations are a different
    data shape than Entry/Citation. It is invoked directly by the CLI, not through the
    ALL_CHECKER_FACTORIES registry.
    """

    name = "docx_consistency"

    def run(self, citations: list[DocxCitation]) -> list[Finding]:
        findings: list[Finding] = []

        managers = {c.manager for c in citations}
        if len(managers) > 1:
            counts = {m: sum(1 for c in citations if c.manager == m) for m in managers}
            summary = ", ".join(f"{m} ({counts[m]})" for m in sorted(managers))
            findings.append(
                Finding(
                    severity="warning",
                    entry_key=None,
                    checker=self.name,
                    message=(
                        f"Document mixes citations from multiple reference managers: {summary} — "
                        "co-authors appear to be using different plugins"
                    ),
                    location=citations[0].source_file if citations else None,
                    fixable=False,
                )
            )

        for citation_a, citation_b in combinations(citations, 2):
            if citation_a.manager == citation_b.manager:
                continue
            if not citation_a.title or not citation_b.title:
                continue

            similarity = fuzz.token_sort_ratio(
                citation_a.title.strip().lower(), citation_b.title.strip().lower()
            )
            if similarity < TITLE_SIMILARITY_THRESHOLD:
                continue

            if citation_a.year and citation_b.year and citation_a.year != citation_b.year:
                continue

            findings.append(
                Finding(
                    severity="warning",
                    entry_key=None,
                    checker=self.name,
                    message=(
                        f"Citation field #{citation_a.field_index} ({citation_a.manager}) and "
                        f"#{citation_b.field_index} ({citation_b.manager}) appear to cite the same "
                        f"paper ({similarity:.0f}% title similarity) via different reference managers"
                    ),
                    location=citation_a.source_file,
                    fixable=False,
                )
            )

        return findings
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_docx_consistency.py -v`
Expected: 6 passed

- [ ] **Step 5: Commit**

```bash
git add src/bibcheck/checkers/docx_consistency.py tests/test_docx_consistency.py
git commit -m "feat: add docx_consistency checker for mixed-manager and cross-manager duplicate detection"
```

---

### Task 4: CLI wiring for `--docx`

**Files:**
- Modify: `src/bibcheck/cli.py`
- Test: `tests/test_cli.py` (append new tests, do not remove existing ones)

**Interfaces:**
- Consumes: `bibcheck.parser.docx_parser.extract_docx_citations` (Task 2), `bibcheck.checkers.docx_consistency.DocxConsistencyChecker` (Task 3)
- Produces: updated `bibcheck.cli.main` supporting a new `--docx` option

- [ ] **Step 1: Write the failing tests**

Append to `tests/test_cli.py` (keep all existing tests in the file unchanged):

```python
import zipfile


def _make_docx(tmp_path, document_xml_body: str, filename: str = "paper.docx"):
    docx_path = tmp_path / filename
    with zipfile.ZipFile(docx_path, "w") as archive:
        archive.writestr(
            "word/document.xml",
            f'<?xml version="1.0"?><w:document><w:body>{document_xml_body}</w:body></w:document>',
        )
    return docx_path


def test_cli_docx_flag_reports_mixed_reference_managers(tmp_path):
    en_cite = (
        '<w:r><w:instrText xml:space="preserve"> ADDIN EN.CITE '
        "&lt;EndNote&gt;&lt;Cite&gt;&lt;Author&gt;Smith&lt;/Author&gt;"
        "&lt;Year&gt;2020&lt;/Year&gt;&lt;rec-number&gt;1&lt;/rec-number&gt;"
        "&lt;record&gt;&lt;titles&gt;&lt;title&gt;A Great Paper&lt;/title&gt;&lt;/titles&gt;&lt;/record&gt;"
        "&lt;/Cite&gt;&lt;/EndNote&gt;</w:instrText></w:r>"
    )
    import json

    csl_payload = json.dumps(
        {
            "citationItems": [
                {
                    "id": "ITEM-1",
                    "itemData": {
                        "title": "A Different Paper",
                        "author": [{"family": "Jones", "given": "Ann"}],
                        "issued": {"date-parts": [[2021]]},
                    },
                }
            ]
        }
    )
    csl_cite = (
        '<w:r><w:instrText xml:space="preserve"> ADDIN CSL_CITATION '
        f"{csl_payload}</w:instrText></w:r>"
    )
    docx_path = _make_docx(tmp_path, f"<w:p>{en_cite}</w:p><w:p>{csl_cite}</w:p>")

    from click.testing import CliRunner

    from bibcheck.cli import main

    runner = CliRunner()
    result = runner.invoke(main, ["--docx", str(docx_path)])

    assert "multiple reference managers" in result.output


def test_cli_requires_at_least_one_input_source(tmp_path):
    from click.testing import CliRunner

    from bibcheck.cli import main

    runner = CliRunner()
    result = runner.invoke(main, [])

    assert result.exit_code != 0


def test_cli_bib_only_still_works_without_docx(tmp_path):
    bib_path = tmp_path / "refs.bib"
    bib_path.write_text(
        "@article{smith2020,\n"
        "  author = {Smith, John},\n"
        "  title = {A Great Paper},\n"
        "  journal = {Journal of Testing},\n"
        "  year = {2020},\n"
        "  volume = {5},\n"
        "}\n",
        encoding="utf-8",
    )

    from click.testing import CliRunner

    from bibcheck.cli import main

    runner = CliRunner()
    result = runner.invoke(main, ["--bib", str(bib_path), "--only", "missing_fields"])

    assert result.exit_code == 0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_cli.py -v -k "docx or requires_at_least_one"`
Expected: FAIL — `test_cli_docx_flag_reports_mixed_reference_managers` fails with a `click` "no such option: --docx" error; `test_cli_requires_at_least_one_input_source` fails because current CLI requires `--bib` via click's own "Missing option" error (exit code is already nonzero today for a different reason — this test should already pass by accident; verify it does, and keep it as a locked-in regression check for the *new* validation you're about to add in Step 3, which changes *why* it's nonzero from "missing required option" to "no input source given")

- [ ] **Step 3: Modify `src/bibcheck/cli.py`**

Replace the entire file with:

```python
"""Command-line entry point for bibcheck."""
from __future__ import annotations

import sys
from pathlib import Path

import click
from rich.console import Console

from bibcheck.checkers.cite_mismatch import CiteMismatchChecker
from bibcheck.checkers.crossref_verify import CrossrefVerifyChecker
from bibcheck.checkers.docx_consistency import DocxConsistencyChecker
from bibcheck.checkers.duplicates import DuplicatesChecker
from bibcheck.checkers.missing_fields import MissingFieldsChecker
from bibcheck.fixer.apply_fixes import apply_fixes
from bibcheck.models import Finding
from bibcheck.parser.bib_parser import parse_bib_files
from bibcheck.parser.docx_parser import extract_docx_citations
from bibcheck.parser.tex_parser import extract_citations_from_files
from bibcheck.report.json_report import render_json_report
from bibcheck.report.terminal import render_terminal_report

ALL_CHECKER_FACTORIES = {
    "missing_fields": MissingFieldsChecker,
    "cite_mismatch": CiteMismatchChecker,
    "duplicates": DuplicatesChecker,
    "crossref_verify": CrossrefVerifyChecker,
}


@click.command()
@click.option(
    "--bib",
    "bib_paths",
    multiple=True,
    type=click.Path(exists=True, path_type=Path),
    help="Path to a .bib file. May be given multiple times.",
)
@click.option(
    "--tex",
    "tex_paths",
    multiple=True,
    type=click.Path(exists=True, path_type=Path),
    help="Path to a .tex file. May be given multiple times.",
)
@click.option(
    "--docx",
    "docx_paths",
    multiple=True,
    type=click.Path(exists=True, path_type=Path),
    help=(
        "Path to a .docx file to check for mixed reference-manager citations "
        "(EndNote/Zotero/Mendeley). May be given multiple times. Diagnose-only; "
        "best-effort extraction, not a guarantee of universal Word-plugin support."
    ),
)
@click.option(
    "--only",
    "only_checkers",
    multiple=True,
    type=click.Choice(sorted(ALL_CHECKER_FACTORIES)),
    help="Run only the named .bib/.tex checker(s). Does not affect --docx checking. May be given multiple times.",
)
@click.option("--json", "json_output", is_flag=True, help="Emit findings as JSON.")
@click.option(
    "--fix",
    "apply_fix",
    is_flag=True,
    help="Apply safe, fixable findings back to the .bib file(s). Has no effect on --docx findings (diagnose-only).",
)
def main(
    bib_paths: tuple[Path, ...],
    tex_paths: tuple[Path, ...],
    docx_paths: tuple[Path, ...],
    only_checkers: tuple[str, ...],
    json_output: bool,
    apply_fix: bool,
) -> None:
    """Check .bib/.tex and/or .docx file(s) for citation consistency problems."""
    if not bib_paths and not docx_paths:
        raise click.UsageError("Provide at least one of --bib or --docx (nothing to check otherwise).")

    entries = parse_bib_files(list(bib_paths))
    citations = extract_citations_from_files(list(tex_paths))

    active_names = only_checkers or tuple(ALL_CHECKER_FACTORIES)
    checkers = [ALL_CHECKER_FACTORIES[name]() for name in active_names]

    findings: list[Finding] = []
    for checker in checkers:
        findings.extend(checker.run(entries, citations))

    for docx_path in docx_paths:
        docx_citations = extract_docx_citations(docx_path)
        findings.extend(DocxConsistencyChecker().run(docx_citations))

    if apply_fix:
        for bib_path in bib_paths:
            path_entries = [e for e in entries if e.source_file == str(bib_path)]
            path_findings = [f for f in findings if f.location == str(bib_path)]
            changes = apply_fixes(path_entries, path_findings, bib_path)
            for change in changes:
                click.echo(f"[fix] {bib_path}: {change}", err=True)

    if json_output:
        click.echo(render_json_report(findings))
    else:
        render_terminal_report(findings, console=Console())

    if any(f.severity == "error" for f in findings):
        sys.exit(1)


if __name__ == "__main__":
    main()
```

Key changes from the v1 file: `--bib` drops `required=True` (now optional, default `()`); new `--docx` option; new `docx_paths` parameter; a `click.UsageError` guard when neither `--bib` nor `--docx` is given; a new loop after the existing checker loop that runs `DocxConsistencyChecker` per `--docx` path and extends `findings`. Everything else (the `--fix` loop, JSON/terminal branch, exit code logic) is unchanged.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_cli.py -v`
Expected: all tests pass (existing 6 + your 3 new = 9 passed)

Then run the FULL suite to confirm no regressions anywhere:

Run: `pytest -v`
Expected: all tests pass (52 from v1 + new tests from Tasks 1-4 of this plan)

- [ ] **Step 5: Commit**

```bash
git add src/bibcheck/cli.py tests/test_cli.py
git commit -m "feat: add --docx flag for mixed reference-manager detection"
```

---

### Task 5: README update and final full-suite check

**Files:**
- Modify: `README.md`

**Interfaces:**
- Consumes: the full `bibcheck` package (Tasks 1-4 of this plan, plus all of v1)
- Produces: nothing new for other tasks — this is the final documentation task

- [ ] **Step 1: Run the full test suite to confirm everything passes together**

Run: `pytest -v`
Expected: all tests pass, zero failures

- [ ] **Step 2: Update `README.md`**

Read the current `README.md` first (it was written at the end of v1). Add a new section after the existing "Usage" section (keep everything else in the file unchanged), something like:

```markdown
## Word (.docx) support (experimental, diagnose-only)

`bibcheck` can also scan a `.docx` manuscript for citations inserted via EndNote's
"Cite While You Write" or Zotero/Mendeley's Word plugin, and flag two things:

- **Mixed reference managers** in one document (a strong signal that co-authors are
  using different plugins, which is the root cause of most citation inconsistencies
  in a shared Word file)
- **The same paper cited via two different managers**, which typically means the
  reference list will end up with duplicate or conflicting entries

```bash
bibcheck --docx manuscript.docx
```

**Important limitations:** there is no public specification for how EndNote or
Zotero/Mendeley embed citation data in a `.docx` file — this extraction is
best-effort and reverse-engineered from observed plugin output. It recognizes
exactly two patterns (`EN.CITE` and `CSL_CITATION` field codes) and will silently
skip anything it doesn't recognize rather than fail. This is diagnose-only: it
never modifies your `.docx` file, and it does not cross-check `.docx` citations
against a `.bib` file (that's a possible future addition, not built yet).
```

Also update the top-level feature bullet list and the `Usage` section's flag list to mention `--docx` alongside the existing flags, and note in the "Why" section (if present) that this addresses the original EndNote/Mendeley-mixing motivation directly.

- [ ] **Step 3: Commit**

```bash
git add README.md
git commit -m "docs: document --docx support and its best-effort limitations"
```
