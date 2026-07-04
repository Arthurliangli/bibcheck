"""Shared interface all checkers implement."""
from __future__ import annotations

from typing import Protocol

from bibcheck.models import Citation, Entry, Finding


class Checker(Protocol):
    """A single, independent check that inspects entries/citations and reports Findings."""

    name: str

    def run(self, entries: list[Entry], citations: list[Citation]) -> list[Finding]:
        """Run this check and return any findings. Must not raise on expected bad input."""
        ...
