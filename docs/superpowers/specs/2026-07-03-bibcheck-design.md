# bibcheck: BibTeX/LaTeX Citation Consistency CLI — Design Spec

Date: 2026-07-03
Status: Approved (v1 scope)

## Problem

Academic manuscripts accumulate citation errors from three sources:

1. Malformed or incomplete `.bib` entries (missing required fields, wrong year, inconsistent journal-name spelling).
2. `\cite{}` keys in the manuscript with no matching `.bib` entry, or `.bib` entries that are never cited.
3. Duplicate entries under different citation keys, common when co-authors merge bibliography libraries built in different reference managers (EndNote, Mendeley, etc.).

These are currently caught manually, late in the process — often by a reviewer. A companion problem (co-authors mixing EndNote/Mendeley field codes within a shared Word `.docx`) is explicitly out of scope for v1; see "Future work."

## Goals (v1)

- Detect all three error classes above for LaTeX projects (`.bib` + `.tex`).
- Verify entries against the canonical published record via Crossref, not just internal structural consistency.
- Ship as a `pip`-installable CLI with a low-friction install path for a non-devops academic audience.
- Architect checks as independent, pluggable units so outside contributors can add new checks with minimal ramp-up.

## Non-goals (v1)

- Word `.docx` / EndNote / Mendeley field-code reconciliation (future work, separate design).
- Auto-fixing anything that requires human judgment (e.g., resolving which of two near-duplicate entries is authoritative).
- A GUI or editor plugin (CLI only for v1).

## Architecture

Plugin-style pipeline. Each checker is an independent function operating on parsed data, returning structured findings — new checks are additive, not edits to a monolith.

```
bibcheck/
├── parser/
│   ├── bib_parser.py       # .bib -> list[Entry], via bibtexparser
│   └── tex_parser.py       # .tex -> set of cited keys (\cite{}, \citep{}, \citet{}, etc.)
├── checkers/
│   ├── base.py              # Checker protocol, Finding dataclass
│   ├── missing_fields.py    # required-field completeness per entry type
│   ├── cite_mismatch.py     # \cite{} <-> .bib entry, both directions
│   ├── duplicates.py        # fuzzy title/author/year matching across entries
│   └── crossref_verify.py   # resolves DOI (or looks up by title+author), flags mismatches
├── fixer/
│   └── apply_fixes.py       # applies only Finding.fixable == True fixes, under --fix
├── report/
│   ├── terminal.py          # rich-based colored, severity-grouped report (default)
│   └── json_report.py       # machine-readable output (--json)
├── cache/
│   └── crossref_cache.py    # local cache of Crossref lookups, keyed by DOI/title+author hash
└── cli.py                   # entry point (click or typer), orchestrates parse -> check -> report -> (optional) fix
```

### Data flow

1. `cli.py` parses `.bib` file(s) into `Entry` objects and `.tex` file(s) into a set of cited keys.
2. Each registered checker runs against this shared data, returning `list[Finding]`.
3. Findings are aggregated and passed to the selected reporter (terminal by default, JSON if `--json`).
4. If `--fix` is passed, `fixer/apply_fixes.py` applies only findings marked `fixable`, rewrites the `.bib` in place, and reports what changed. The manuscript `.tex` file is never modified.

### Finding structure

```python
@dataclass
class Finding:
    severity: Literal["error", "warning", "info"]
    entry_key: str | None       # None for cite-side-only findings (e.g. undefined \cite key)
    checker: str                 # name of the checker that produced this, for --only filtering
    message: str
    location: str | None         # file:line if available
    fixable: bool
    fix_preview: str | None      # what --fix would change, shown even in diagnose-only mode
```

## Core checks (v1)

1. **Missing/malformed required fields** — per BibTeX entry type (e.g. `@article` requires `author, title, journal, year, volume`). Offline, no network dependency.
2. **Crossref verification** — resolves each entry's DOI (or looks one up by title+author similarity if missing), fetches the canonical record, and flags mismatches (wrong year, misspelled author, wrong journal name/volume). Network call, results cached locally (`~/.cache/bibcheck/`) so repeat runs on unchanged entries are fast and don't re-hit the API.
3. **Citation/bibliography mismatch** — `\cite{}` (and variants: `\citep`, `\citet`, `\citealt`, etc.) keys with no matching `.bib` entry (error), and `.bib` entries never cited anywhere in the `.tex` sources (info/warning — may be intentional, e.g. a shared master bibliography).
4. **Duplicate detection** — fuzzy match (normalized title + author-list + year) across entries with different keys; reports candidate merge pairs with similarity score, does not auto-merge without `--fix`.

## Fix behavior

- Default run (`bibcheck check`) is diagnose-only: report findings, exit code reflects highest severity found (nonzero on any error, for CI use).
- `--fix` applies only checks whose findings are marked `fixable`:
  - Journal-name spelling normalization (once a canonical spelling is established from Crossref or majority-vote across entries)
  - Confirmed-duplicate merging (only when similarity exceeds a high-confidence threshold; borderline cases are reported but never auto-merged)
- Findings requiring human judgment (missing fields, Crossref mismatches, low-confidence duplicates) are always diagnose-only, never auto-fixed.
- `.bib` is plain text — user is expected to review the resulting `git diff` before committing; the tool does not commit on its own.

## Output

- **Terminal (default):** `rich`-based report, findings grouped by severity, one line per finding with `file:line` where available, summary count at the end.
- **`--json`:** structured output matching the `Finding` schema, for CI pipelines or future editor integrations.

## Error handling

- Malformed `.bib`/`.tex` files that fail to parse: reported as a single top-level error with the parse failure location, checkers do not run on unparseable input (fail fast rather than partial/silent results).
- Crossref API unavailable/rate-limited: `crossref_verify` checker degrades to a warning ("Crossref unreachable, skipping verification for N entries") rather than failing the whole run; other checkers still execute.
- Cache corruption: cache is treated as disposable — on read failure, falls back to a live lookup and rewrites the cache entry.

## Testing

- Unit tests per checker against fixture `.bib`/`.tex` pairs with known, deliberately injected errors (one fixture set per error class).
- Crossref calls mocked in tests via recorded fixture responses — no live network dependency in CI.
- `--fix` tests assert the resulting `.bib` content exactly, plus that non-fixable findings are left untouched.

## Distribution & promotion (see prior conversation for full rationale)

- `pip install bibcheck`, PyPI package.
- README leads with a terminal-output GIF on a real messy `.bib` file.
- JOSS (Journal of Open Source Software) submission post-launch for citable authorship and academic-audience credibility.
- GitHub topics: `bibtex`, `latex`, `citation-management`, `academia`, `reproducible-research`.
- License: MIT (default; open to reconsidering Apache-2.0/GPL before first release).

## Future work (explicitly out of scope for v1)

- Word `.docx` diagnostic scanning for EndNote/Mendeley field-code mismatches (separate design/spec).
- `--verify` depth tuning (e.g., skip Crossref for entries already verified in a prior run beyond cache TTL).
- Editor/IDE integration (VS Code LaTeX Workshop plugin, etc.).
- UI/docs localization (terminal output, README, error messages in languages other than English). Deferred until v1 shows adoption signal; if pursued, add a translation layer (e.g. gettext) around report strings rather than hardcoding English throughout, so a future translation is additive.
- Non-Latin-script author names/titles in bibliography entries (e.g. Japanese, Chinese) — separate concern from UI localization; affects the parser and duplicate-detection fuzzy matching (cross-script similarity), not just displayed strings. Needs its own design pass if prioritized.
