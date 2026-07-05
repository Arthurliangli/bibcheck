# bibcheck v2: Word (.docx) Citation Consistency — Design Spec

Date: 2026-07-04
Status: Approved (v2 scope, decided without user review per explicit instruction to proceed autonomously)

## Problem

v1 covers LaTeX/BibTeX projects only. The original motivating pain point — co-authors mixing EndNote and Mendeley/Zotero citation plugins in a shared Word manuscript, producing inconsistent or duplicated references — was explicitly deferred out of v1 ("Future work" in the v1 design spec) because `.docx` citation field codes are undocumented, reverse-engineered territory, unlike the well-specified `.bib`/`.tex` formats.

This spec defines a scoped, realistically-buildable v2 slice of that deferred problem.

## What Word citation field codes actually are

A `.docx` file is a zip archive. The visible document text lives in `word/document.xml`. A citation inserted by a reference-manager Word plugin is stored as a Word "field" — an `ADDIN` field code whose instruction text (`w:instrText`) contains manager-specific embedded data:

- **EndNote** (`Cite While You Write`): instruction text contains `ADDIN EN.CITE` followed by an embedded, EndNote-specific XML-like blob with citation records (author, year, title, record number, etc.), duplicated in both a "display" and "raw" form within the same field.
- **Zotero / Mendeley** (both moved to the same underlying mechanism — CSL/citeproc): instruction text contains `ADDIN CSL_CITATION` followed by an embedded **JSON** payload (a CSL citation object) with `itemData` including `title`, `author`, `issued` (year), etc.

There is no public spec for either format — this is genuinely reverse-engineered based on observed output, and coverage will be best-effort, not exhaustive. This limitation is called out directly in the README, not hidden.

## v2 Goals

