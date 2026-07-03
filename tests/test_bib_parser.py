from pathlib import Path

import pytest

from bibcheck.parser.bib_parser import parse_bib_file, parse_bib_files

VALID_BIB = """
@article{smith2020,
  author = {Smith, John},
  title = {A Great Paper},
  journal = {Journal of Testing},
  year = {2020},
  volume = {5},
}
"""

MALFORMED_BIB = """
this is not valid bibtex at all {{{
"""


def test_parse_bib_file_extracts_entry(tmp_path: Path):
    bib_path = tmp_path / "refs.bib"
    bib_path.write_text(VALID_BIB, encoding="utf-8")

    entries = parse_bib_file(bib_path)

    assert len(entries) == 1
    entry = entries[0]
    assert entry.key == "smith2020"
    assert entry.entry_type == "article"
    assert entry.fields["author"] == "Smith, John"
    assert entry.fields["year"] == "2020"
    assert entry.source_file == str(bib_path)


def test_parse_bib_file_raises_on_malformed_input(tmp_path: Path):
    bib_path = tmp_path / "broken.bib"
    bib_path.write_text(MALFORMED_BIB, encoding="utf-8")

    with pytest.raises(ValueError, match="Failed to parse"):
        parse_bib_file(bib_path)


def test_parse_bib_files_concatenates_multiple_files(tmp_path: Path):
    bib1 = tmp_path / "a.bib"
    bib1.write_text(VALID_BIB, encoding="utf-8")
    bib2 = tmp_path / "b.bib"
    bib2.write_text(VALID_BIB.replace("smith2020", "jones2021"), encoding="utf-8")

    entries = parse_bib_files([bib1, bib2])

    assert {e.key for e in entries} == {"smith2020", "jones2021"}
