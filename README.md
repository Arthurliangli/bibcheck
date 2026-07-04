# bibcheck

A command-line tool that checks LaTeX/BibTeX projects for citation problems that normally get caught late — by a reviewer, or a co-author, or you at 2am before a deadline:

- **Missing/incomplete BibTeX fields** — required fields for the entry type (e.g. an `@article` missing its `volume`)
- **Citation/bibliography mismatches** — `\cite{}` keys with no matching `.bib` entry, and `.bib` entries that are never cited
- **Duplicate entries** — the same paper under two different citation keys, common when co-authors merge libraries from different reference managers
- **Crossref-verified accuracy** — confirms each entry's year/title against the canonical published record, not just internal consistency

## Install

```bash
pip install bibcheck
```

## Usage

```bash
# Diagnose only (default) — prints a report, exits nonzero if any errors found
bibcheck --bib references.bib --tex paper.tex

# Only run specific checks
bibcheck --bib references.bib --tex paper.tex --only missing_fields --only cite_mismatch

# Machine-readable output, e.g. for CI
bibcheck --bib references.bib --tex paper.tex --json

# Apply safe auto-fixes (currently: merging confirmed duplicate entries)
bibcheck --bib references.bib --fix
```

## Why

Academic manuscripts accumulate citation errors from three sources: malformed BibTeX entries, citations with no matching bibliography entry (or vice versa), and duplicate entries when co-authors merge libraries built in different reference managers. These are normally caught manually, late in the process. `bibcheck` catches them before a reviewer does.

## Development

```bash
pip install -e ".[dev]"
pytest
```

## License

MIT
