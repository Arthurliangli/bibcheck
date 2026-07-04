from pathlib import Path

from bibcheck.fixer.apply_fixes import apply_fixes
from bibcheck.models import Finding
from bibcheck.parser.bib_parser import parse_bib_file

ORIGINAL_BIB = """
@article{smith2020,
  author = {Smith, John},
  title = {A Great Paper},
  journal = {Journal of Testing},
  year = {2020},
  volume = {5},
}

@article{smithj2020,
  author = {Smith, J.},
  title = {A great paper},
  journal = {Journal of Testing},
  year = {2020},
  volume = {5},
}
"""


def make_duplicate_finding(removed_key: str, kept_key: str) -> Finding:
    return Finding(
        severity="warning",
        entry_key=kept_key,
        checker="duplicates",
        message=f"{kept_key} and {removed_key} appear to be the same paper",
        location="refs.bib",
        fixable=True,
        fix_preview=f"merge {removed_key} into {kept_key}",
    )


def test_apply_fixes_removes_merged_duplicate_and_rewrites_file(tmp_path: Path):
    bib_path = tmp_path / "refs.bib"
    bib_path.write_text(ORIGINAL_BIB, encoding="utf-8")
    entries = parse_bib_file(bib_path)
    finding = make_duplicate_finding(removed_key="smithj2020", kept_key="smith2020")

    changes = apply_fixes(entries, [finding], bib_path)

    assert changes == ["Merged duplicate 'smithj2020' into 'smith2020'"]
    remaining = parse_bib_file(bib_path)
    assert {e.key for e in remaining} == {"smith2020"}


def test_apply_fixes_returns_empty_when_no_fixable_findings(tmp_path: Path):
    bib_path = tmp_path / "refs.bib"
    bib_path.write_text(ORIGINAL_BIB, encoding="utf-8")
    entries = parse_bib_file(bib_path)
    non_fixable = Finding(
        severity="error",
        entry_key="smith2020",
        checker="missing_fields",
        message="missing field",
        location="refs.bib",
        fixable=False,
        fix_preview=None,
    )

    changes = apply_fixes(entries, [non_fixable], bib_path)

    assert changes == []
    assert bib_path.read_text(encoding="utf-8") == ORIGINAL_BIB
