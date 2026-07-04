"""Detects likely-duplicate BibTeX entries under different keys."""
from __future__ import annotations

from itertools import combinations

from rapidfuzz import fuzz

from bibcheck.models import Citation, Entry, Finding

TITLE_SIMILARITY_THRESHOLD = 90.0
HIGH_CONFIDENCE_THRESHOLD = 98.0


def _normalized_title(entry: Entry) -> str:
    return entry.fields.get("title", "").strip().lower()


def _normalized_year(entry: Entry) -> str:
    return entry.fields.get("year", "").strip()


class DuplicatesChecker:
    """Flags pairs of entries whose title/year look like the same paper under different keys."""

    name = "duplicates"

    def run(self, entries: list[Entry], citations: list[Citation]) -> list[Finding]:
        findings: list[Finding] = []

        for entry_a, entry_b in combinations(entries, 2):
            title_a = _normalized_title(entry_a)
            title_b = _normalized_title(entry_b)
            if not title_a or not title_b:
                continue

            similarity = fuzz.token_sort_ratio(title_a, title_b)
            if similarity < TITLE_SIMILARITY_THRESHOLD:
                continue

            year_a = _normalized_year(entry_a)
            year_b = _normalized_year(entry_b)
            if year_a and year_b and year_a != year_b:
                continue

            is_high_confidence = similarity >= HIGH_CONFIDENCE_THRESHOLD
            is_fixable = is_high_confidence and entry_a.source_file == entry_b.source_file
            findings.append(
                Finding(
                    severity="warning",
                    entry_key=entry_a.key,
                    checker=self.name,
                    message=(
                        f"@{entry_a.entry_type}{{{entry_a.key}}} and "
                        f"@{entry_b.entry_type}{{{entry_b.key}}} appear to be the same "
                        f"paper ({similarity:.0f}% title similarity) — consider merging"
                    ),
                    location=entry_a.source_file,
                    fixable=is_fixable,
                    fix_preview=(
                        f"merge {entry_b.key} into {entry_a.key}" if is_fixable else None
                    ),
                )
            )

        return findings
