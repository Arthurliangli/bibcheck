"""Client for looking up bibliographic records against the Crossref API."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import requests

from bibcheck.crossref.cache import CrossrefCache, cache_key_for

CROSSREF_WORKS_URL = "https://api.crossref.org/works"
REQUEST_TIMEOUT_SECONDS = 10

FetchFn = Callable[[str, dict], "dict | None"]


@dataclass
class CrossrefResult:
    """A normalized Crossref lookup result."""

    found: bool
    title: str | None = None
    year: str | None = None
    journal: str | None = None
    authors: list[str] | None = None


class CrossrefUnavailableError(Exception):
    """Raised when the Crossref API cannot be reached at all (network-level failure)."""


def default_fetch(url: str, params: dict) -> dict | None:
    """Default fetch implementation: a real HTTP GET against Crossref."""
    try:
        response = requests.get(url, params=params, timeout=REQUEST_TIMEOUT_SECONDS)
    except requests.RequestException as exc:
        raise CrossrefUnavailableError(str(exc)) from exc

    if response.status_code != 200:
        return None
    return response.json()


class CrossrefClient:
    """Looks up entries against Crossref, by DOI or by title+author, with local caching."""

    def __init__(self, cache: CrossrefCache | None = None, fetch_fn: FetchFn = default_fetch):
        self.cache = cache or CrossrefCache()
        self.fetch_fn = fetch_fn

    def lookup(self, doi: str | None, title: str, authors: str) -> CrossrefResult:
        """Look up a record by DOI if available, else by title+author search."""
        key = cache_key_for(doi, title, authors)
        cached = self.cache.get(key)
        if cached is not None:
            return CrossrefResult(**cached)

        result = self._fetch_from_crossref(doi, title)
        self.cache.set(key, result.__dict__)
        return result

    def _fetch_from_crossref(self, doi: str | None, title: str) -> CrossrefResult:
        if doi:
            data = self.fetch_fn(f"{CROSSREF_WORKS_URL}/{doi}", {})
            message = data.get("message") if data else None
        else:
            data = self.fetch_fn(CROSSREF_WORKS_URL, {"query.bibliographic": title, "rows": 1})
            items = data.get("message", {}).get("items", []) if data else []
            message = items[0] if items else None

        if not message:
            return CrossrefResult(found=False)

        journal_list = message.get("container-title") or []
        year = None
        for date_field in ("published-print", "published-online", "issued"):
            date_parts = message.get(date_field, {}).get("date-parts")
            if date_parts and date_parts[0]:
                year = str(date_parts[0][0])
                break

        authors = [
            f"{a.get('family', '')}, {a.get('given', '')}".strip(", ")
            for a in message.get("author", [])
        ]

        titles = message.get("title") or []
        return CrossrefResult(
            found=True,
            title=titles[0] if titles else None,
            year=year,
            journal=journal_list[0] if journal_list else None,
            authors=authors,
        )
