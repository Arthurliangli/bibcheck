import json
from pathlib import Path

from click.testing import CliRunner

from bibcheck.cli import main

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
