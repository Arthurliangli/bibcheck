"""Checks that every BibTeX entry has its required fields populated."""
from __future__ import annotations

from bibcheck.models import Citation, Entry, Finding

REQUIRED_FIELDS: dict[str, list[str]] = {
    "article": ["author", "title", "journal", "year", "volume"],
    "book": ["author", "title", "publisher", "year"],
    "inbook": ["author", "title", "publisher", "year"],
    "inproceedings": ["author", "title", "booktitle", "year"],
    "incollection": ["author", "title", "booktitle", "publisher", "year"],
    "phdthesis": ["author", "title", "school", "year"],
    "mastersthesis": ["author", "title", "school", "year"],
    "techreport": ["author", "title", "institution", "year"],
}

DEFAULT_REQUIRED_FIELDS = ["author", "title", "year"]


class MissingFieldsChecker:
    """Flags entries missing fields required for their BibTeX entry type."""

    name = "missing_fields"

    def run(self, entries: list[Entry], citations: list[Citation]) -> list[Finding]:
        findings: list[Finding] = []
        for entry in entries:
            required = REQUIRED_FIELDS.get(entry.entry_type.lower(), DEFAULT_REQUIRED_FIELDS)
            missing = [field for field in required if not entry.fields.get(field, "").strip()]
            if missing:
                findings.append(
                    Finding(
                        severity="error",
                        entry_key=entry.key,
                        checker=self.name,
                        message=(
                            f"@{entry.entry_type}{{{entry.key}}} is missing required "
                            f"field(s): {', '.join(missing)}"
                        ),
                        location=entry.source_file,
                        fixable=False,
                    )
                )
        return findings
