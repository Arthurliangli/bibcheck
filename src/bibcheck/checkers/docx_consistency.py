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
