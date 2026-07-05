"""Extracts reference-manager citation field codes from .docx files.

.docx citation field codes (EndNote's EN.CITE, Zotero/Mendeley's CSL_CITATION) have
no public specification -- this is a best-effort, reverse-engineered extraction based
on observed Word plugin output. A citation field this module doesn't recognize is
silently skipped, not treated as an error: partial coverage is expected, not a bug.
"""
from __future__ import annotations

import html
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
    # Word's instrText content XML-escapes the embedded EndNote XML blob (e.g.
    # "&lt;Author&gt;" instead of "<Author>"), so it must be unescaped before
    # the EN.CITE tag regexes below can match it.
    unescaped = html.unescape(segment)
    title_match = _EN_CITE_TITLE.search(unescaped)
    year_match = _EN_CITE_YEAR.search(unescaped)
    author_match = _EN_CITE_AUTHOR.search(unescaped)
    rec_match = _EN_CITE_REC_NUMBER.search(unescaped)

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
                raw_id=str(item.get("id", f"csl-{start_index + offset}")),
                title=title,
                year=year,
                authors=authors,
                source_file=str(path),
                field_index=start_index + offset,
            )
        )

    return citations