- Detect and extract citation instances from both `EN.CITE` (EndNote) and `CSL_CITATION` (Zotero/Mendeley) field codes in a `.docx` file.
- Flag two things:
  1. **Mixed reference managers in one document** — both EndNote and Zotero/Mendeley field codes present, which is itself the root cause of the inconsistency problem this tool exists to catch.
  2. **Same paper cited via both formats with diverging metadata** — fuzzy-matches citation instances across the two formats by title+year (reusing the same approach as v1's `duplicates` checker) and flags cases where the same underlying paper appears to be cited through both a mixed set of plugins, which is exactly the failure mode that causes downstream reference-list inconsistency in Word.
- Diagnose-only (matches the decision made during v1 brainstorming for the Word case — no file mutation, since safely editing `.docx` field codes programmatically is a much higher-risk operation than rewriting a `.bib` text file).
- New CLI flag `--docx` (repeatable, like `--bib`/`--tex`), findings flow through the existing `Finding`/reporter pipeline unchanged.

## Non-goals (v2)

- Auto-fixing/merging anything in a `.docx` (diagnose-only, as in v1's original Word decision).
- Cross-checking `.docx` citations against a `.bib` file (that would require matching field-code metadata against `.bib` entries — a real feature, but out of scope for this slice; today's real pain point is co-authors' *managers* conflicting with each other, not a bib-file mismatch).
- Reconstructing full bibliography lists from `.docx` (only in-text citation field codes are parsed, not the rendered "Works Cited" section text).
- 100% format coverage — Word plugin output varies by plugin version; this extracts what's structurally recognizable from the two dominant patterns and reports what it can, not more.

## Architecture

```
src/bibcheck/
├── parser/
│   └── docx_parser.py       # .docx -> list[DocxCitation]
├── checkers/
│   └── docx_consistency.py  # mixed-manager + cross-manager duplicate detection -> list[Finding]
└── cli.py                   # gains --docx option, wires docx path in parallel to bib/tex path
```

`DocxConsistencyChecker` does NOT implement the `Checker` protocol from v1 (which is `run(entries, citations) -> list[Finding]`) — it operates on a different data shape (`list[DocxCitation]`, not `Entry`/`Citation`). Forcing it into the existing protocol would mean stuffing unrelated data through `Entry`/`Citation` fields it doesn't have a real use for. Instead, `cli.py` calls it directly as a separate step, alongside (not through) `ALL_CHECKER_FACTORIES`. This is a deliberate scope-honest deviation from the v1 pattern, not an oversight.

### Data model addition (`src/bibcheck/models.py`)

```python
@dataclass
class DocxCitation:
    """A single reference-manager citation field extracted from a .docx file."""

    manager: Literal["endnote", "zotero_mendeley"]
    raw_id: str            # EndNote record number, or CSL citation item id
    title: str | None
    year: str | None
    authors: str | None
    source_file: str
    field_index: int        # ordinal position among all citation fields found, for locating in messages
```

### Extraction approach (`docx_parser.py`)

1. Open the `.docx` as a `zipfile.ZipFile`, read `word/document.xml` as text.
2. Regex-scan for `ADDIN EN\.CITE` and `ADDIN CSL_CITATION` occurrences within `<w:instrText>` runs (Word splits field instruction text across multiple runs; concatenate all `<w:instrText>` content between the field's begin/separate/end markers before scanning, rather than assuming one run holds the whole thing).
3. For an `EN.CITE` match: extract the embedded XML-like record blob that follows, and pull `<Author>`, `<Year>`, `<Title>` values via a permissive regex (EndNote's internal format is not well-formed XML in all Word versions, so this is regex-based, not a strict XML parse).
4. For a `CSL_CITATION` match: the payload after the marker is JSON — parse it with `json.loads` (wrapped in try/except; a payload that fails to parse is skipped, not fatal, consistent with v1's "no test may crash on partial/malformed input" spirit) and pull `citationItems[].itemData.title`, `.author`, `.issued.date-parts`.
5. Return `list[DocxCitation]`, one per recognized field instance, in document order.

Unrecognized/unparseable field instances are silently skipped (not an error) — this is inherent to best-effort reverse-engineered parsing, and is documented in the README as a known limitation, not presented as a bug.

### Checks (`docx_consistency.py`)

```python
class DocxConsistencyChecker:
    name = "docx_consistency"

    def run(self, citations: list[DocxCitation]) -> list[Finding]:
        ...
```

1. **Mixed-manager detection**: if both `"endnote"` and `"zotero_mendeley"` appear anywhere in the citation list, emit one `Finding` (`severity="warning"`, `entry_key=None`) naming both managers and their counts — this is the direct, root-cause signal for "your co-authors are using different reference managers in this file."
2. **Cross-manager duplicate detection**: for every pair of `DocxCitation` instances from *different* managers, fuzzy-match `title` (same `rapidfuzz.fuzz.token_sort_ratio` approach and threshold as v1's `DuplicatesChecker`, reusing `TITLE_SIMILARITY_THRESHOLD = 90.0`) and, when both have a `year`, require it to match. Emit one `Finding` per matched cross-manager pair (`severity="warning"`, since diagnose-only — there is no `fixable` concept here, always `fixable=False`).

## CLI changes

```
--docx PATH   # repeatable, like --bib/--tex
```

`cli.main` parses any given `--docx` paths via `extract_docx_citations`, runs `DocxConsistencyChecker` directly (not through `ALL_CHECKER_FACTORIES`/`--only`, since it's a structurally separate pipeline — `--only` continues to filter only the four `.bib`/`.tex` checkers), and merges its findings into the same `findings` list before rendering/exit-code logic. If no `--docx` path is given, this step is skipped entirely (zero behavior change for existing `.bib`/`.tex`-only usage).

## Error handling

- A `.docx` that isn't a valid zip (corrupted, or actually a `.doc`/other format renamed) raises a clear top-level error, same fail-fast posture as v1's `.bib` parser — not swallowed.
- A `.docx` with zero recognized citation fields (e.g., a plugin format this tool doesn't recognize, or a document with no citations at all) produces zero `DocxCitation` objects and thus zero findings — not an error, since a document legitimately having no citations is valid input.

## Testing

- Fixture `.docx` files are constructed in tests via a minimal helper that writes a zip containing a hand-crafted `word/document.xml` with synthetic `EN.CITE`/`CSL_CITATION` field-code XML matching the real-world patterns described above — not real Word-plugin output (which isn't practical to fixture reliably), but structurally faithful to the documented extraction logic. This is the same "test the code we actually wrote" principle as the rest of the test suite; it does not claim to validate against every real-world plugin version.
- Crossref/network is not involved in this feature at all — no network-related test concerns beyond what v1 already established.

## Documentation

The README gains a section stating plainly: `.docx` support is best-effort and reverse-engineered (no public spec exists for these field-code formats), diagnose-only, and covers exactly two reference-manager patterns (EndNote, Zotero/Mendeley) — not a guarantee of universal Word-plugin compatibility.

## Future work (still out of scope after v2)

- Auto-fix/normalize `.docx` citations (would require safely rewriting field codes in place — high corruption risk, deliberately deferred again).
- Cross-checking `.docx` citations against a `.bib`/`.tex` project.
- Supporting additional reference-manager Word plugin formats beyond EndNote/Zotero/Mendeley.
- Non-Latin-script author name matching (already deferred from v1, still applies here).
