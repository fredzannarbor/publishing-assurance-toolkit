"""Canonical JSON helpers used by hashes and portable reports."""

from __future__ import annotations

import json
from typing import Any


class CanonicalizationError(ValueError):
    """Raised when a value cannot be represented canonically."""


def canonical_bytes(value: Any) -> bytes:
    """Return deterministic UTF-8 JSON for an integer-only JSON subset.

    Decimal measurements must be encoded as strings. Avoiding binary floats
    makes hashes stable across languages and runtimes.
    """
    if isinstance(value, float):
        raise CanonicalizationError(
            "floats are not canonical; encode decimal measurements as strings"
        )
    if isinstance(value, dict):
        if not all(isinstance(key, str) for key in value):
            raise CanonicalizationError("all object keys must be strings")
        parts = []
        for key in sorted(value):
            encoded_key = json.dumps(key, ensure_ascii=False)
            encoded_value = canonical_bytes(value[key]).decode("utf-8")
            parts.append(f"{encoded_key}:{encoded_value}")
        return ("{" + ",".join(parts) + "}").encode("utf-8")
    if isinstance(value, list):
        return (
            "["
            + ",".join(canonical_bytes(item).decode("utf-8") for item in value)
            + "]"
        ).encode("utf-8")
    if value is None or isinstance(value, (str, int, bool)):
        return json.dumps(
            value, ensure_ascii=False, separators=(",", ":"), allow_nan=False
        ).encode("utf-8")
    raise CanonicalizationError(
        f"unsupported canonical value: {type(value).__name__}"
    )

