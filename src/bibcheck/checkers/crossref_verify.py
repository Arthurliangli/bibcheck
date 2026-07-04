"""Verifies BibTeX entries against the canonical Crossref record."""
from __future__ import annotations

from rapidfuzz import fuzz

from bibcheck.crossref.client import CrossrefClient, CrossrefUnavailableError
from bibcheck.models import Citation, Entry, Finding

TITLE_MATCH_THRESHOLD = 85.0


class CrossrefVerifyChecker:
    """Flags entries whose stated year/title diverge from the Crossref record."""

    name = "crossref_verify"

    def __init__(self, client: CrossrefClient | None = None):
        self.client = client or CrossrefClient()

    def run(self, entries: list[Entry], citations: list[Citation]) -> list[Finding]:
        findings: list[Finding] = []
        unreachable_count = 0

        for entry in entries:
            title = entry.fields.get("title", "").strip()
            if not title:
                continue

            try:
                result = self.client.lookup(
                    doi=entry.fields.get("doi"),
                    title=title,
                    authors=entry.fields.get("author", ""),
                )
            except CrossrefUnavailableError:
                unreachable_count += 1
                continue

            if not result.found:
                continue

            if result.title:
                similarity = fuzz.token_sort_ratio(title.lower(), result.title.lower())
                if similarity < TITLE_MATCH_THRESHOLD:
                    findings.append(
                        Finding(
                            severity="warning",
                            entry_key=entry.key,
                            checker=self.name,
                            message=(
                                f"@{entry.entry_type}{{{entry.key}}} title differs from "
                                f'Crossref record: "{title}" vs. "{result.title}"'
                            ),
                            location=entry.source_file,
                            fixable=False,
                        )
                    )

            stated_year = entry.fields.get("year", "").strip()
            if result.year and stated_year and stated_year != result.year:
                findings.append(
                    Finding(
                        severity="error",
                        entry_key=entry.key,
                        checker=self.name,
                        message=(
                            f"@{entry.entry_type}{{{entry.key}}} states year {stated_year} "
                            f"but Crossref record shows {result.year}"
                        ),
                        location=entry.source_file,
                        fixable=False,
                    )
                )

        if unreachable_count:
            findings.append(
                Finding(
                    severity="warning",
                    entry_key=None,
                    checker=self.name,
                    message=(
                        f"Crossref unreachable, skipping verification for "
                        f"{unreachable_count} entr{'y' if unreachable_count == 1 else 'ies'}"
                    ),
                    location=None,
                    fixable=False,
                )
            )

        return findings
