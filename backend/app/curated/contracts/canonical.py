"""RFC 8785 JSON Canonicalization Scheme and digest helpers for curated contracts.

Moved from `app.services.jcs` so pure curated contracts can digest through one shared
implementation without importing the services layer. `app.services.jcs` and
`app.services.artifact_contract` re-export these names for existing callers.
"""

from __future__ import annotations

import hashlib
import math
from collections.abc import Mapping, Sequence


class CanonicalizationError(ValueError):
    """A value outside the I-JSON subset this contract can serialize."""


SAFE_INTEGER = 2**53 - 1


def sha256_digest(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def jcs_bytes(value: object, *, reject_floats: bool = False) -> bytes:
    """Canonical RFC 8785 bytes for a JSON value."""
    pieces: list[str] = []
    _serialize(value, reject_floats=reject_floats, out=pieces)
    return "".join(pieces).encode("utf-8")


def json_digest(value: object) -> tuple[str, int]:
    encoded = jcs_bytes(value)
    return sha256_digest(encoded), len(encoded)


def _escape_string(value: str) -> str:
    pieces: list[str] = ['"']
    for character in value:
        codepoint = ord(character)
        if character == '"':
            pieces.append('\\"')
        elif character == "\\":
            pieces.append("\\\\")
        elif character == "\b":
            pieces.append("\\b")
        elif character == "\f":
            pieces.append("\\f")
        elif character == "\n":
            pieces.append("\\n")
        elif character == "\r":
            pieces.append("\\r")
        elif character == "\t":
            pieces.append("\\t")
        elif codepoint < 0x20:
            pieces.append(f"\\u{codepoint:04x}")
        elif 0xD800 <= codepoint <= 0xDFFF:
            raise CanonicalizationError("lone surrogate in string")
        else:
            pieces.append(character)
    pieces.append('"')
    return "".join(pieces)


def _es_number(value: float) -> str:
    if value == 0:
        return "0"
    sign = "-" if value < 0 else ""
    text = repr(abs(value)).lower()
    if "e" in text:
        mantissa, exponent_text = text.split("e")
        exponent = int(exponent_text)
    else:
        mantissa, exponent = text, 0
    if "." in mantissa:
        whole, fraction = mantissa.split(".")
        digits = whole + fraction
        point = len(whole) + exponent
    else:
        digits = mantissa
        point = len(mantissa) + exponent
    start = 0
    while start < len(digits) and digits[start] == "0":
        start += 1
    digits = digits[start:]
    point -= start
    digits = digits.rstrip("0")
    if not digits:
        return "0"
    count = len(digits)
    if count <= point <= 21:
        return sign + digits + "0" * (point - count)
    if 0 < point <= 21:
        return sign + digits[:point] + "." + digits[point:]
    if -6 < point <= 0:
        return sign + "0." + "0" * (-point) + digits
    exponent_value = point - 1
    exponent_out = f"+{exponent_value}" if exponent_value >= 0 else str(exponent_value)
    if count == 1:
        return f"{sign}{digits}e{exponent_out}"
    return f"{sign}{digits[0]}.{digits[1:]}e{exponent_out}"


def _number(value: int | float, *, reject_floats: bool) -> str:
    if isinstance(value, float):
        if reject_floats:
            raise CanonicalizationError("floats are not allowed here")
        if not math.isfinite(value):
            raise CanonicalizationError("non-finite number")
        return _es_number(value)
    if abs(value) > SAFE_INTEGER:
        raise CanonicalizationError("integer outside I-JSON safe range")
    return str(value)


def _serialize(value: object, *, reject_floats: bool, out: list[str]) -> None:
    if value is None:
        out.append("null")
        return
    if isinstance(value, bool):
        out.append("true" if value else "false")
        return
    if isinstance(value, (int, float)):
        out.append(_number(value, reject_floats=reject_floats))
        return
    if isinstance(value, str):
        out.append(_escape_string(value))
        return
    if isinstance(value, Mapping):
        if not all(isinstance(key, str) for key in value):
            raise CanonicalizationError("object keys must be strings")
        keys = sorted(value, key=lambda key: key.encode("utf-16-be"))
        out.append("{")
        for index, key in enumerate(keys):
            if index:
                out.append(",")
            out.append(_escape_string(key))
            out.append(":")
            _serialize(value[key], reject_floats=reject_floats, out=out)
        out.append("}")
        return
    if isinstance(value, Sequence) and not isinstance(value, (bytes, bytearray, str)):
        out.append("[")
        for index, item in enumerate(value):
            if index:
                out.append(",")
            _serialize(item, reject_floats=reject_floats, out=out)
        out.append("]")
        return
    raise CanonicalizationError(f"unsupported value type: {type(value).__name__}")
