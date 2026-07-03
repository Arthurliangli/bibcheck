"""Parses .bib files into Entry objects."""
from __future__ import annotations

from pathlib import Path

import bibtexparser

from bibcheck.models import Entry


def parse_bib_file(path: Path) -> list[Entry]:
    """Parse a single .bib file into a list of Entry objects.

    Raises:
        ValueError: if the file has no valid BibTeX entries (e.g. syntax errors).
    """
    text = path.read_text(encoding="utf-8")
    database = bibtexparser.loads(text)

    if not database.entries and text.strip():
        raise ValueError(
            f"Failed to parse {path}: no valid BibTeX entries found "
            "(check for syntax errors, e.g. unbalanced braces)"
        )

    entries: list[Entry] = []
    for raw in database.entries:
        raw = dict(raw)
        key = raw.pop("ID")
        entry_type = raw.pop("ENTRYTYPE")
        entries.append(
            Entry(key=key, entry_type=entry_type, fields=raw, source_file=str(path))
        )
    return entries


def parse_bib_files(paths: list[Path]) -> list[Entry]:
    """Parse multiple .bib files, concatenating their entries."""
    entries: list[Entry] = []
    for path in paths:
        entries.extend(parse_bib_file(path))
    return entries
