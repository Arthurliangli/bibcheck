from pathlib import Path

from bibcheck.crossref.cache import CrossrefCache, cache_key_for


def test_cache_key_prefers_doi():
    key = cache_key_for("10.1000/xyz", "Some Title", "Smith, John")
    assert key == "10.1000/xyz"


def test_cache_key_falls_back_to_title_author_hash():
    key = cache_key_for(None, "Some Title", "Smith, John")
    assert key != ""
    assert key == cache_key_for(None, "Some Title", "Smith, John")


def test_set_then_get_roundtrips(tmp_path: Path):
    cache = CrossrefCache(cache_dir=tmp_path)
    cache.set("10.1000/xyz", {"title": "Some Title", "year": "2020"})

    result = cache.get("10.1000/xyz")

    assert result == {"title": "Some Title", "year": "2020"}


def test_get_returns_none_on_cache_miss(tmp_path: Path):
    cache = CrossrefCache(cache_dir=tmp_path)

    assert cache.get("nonexistent") is None


def test_get_returns_none_on_corrupted_cache_file(tmp_path: Path):
    cache = CrossrefCache(cache_dir=tmp_path)
    cache.set("10.1000/xyz", {"title": "Some Title"})
    corrupted_path = cache._path_for("10.1000/xyz")
    corrupted_path.write_text("not valid json{{{", encoding="utf-8")

    assert cache.get("10.1000/xyz") is None
