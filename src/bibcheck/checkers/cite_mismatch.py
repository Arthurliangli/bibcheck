"""Checks that \\cite{} keys and .bib entries are consistent with each other."""
from __future__ import annotations

from collections import defaultdict

from bibcheck.models import Citation, Entry, Finding


class CiteMismatchChecker:
    """Flags cited keys with no matching entry, and entries that are never cited."""

    name = "cite_mismatch"

    def run(self, entries: list[Entry], citations: list[Citation]) -> list[Finding]:
        findings: list[Finding] = []
        entry_keys = {entry.key for entry in entries}

        citations_by_key: dict[str, list[Citation]] = defaultdict(list)
        for citation in citations:
            citations_by_key[citation.key].append(citation)

        for key, uses in citations_by_key.items():
            if key not in entry_keys:
                locations = ", ".join(f"{c.source_file}:{c.line}" for c in uses)
                findings.append(
                    Finding(
                        severity="error",
                        entry_key=None,
                        checker=self.name,
                        message=(
                            f"\\cite{{{key}}} has no matching .bib entry "
                            f"(cited at {locations})"
                        ),
                        location=uses[0].source_file,
                        fixable=False,
                    )
                )

        cited_keys = set(citations_by_key)
        for entry in entries:
            if entry.key not in cited_keys:
                findings.append(
                    Finding(
                        severity="warning",
                        entry_key=entry.key,
                        checker=self.name,
                        message=(
                            f"@{entry.entry_type}{{{entry.key}}} is never cited "
                            "in the given .tex source(s)"
                        ),
                        location=entry.source_file,
                        fixable=False,
                    )
                )

        return findings
