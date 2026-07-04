import json
from pathlib import Path

from click.testing import CliRunner

from bibcheck.cli import main
from bibcheck.parser.bib_parser import parse_bib_file

VALID_BIB = """
@article{smith2020,
  author = {Smith, John},
  title = {A Great Paper},
  journal = {Journal of Testing},
  year = {2020},
  volume = {5},
}
"""

INCOMPLETE_BIB = """
@article{jones2021,
  author = {Jones, Ann},
  title = {Missing Fields Paper},
  year = {2021},
}
"""


def test_cli_reports_missing_fields_and_exits_nonzero(tmp_path: Path):
    bib_path = tmp_path / "refs.bib"
    bib_path.write_text(INCOMPLETE_BIB, encoding="utf-8")
    runner = CliRunner()

    result = runner.invoke(main, ["--bib", str(bib_path), "--only", "missing_fields"])

    assert result.exit_code == 1
    assert "jones2021" in result.output
    assert "journal" in result.output


def test_cli_exits_zero_when_no_errors(tmp_path: Path):
    bib_path = tmp_path / "refs.bib"
    bib_path.write_text(VALID_BIB, encoding="utf-8")
    tex_path = tmp_path / "paper.tex"
    tex_path.write_text("\\cite{smith2020}\n", encoding="utf-8")
    runner = CliRunner()

    result = runner.invoke(
        main,
        [
            "--bib", str(bib_path),
            "--tex", str(tex_path),
            "--only", "missing_fields",
            "--only", "cite_mismatch",
        ],
    )

    assert result.exit_code == 0
    assert "No issues found" in result.output


def test_cli_json_output_is_valid_json(tmp_path: Path):
    bib_path = tmp_path / "refs.bib"
    bib_path.write_text(INCOMPLETE_BIB, encoding="utf-8")
    runner = CliRunner()

    result = runner.invoke(main, ["--bib", str(bib_path), "--only", "missing_fields", "--json"])

    parsed = json.loads(result.output)
    assert len(parsed) == 1
    assert parsed[0]["entry_key"] == "jones2021"


FILE_A_BIB = """
@article{smith2020,
  author = {Smith, John},
  title = {Board Diversity and Firm Performance},
  journal = {Journal of Testing},
  year = {2020},
  volume = {5},
}

@article{smithj2020,
  author = {Smith, John},
  title = {Board diversity and firm performance},
  journal = {Journal of Testing},
  year = {2020},
  volume = {5},
}
"""

FILE_B_BIB = """
@article{jones2021,
  author = {Jones, Ann},
  title = {CEO Turnover and Subsidiary Exit},
  journal = {Journal of Governance},
  year = {2021},
  volume = {3},
}

@article{jonesa2021,
  author = {Jones, Ann},
  title = {CEO turnover and subsidiary exit},
  journal = {Journal of Governance},
  year = {2021},
  volume = {3},
}
"""


def test_cli_fix_does_not_cross_contaminate_multiple_bib_files(tmp_path: Path):
    """Regression test: --fix with multiple --bib files must scope each file's
    rewritten entries to that file only, never mixing in entries from other files."""
    bib_path_a = tmp_path / "fileA.bib"
    bib_path_a.write_text(FILE_A_BIB, encoding="utf-8")
    bib_path_b = tmp_path / "fileB.bib"
    bib_path_b.write_text(FILE_B_BIB, encoding="utf-8")
    runner = CliRunner()

    result = runner.invoke(
        main,
        [
            "--bib", str(bib_path_a),
            "--bib", str(bib_path_b),
            "--only", "duplicates",
            "--fix",
        ],
    )

    assert result.exit_code == 0

    entries_a = parse_bib_file(bib_path_a)
    entries_b = parse_bib_file(bib_path_b)

    keys_a = {e.key for e in entries_a}
    keys_b = {e.key for e in entries_b}

    assert keys_a == {"smith2020"}
    assert keys_b == {"jones2021"}
    assert keys_a.isdisjoint(keys_b)
