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


CROSS_FILE_A_BIB = """
@article{smith2020,
  author = {Smith, John},
  title = {Board Diversity and Firm Performance},
  journal = {Journal of Testing},
  year = {2020},
  volume = {5},
}
"""

CROSS_FILE_B_BIB = """
@article{smithj2020,
  author = {Smith, John},
  title = {Board diversity and firm performance},
  journal = {Journal of Testing},
  year = {2020},
  volume = {5},
}
"""


def test_cli_fix_does_not_silently_no_op_on_cross_file_duplicate(tmp_path: Path):
    """Regression test for the cross-file duplicate --fix bug: a genuine duplicate
    pair split across two .bib files must not be silently left untouched while the
    CLI still claims a merge happened. Since cross-file duplicates are no longer
    fixable, both entries must survive and no '[fix] ... Merged' message should
    reference this pair."""
    bib_path_a = tmp_path / "refs_a.bib"
    bib_path_a.write_text(CROSS_FILE_A_BIB, encoding="utf-8")
    bib_path_b = tmp_path / "refs_b.bib"
    bib_path_b.write_text(CROSS_FILE_B_BIB, encoding="utf-8")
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

    # Nothing should have been silently (and incorrectly) removed.
    assert keys_a == {"smith2020"}
    assert keys_b == {"smithj2020"}

    # No fix-progress output should claim a merge happened for this pair.
    assert "Merged" not in result.output


def test_cli_fix_with_json_keeps_stdout_pure_json(tmp_path: Path):
    """--fix combined with --json must not leak '[fix] ...' progress lines into
    stdout: they are written to stderr so that stdout remains valid JSON for
    pipelines like `bibcheck --json --fix | jq`."""
    bib_path = tmp_path / "refs.bib"
    bib_path.write_text(FILE_A_BIB, encoding="utf-8")
    runner = CliRunner(mix_stderr=False)

    result = runner.invoke(
        main,
        [
            "--bib", str(bib_path),
            "--only", "duplicates",
            "--fix",
            "--json",
        ],
    )

    assert result.exit_code == 0

    # stdout must be pure, valid JSON with no '[fix] ...' text mixed in.
    parsed = json.loads(result.output)
    assert isinstance(parsed, list)
    assert "[fix]" not in result.output

    # The fix progress message should still be visible, just on stderr.
    assert "[fix]" in result.stderr
    assert "Merged" in result.stderr


def test_cli_docx_flag_reports_mixed_reference_managers(tmp_path):
    en_cite = (
        '<w:r><w:instrText xml:space="preserve"> ADDIN EN.CITE '
        "&lt;EndNote&gt;&lt;Cite&gt;&lt;Author&gt;Smith&lt;/Author&gt;"
        "&lt;Year&gt;2020&lt;/Year&gt;&lt;rec-number&gt;1&lt;/rec-number&gt;"
        "&lt;record&gt;&lt;titles&gt;&lt;title&gt;A Great Paper&lt;/title&gt;&lt;/titles&gt;&lt;/record&gt;"
        "&lt;/Cite&gt;&lt;/EndNote&gt;</w:instrText></w:r>"
    )
    import json as json_module
    import zipfile

    csl_payload = json_module.dumps(
        {
            "citationItems": [
                {
                    "id": "ITEM-1",
                    "itemData": {
                        "title": "A Different Paper",
                        "author": [{"family": "Jones", "given": "Ann"}],
                        "issued": {"date-parts": [[2021]]},
                    },
                }
            ]
        }
    )
    csl_cite = (
        '<w:r><w:instrText xml:space="preserve"> ADDIN CSL_CITATION '
        f"{csl_payload}</w:instrText></w:r>"
    )
    docx_path = tmp_path / "paper.docx"
    with zipfile.ZipFile(docx_path, "w") as archive:
        archive.writestr(
            "word/document.xml",
            '<?xml version="1.0"?><w:document><w:body>'
            f"<w:p>{en_cite}</w:p><w:p>{csl_cite}</w:p>"
            "</w:body></w:document>",
        )

    from click.testing import CliRunner

    from bibcheck.cli import main

    runner = CliRunner()
    result = runner.invoke(main, ["--docx", str(docx_path), "--json"])

    parsed = json_module.loads(result.output)
    assert any("multiple reference managers" in f["message"] for f in parsed)


def test_cli_requires_at_least_one_input_source(tmp_path):
    from click.testing import CliRunner

    from bibcheck.cli import main

    runner = CliRunner()
    result = runner.invoke(main, [])

    assert result.exit_code != 0


def test_cli_bib_only_still_works_without_docx(tmp_path):
    bib_path = tmp_path / "refs.bib"
    bib_path.write_text(
        "@article{smith2020,\n"
        "  author = {Smith, John},\n"
        "  title = {A Great Paper},\n"
        "  journal = {Journal of Testing},\n"
        "  year = {2020},\n"
        "  volume = {5},\n"
        "}\n",
        encoding="utf-8",
    )

    from click.testing import CliRunner

    from bibcheck.cli import main

    runner = CliRunner()
    result = runner.invoke(main, ["--bib", str(bib_path), "--only", "missing_fields"])

    assert result.exit_code == 0
