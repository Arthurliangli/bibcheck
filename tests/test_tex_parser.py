from pathlib import Path

from bibcheck.parser.tex_parser import extract_citations, extract_citations_from_files


def test_extract_citations_finds_simple_cite(tmp_path: Path):
    tex_path = tmp_path / "paper.tex"
    tex_path.write_text("Prior work \\cite{smith2020} shows this.\n", encoding="utf-8")

    citations = extract_citations(tex_path)

    assert len(citations) == 1
    assert citations[0].key == "smith2020"
    assert citations[0].line == 1


def test_extract_citations_handles_multiple_keys_and_variants(tmp_path: Path):
    tex_path = tmp_path / "paper.tex"
    tex_path.write_text(
        "As shown \\citep{jones2021,lee2019} and \\citet[p. 5]{kim2022}.\n",
        encoding="utf-8",
    )

    citations = extract_citations(tex_path)

    assert {c.key for c in citations} == {"jones2021", "lee2019", "kim2022"}


def test_extract_citations_from_files_concatenates(tmp_path: Path):
    tex1 = tmp_path / "intro.tex"
    tex1.write_text("\\cite{a2020}\n", encoding="utf-8")
    tex2 = tmp_path / "results.tex"
    tex2.write_text("\\cite{b2021}\n", encoding="utf-8")

    citations = extract_citations_from_files([tex1, tex2])

    assert {c.key for c in citations} == {"a2020", "b2021"}
