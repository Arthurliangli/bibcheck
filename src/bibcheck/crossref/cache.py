"""Local disk cache for Crossref API lookups, keyed by DOI or title+author hash."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

DEFAULT_CACHE_DIR = Path.home() / ".cache" / "bibcheck"


def cache_key_for(doi: str | None, title: str, authors: str) -> str:
    """Build a stable cache key: the DOI if present, else a hash of title+authors."""
    if doi:
        return doi.strip().lower()
    raw = f"{title.strip().lower()}|{authors.strip().lower()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class CrossrefCache:
    """Reads/writes cached Crossref lookup results as JSON files on disk."""

    def __init__(self, cache_dir: Path = DEFAULT_CACHE_DIR):
        self.cache_dir = cache_dir

    def get(self, key: str) -> dict | None:
        path = self._path_for(key)
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return None

    def set(self, key: str, value: dict) -> None:
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        path = self._path_for(key)
        path.write_text(json.dumps(value), encoding="utf-8")

    def _path_for(self, key: str) -> Path:
        safe_key = hashlib.sha256(key.encode("utf-8")).hexdigest()
        return self.cache_dir / f"{safe_key}.json"
