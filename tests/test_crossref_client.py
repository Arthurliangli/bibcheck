from pathlib import Path

import pytest

from bibcheck.crossref.cache import CrossrefCache
from bibcheck.crossref.client import CrossrefClient, CrossrefUnavailableError

DOI_RESPONSE = {
    "message": {
        "title": ["A Great Paper"],
        "container-title": ["Journal of Testing"],
        "published-print": {"date-parts": [[2020]]},
        "author": [{"family": "Smith", "given": "John"}],
    }
}

SEARCH_RESPONSE = {
    "message": {
        "items": [
            {
                "title": ["A Great Paper"],
                "container-title": ["Journal of Testing"],
                "published-print": {"date-parts": [[2020]]},
                "author": [{"family": "Smith", "given": "John"}],
            }
        ]
    }
}


def test_lookup_by_doi_returns_normalized_result(tmp_path: Path):
    def fake_fetch(url, params):
        assert "10.1000/xyz" in url
        return DOI_RESPONSE

    client = CrossrefClient(cache=CrossrefCache(cache_dir=tmp_path), fetch_fn=fake_fetch)

    result = client.lookup(doi="10.1000/xyz", title="A Great Paper", authors="Smith, John")

    assert result.found is True
    assert result.title == "A Great Paper"
    assert result.year == "2020"
    assert result.journal == "Journal of Testing"
    assert result.authors == ["Smith, John"]


def test_lookup_by_title_when_no_doi(tmp_path: Path):
    def fake_fetch(url, params):
        assert params.get("query.bibliographic") == "A Great Paper"
        return SEARCH_RESPONSE

    client = CrossrefClient(cache=CrossrefCache(cache_dir=tmp_path), fetch_fn=fake_fetch)

    result = client.lookup(doi=None, title="A Great Paper", authors="Smith, John")

    assert result.found is True
    assert result.year == "2020"


def test_lookup_returns_not_found_on_empty_response(tmp_path: Path):
    client = CrossrefClient(cache=CrossrefCache(cache_dir=tmp_path), fetch_fn=lambda url, params: None)

    result = client.lookup(doi="10.1000/missing", title="Nonexistent Paper", authors="Nobody")

    assert result.found is False


def test_lookup_uses_cache_on_second_call(tmp_path: Path):
    call_count = {"n": 0}

    def fake_fetch(url, params):
        call_count["n"] += 1
        return DOI_RESPONSE

    client = CrossrefClient(cache=CrossrefCache(cache_dir=tmp_path), fetch_fn=fake_fetch)

    client.lookup(doi="10.1000/xyz", title="A Great Paper", authors="Smith, John")
    client.lookup(doi="10.1000/xyz", title="A Great Paper", authors="Smith, John")

    assert call_count["n"] == 1


def test_falls_back_to_published_online_when_published_print_is_empty(tmp_path: Path):
    """Crossref often has a 'published-print' key present but with no usable
    date-parts. The client should fall back to 'published-online' in that case,
    rather than stopping because the key merely existed."""
    response = {
        "message": {
            "title": ["A Great Paper"],
            "container-title": ["Journal of Testing"],
            "published-print": {},
            "published-online": {"date-parts": [[2021]]},
            "author": [{"family": "Smith", "given": "John"}],
        }
    }
    client = CrossrefClient(cache=CrossrefCache(cache_dir=tmp_path), fetch_fn=lambda url, params: response)

    result = client.lookup(doi="10.1000/xyz", title="A Great Paper", authors="Smith, John")

    assert result.found is True
    assert result.year == "2021"


def test_falls_back_to_issued_when_print_and_online_are_absent(tmp_path: Path):
    """When neither 'published-print' nor 'published-online' has usable date-parts,
    the client should fall back to the 'issued' field."""
    response = {
        "message": {
            "title": ["A Great Paper"],
            "container-title": ["Journal of Testing"],
            "issued": {"date-parts": [[2019]]},
            "author": [{"family": "Smith", "given": "John"}],
        }
    }
    client = CrossrefClient(cache=CrossrefCache(cache_dir=tmp_path), fetch_fn=lambda url, params: response)

    result = client.lookup(doi="10.1000/xyz", title="A Great Paper", authors="Smith, John")

    assert result.found is True
    assert result.year == "2019"


def test_fetch_fn_raising_unavailable_propagates(tmp_path: Path):
    def failing_fetch(url, params):
        raise CrossrefUnavailableError("network down")

    client = CrossrefClient(cache=CrossrefCache(cache_dir=tmp_path), fetch_fn=failing_fetch)

    with pytest.raises(CrossrefUnavailableError):
        client.lookup(doi="10.1000/xyz", title="A Great Paper", authors="Smith, John")
