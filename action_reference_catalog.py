"""Read-only searchable index of documented Core sub-actions.

Catalogue entries are documentation references, not executable runtime contracts.
Execution remains gated by the native action executor registry and policy layer.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

_DEFAULT_INDEX = Path(__file__).resolve().parent / "data" / "reference" / "sub_actions.core.index.json"
_MAX_INDEX_BYTES = 512 * 1024
_MAX_RECORDS = 500
_MAX_QUERY_LENGTH = 160
_KEY_RE = re.compile(r"^core/[a-z0-9-]+/[a-z0-9-]+$")
_CATEGORY_RE = re.compile(r"^[a-z0-9-]{1,48}$")


def load_core_subaction_reference_catalog(path: str | Path | None = None) -> list[dict[str, str]]:
    """Load and validate the bounded documentation index without granting execution."""
    source = Path(path) if path is not None else _DEFAULT_INDEX
    try:
        with source.open("rb") as stream:
            raw = stream.read(_MAX_INDEX_BYTES + 1)
    except OSError as exc:
        raise ValueError("Core sub-action reference catalogue is unavailable.") from exc
    if len(raw) > _MAX_INDEX_BYTES:
        raise ValueError("Core sub-action reference catalogue exceeds its size limit.")
    try:
        document: Any = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("Core sub-action reference catalogue is invalid JSON.") from exc
    if type(document) is not dict or set(document) != {"schemaVersion", "kind", "sourcePageCount", "records"}:
        raise ValueError("Core sub-action reference catalogue has an invalid document shape.")
    if (type(document["schemaVersion"]) is not int or document["schemaVersion"] != 1
            or document["kind"] != "documentation-reference-index"
            or type(document["sourcePageCount"]) is not int
            or not 0 <= document["sourcePageCount"] <= _MAX_RECORDS
            or type(document["records"]) is not list
            or len(document["records"]) > _MAX_RECORDS
            or document["sourcePageCount"] != len(document["records"])):
        raise ValueError("Core sub-action reference catalogue has invalid version or counts.")
    records: list[dict[str, str]] = []
    seen: set[str] = set()
    for record in document["records"]:
        if type(record) is not dict or set(record) != {"key", "title", "category"}:
            raise ValueError("Core sub-action reference catalogue contains an invalid record.")
        key, title, category = record["key"], record["title"], record["category"]
        if (type(key) is not str or not _KEY_RE.fullmatch(key) or key in seen
                or type(title) is not str or not title.strip() or len(title) > 160
                or type(category) is not str or not _CATEGORY_RE.fullmatch(category)):
            raise ValueError("Core sub-action reference catalogue contains invalid metadata.")
        seen.add(key)
        records.append({"key": key, "title": title, "category": category,
                        "execution_status": "reference_only"})
    return records


def search_core_subaction_reference_catalog(
    query: str = "", category: str | None = None, limit: int = 50,
    records: list[dict[str, str]] | None = None,
) -> list[dict[str, str]]:
    """Search titles, documentation keys and categories; never implies executability."""
    if type(query) is not str or len(query) > _MAX_QUERY_LENGTH:
        raise ValueError("Catalogue search query is invalid.")
    if category is not None and (type(category) is not str or not _CATEGORY_RE.fullmatch(category)):
        raise ValueError("Catalogue category is invalid.")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Catalogue result limit is invalid.")
    source = load_core_subaction_reference_catalog() if records is None else records
    needle = query.strip().casefold()
    category_filter = category.casefold() if category else None
    matches = [
        item for item in source
        if (category_filter is None or item["category"].casefold() == category_filter)
        and (not needle or needle in item["title"].casefold()
             or needle in item["key"].casefold()
             or needle in item["category"].casefold())
    ]
    return matches[:limit]
