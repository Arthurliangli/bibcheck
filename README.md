# bibcheck

A command-line tool that checks LaTeX/BibTeX and Word manuscripts for citation problems that normally get caught late — by a reviewer, or a co-author, or you at 2am before a deadline:

- **Missing/incomplete BibTeX fields** — required fields for the entry type (e.g. an `@article` missing its `volume`)
- **Citation/bibliography mismatches** — `\cite{}` keys with no matching `.bib` entry, and `.bib` entries that are never cited
- **Duplicate entries** — the same paper under two different citation keys, common when co-authors merge libraries from different reference managers
- **Crossref-verified accuracy** — confirms each entry's year/title against the canonical published record, not just internal consistency
- **Mixed reference managers in a Word document** — detects EndNote and Zotero/Mendeley citation field codes in the same `.docx`, and same-paper duplicates cited via different managers (experimental, diagnose-only — see below)

## Install

Not yet published to PyPI under this name (the name `bibcheck` is already taken there by an unrelated project). For now, install directly from GitHub:

```bash
pip install git+https://github.com/Arthurliangli/bibcheck.git
```

## Usage

```bash
# Diagnose only (default) — prints a report, exits nonzero if any errors found
bibcheck --bib references.bib --tex paper.tex

# Only run specific .bib/.tex checks (does not affect --docx checking)
bibcheck --bib references.bib --tex paper.tex --only missing_fields --only cite_mismatch

# Machine-readable output, e.g. for CI
bibcheck --bib references.bib --tex paper.tex --json

# Apply safe auto-fixes (currently: merging confirmed duplicate entries)
bibcheck --bib references.bib --fix

# Check a Word manuscript for mixed reference-manager citations
bibcheck --docx manuscript.docx
```

## Why

Academic manuscripts accumulate citation errors from three sources: malformed BibTeX entries, citations with no matching bibliography entry (or vice versa), and duplicate entries when co-authors merge libraries built in different reference managers. These are normally caught manually, late in the process. `bibcheck` catches them before a reviewer does — including the Word/EndNote/Mendeley-mixing scenario that originally motivated this tool.

## Word (.docx) support (experimental, diagnose-only)

`bibcheck` can also scan a `.docx` manuscript for citations inserted via EndNote's
"Cite While You Write" or Zotero/Mendeley's Word plugin, and flag two things:

- **Mixed reference managers** in one document (a strong signal that co-authors are
  using different plugins, which is the root cause of most citation inconsistencies
  in a shared Word file)
- **The same paper cited via two different managers**, which typically means the
  reference list will end up with duplicate or conflicting entries

```bash
bibcheck --docx manuscript.docx
```

**Important limitations:** there is no public specification for how EndNote or
Zotero/Mendeley embed citation data in a `.docx` file — this extraction is
best-effort and reverse-engineered from observed plugin output. It recognizes
exactly two patterns (`EN.CITE` and `CSL_CITATION` field codes) and will silently
skip anything it doesn't recognize rather than fail. This is diagnose-only: it
never modifies your `.docx` file, and it does not cross-check `.docx` citations
against a `.bib` file (that's a possible future addition, not built yet).

## Development

```bash
pip install -e ".[dev]"
pytest
```

## License

MIT
