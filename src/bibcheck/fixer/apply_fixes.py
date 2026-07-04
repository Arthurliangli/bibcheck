"""Applies safe, fixable findings back to the source .bib file."""
from __future__ import annotations

import re
from pathlib import Path

from bibtexparser.bibdatabase import BibDatabase
from bibtexparser.bwriter import BibTexWriter

from bibcheck.models import Entry, Finding

_MERGE_PATTERN = re.compile(r"^merge (\S+) into (\S+)$")


def apply_fixes(entries: list[Entry], findings: list[Finding], bib_path: Path) -> list[str]:
    """Apply all fixable findings whose fix_preview matches 'merge X into Y', rewriting bib_path.

    Returns a list of human-readable descriptions of what was changed. Leaves the file
    untouched (and returns []) if there is nothing fixable in `findings`.
    """
    fixable = [f for f in findings if f.fixable and f.fix_preview]
    if not fixable:
        return []

    keys_to_remove: set[str] = set()
    changes: list[str] = []

    for finding in fixable:
        match = _MERGE_PATTERN.match(finding.fix_preview or "")
        if not match:
            continue
        removed_key, kept_key = match.group(1), match.group(2)
        keys_to_remove.add(removed_key)
        changes.append(f"Merged duplicate '{removed_key}' into '{kept_key}'")

    if not keys_to_remove:
        return []

    remaining_entries = [e for e in entries if e.key not in keys_to_remove]
    _write_bib_file(remaining_entries, bib_path)
    return changes


def _write_bib_file(entries: list[Entry], bib_path: Path) -> None:
    database = BibDatabase()
    database.entries = [_entry_to_dict(e) for e in entries]

    writer = BibTexWriter()
    bib_path.write_text(writer.write(database), encoding="utf-8")


def _entry_to_dict(entry: Entry) -> dict:
    raw = dict(entry.fields)
    raw["ENTRYTYPE"] = entry.entry_type
    raw["ID"] = entry.key
    return raw
