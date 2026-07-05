"""Command-line entry point for bibcheck."""
from __future__ import annotations

import sys
from pathlib import Path

import click
from rich.console import Console

from bibcheck.checkers.cite_mismatch import CiteMismatchChecker
from bibcheck.checkers.crossref_verify import CrossrefVerifyChecker
from bibcheck.checkers.docx_consistency import DocxConsistencyChecker
from bibcheck.checkers.duplicates import DuplicatesChecker
from bibcheck.checkers.missing_fields import MissingFieldsChecker
from bibcheck.fixer.apply_fixes import apply_fixes
from bibcheck.models import Finding
from bibcheck.parser.bib_parser import parse_bib_files
from bibcheck.parser.docx_parser import extract_docx_citations
from bibcheck.parser.tex_parser import extract_citations_from_files
from bibcheck.report.json_report import render_json_report
from bibcheck.report.terminal import render_terminal_report

ALL_CHECKER_FACTORIES = {
    "missing_fields": MissingFieldsChecker,
    "cite_mismatch": CiteMismatchChecker,
    "duplicates": DuplicatesChecker,
    "crossref_verify": CrossrefVerifyChecker,
}


@click.command()
@click.option(
    "--bib",
    "bib_paths",
    multiple=True,
    type=click.Path(exists=True, path_type=Path),
    help="Path to a .bib file. May be given multiple times.",
)
@click.option(
    "--tex",
    "tex_paths",
    multiple=True,
    type=click.Path(exists=True, path_type=Path),
    help="Path to a .tex file. May be given multiple times.",
)
@click.option(
    "--docx",
    "docx_paths",
    multiple=True,
    type=click.Path(exists=True, path_type=Path),
    help=(
        "Path to a .docx file to check for mixed reference-manager citations "
        "(EndNote/Zotero/Mendeley). May be given multiple times. Diagnose-only; "
        "best-effort extraction, not a guarantee of universal Word-plugin support."
    ),
)
@click.option(
    "--only",
    "only_checkers",
    multiple=True,
    type=click.Choice(sorted(ALL_CHECKER_FACTORIES)),
    help="Run only the named .bib/.tex checker(s). Does not affect --docx checking. May be given multiple times.",
)
@click.option("--json", "json_output", is_flag=True, help="Emit findings as JSON.")
@click.option(
    "--fix",
    "apply_fix",
    is_flag=True,
    help="Apply safe, fixable findings back to the .bib file(s). Has no effect on --docx findings (diagnose-only).",
)
def main(
    bib_paths: tuple[Path, ...],
    tex_paths: tuple[Path, ...],
    docx_paths: tuple[Path, ...],
    only_checkers: tuple[str, ...],
    json_output: bool,
    apply_fix: bool,
) -> None:
    """Check .bib/.tex and/or .docx file(s) for citation consistency problems."""
    if not bib_paths and not docx_paths:
        raise click.UsageError("Provide at least one of --bib or --docx (nothing to check otherwise).")

    entries = parse_bib_files(list(bib_paths))
    citations = extract_citations_from_files(list(tex_paths))

    active_names = only_checkers or tuple(ALL_CHECKER_FACTORIES)
    checkers = [ALL_CHECKER_FACTORIES[name]() for name in active_names]

    findings: list[Finding] = []
    for checker in checkers:
        findings.extend(checker.run(entries, citations))

    for docx_path in docx_paths:
        docx_citations = extract_docx_citations(docx_path)
        findings.extend(DocxConsistencyChecker().run(docx_citations))

    if apply_fix:
        for bib_path in bib_paths:
            path_entries = [e for e in entries if e.source_file == str(bib_path)]
            path_findings = [f for f in findings if f.location == str(bib_path)]
            changes = apply_fixes(path_entries, path_findings, bib_path)
            for change in changes:
                click.echo(f"[fix] {bib_path}: {change}", err=True)

    if json_output:
        click.echo(render_json_report(findings))
    else:
        render_terminal_report(findings, console=Console())

    if any(f.severity == "error" for f in findings):
        sys.exit(1)


if __name__ == "__main__":
    main()
