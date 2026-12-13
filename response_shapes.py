"""Normalize the row and scalar shapes returned by Supabase/PostgREST."""

from __future__ import annotations

from typing import Any


def rows_from_response(value: Any) -> list[dict[str, Any]]:
    """Return row dictionaries for either a single-row object or a row list."""
    if isinstance(value, dict):
        return [value]
    if isinstance(value, list):
        return [row for row in value if isinstance(row, dict)]
    return []


def id_from_response(value: Any, *keys: str) -> str | None:
    """Extract an ID from scalar, row, or singleton/table-valued RPC responses."""
    if isinstance(value, str):
        candidate = value.strip()
        return candidate or None
    if isinstance(value, dict):
        for key in keys:
            candidate = value.get(key)
            if isinstance(candidate, str) and candidate.strip():
                return candidate.strip()
            if isinstance(candidate, (dict, list, tuple)):
                extracted = id_from_response(candidate, *keys)
                if extracted:
                    return extracted
        return None
    if isinstance(value, (list, tuple)):
        for item in value:
            extracted = id_from_response(item, *keys)
            if extracted:
                return extracted
    return None
