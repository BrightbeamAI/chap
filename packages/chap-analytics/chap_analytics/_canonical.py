"""
CHAP's canonical form and hashes, for checking a ledger row against its entry.

A mirror of ``chap_coordinator.canonical`` and of ``link_hash`` and
``entry_record`` in ``chap_coordinator.audit``, kept here so the base install
can verify a chain with pandas alone. The tests require the two to agree on
every entry of a generated chain.

The canonical form is RFC 8785 (JCS) with CHAP's one restriction: a number is
an integer within the safe-integer range. A decimal travels as a string.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

__all__ = ["canonicalize", "content_hash", "entry_record", "link_hash", "ZERO_HASH"]

ZERO_HASH = "sha256:" + "0" * 64
_MAX_SAFE_INTEGER = 9007199254740991


def _string(s: str) -> str:
    s.encode("utf-8")  # an unpaired surrogate raises here, as it does in the coordinator
    return json.dumps(s, ensure_ascii=False)


def _canon(obj: Any) -> str:
    if obj is None:
        return "null"
    if obj is True:
        return "true"
    if obj is False:
        return "false"
    if isinstance(obj, str):
        return _string(obj)
    if isinstance(obj, int):
        if abs(obj) > _MAX_SAFE_INTEGER:
            raise ValueError("a CHAP canonical integer is within the safe-integer range")
        return str(obj)
    if isinstance(obj, float):
        if obj != obj or obj in (float("inf"), float("-inf")) or not obj.is_integer():
            raise ValueError("a CHAP canonical number is an integer")
        if abs(int(obj)) > _MAX_SAFE_INTEGER:
            raise ValueError("a CHAP canonical integer is within the safe-integer range")
        return str(int(obj))
    if isinstance(obj, dict):
        for key in obj:
            if not isinstance(key, str):
                raise TypeError("JCS object keys are strings")
        keys = sorted(obj, key=lambda k: k.encode("utf-16-be"))
        return "{" + ",".join(f"{_string(k)}:{_canon(obj[k])}" for k in keys) + "}"
    if isinstance(obj, (list, tuple)):
        return "[" + ",".join(_canon(v) for v in obj) + "]"
    raise TypeError(f"no canonical form for a value of type {type(obj).__name__}")


def canonicalize(obj: Any) -> bytes:
    """The JCS bytes of a JSON value, under CHAP's integer rule."""
    return _canon(obj).encode("utf-8")


def _sha256(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def content_hash(obj: Any) -> str | None:
    """
    The digest CHAP gives a JSON artefact, or None where the value has no
    canonical form, as an artefact holding a decimal number has none.
    """
    if obj is None:
        return None
    try:
        return _sha256(canonicalize(obj))
    except (TypeError, ValueError):
        return None


def entry_record(entry: dict) -> Any:
    """What an entry's chain link hashes: the call, or a refusal's outcome and request."""
    if entry.get("outcome") is not None:
        return {"outcome": entry.get("outcome"), "request": entry.get("request")}
    return entry.get("envelope")


def link_hash(record: Any, prev: str) -> str:
    """The chain link: SHA-256 over the record's canonical bytes and the link before it."""
    return _sha256(canonicalize(record) + prev.encode("utf-8"))
