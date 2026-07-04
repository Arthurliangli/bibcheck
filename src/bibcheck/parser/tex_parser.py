"""Extracts citation keys from .tex files."""
from __future__ import annotations

import re
from pathlib import Path

from bibcheck.models import Citation

# Matches \cite{...}, \citep{...}, \citet{...}, \citealt{...}, \citeauthor{...},
# \citeyear{...} and their starred variants, with up to two optional [...] args,
# capturing the comma-separated key list.
_CITE_PATTERN = re.compile(
    r"\\cite[a-zA-Z]*\*?(?:\[[^\]]*\])?(?:\[[^\]]*\])?\{([^}]+)\}"
)


def extract_citations(path: Path) -> list[Citation]:
    """Extract every citation key referenced in a .tex file, with line numbers."""
    citations: list[Citation] = []
    lines = path.read_text(encoding="utf-8").splitlines()

    for line_number, line in enumerate(lines, start=1):
        for match in _CITE_PATTERN.finditer(line):
            keys = [k.strip() for k in match.group(1).split(",")]
            for key in keys:
                if key:
                    citations.append(
                        Citation(key=key, source_file=str(path), line=line_number)
                    )
    return citations


def extract_citations_from_files(paths: list[Path]) -> list[Citation]:
    """Extract citations from multiple .tex files, concatenating results."""
    citations: list[Citation] = []
    for path in paths:
        citations.extend(extract_citations(path))
    return citations
