"""Shared data types used across bibcheck."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Severity = Literal["error", "warning", "info"]


@dataclass
class Entry:
    """A single parsed BibTeX entry."""

    key: str
    entry_type: str
    fields: dict[str, str]
    source_file: str
    line: int | None = None


@dataclass
class Citation:
    """A single \\cite{...}-style reference found in a .tex file."""

    key: str
    source_file: str
    line: int


@dataclass
class Finding:
    """A single issue reported by a checker."""

    severity: Severity
    entry_key: str | None
    checker: str
    message: str
    location: str | None
    fixable: bool
    fix_preview: str | None = None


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
