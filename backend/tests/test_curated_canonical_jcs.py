"""RFC 8785 byte contract for the dependency-free JCS path."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import MappingProxyType
from typing import Any

import pytest

from app.curated.contracts.canonical import (
    CanonicalizationError,
    _es_number,
    jcs_bytes,
    json_digest,
)

ROOT = Path(__file__).resolve().parents[2]


def _reference_escape(value: str) -> str:
    pieces = ['"']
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


def _reference_jcs(value: object, *, reject_floats: bool = False) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        if isinstance(value, float):
            if reject_floats:
                raise CanonicalizationError("floats are not allowed here")
            if value != value or value in (float("inf"), float("-inf")):
                raise CanonicalizationError("non-finite number")
            return _es_number(value)
        if abs(value) > 2**53 - 1:
            raise CanonicalizationError("integer outside I-JSON safe range")
        return str(value)
    if isinstance(value, str):
        return _reference_escape(value)
    if isinstance(value, Mapping):
        keys = sorted(value, key=lambda key: key.encode("utf-16-be"))
        body = ",".join(
            _reference_escape(key) + ":" + _reference_jcs(value[key], reject_floats=reject_floats)
            for key in keys
        )
        return "{" + body + "}"
    if isinstance(value, Sequence) and not isinstance(value, (bytes, bytearray, str)):
        return (
            "["
            + ",".join(_reference_jcs(item, reject_floats=reject_floats) for item in value)
            + "]"
        )
    raise CanonicalizationError(f"unsupported value type: {type(value).__name__}")


def test_rfc8785_number_vectors() -> None:
    expected: list[tuple[float | int, str]] = [
        (0.0, "0"),
        (-0.0, "0"),
        (1.0, "1"),
        (-1.0, "-1"),
        (1.5, "1.5"),
        (-1.5, "-1.5"),
        (0.000001, "0.000001"),
        (0.0000001, "1e-7"),
        (1e20, "100000000000000000000"),
        (1e21, "1e+21"),
        (1e22, "1e+22"),
        (5e-324, "5e-324"),
        (1.7976931348623157e308, "1.7976931348623157e+308"),
        (9007199254740991, "9007199254740991"),
        (-9007199254740991, "-9007199254740991"),
        (1.2345678901234567, "1.2345678901234567"),
        (100.0, "100"),
    ]
    for value, text in expected:
        assert jcs_bytes(value) == text.encode()


def test_rfc8785_utf16_key_order_includes_supplementary_planes() -> None:
    document = {
        "\u20ac": "Euro Sign",
        "\r": "Carriage Return",
        "\ufb33": "Hebrew Letter Dalet With Dagesh",
        "1": "One",
        "\U0001f600": "Emoji: Grinning Face",
        "\u0080": "Control",
        "\u00f6": "Latin Small Letter O With Diaeresis",
    }
    expected = (
        '{"\\r":"Carriage Return","1":"One","\u0080":"Control",'
        '"\u00f6":"Latin Small Letter O With Diaeresis","\u20ac":"Euro Sign",'
        '"\U0001f600":"Emoji: Grinning Face",'
        '"\ufb33":"Hebrew Letter Dalet With Dagesh"}'
    ).encode()
    assert jcs_bytes(document) == expected
    assert jcs_bytes({"\ufb33": 1, "\U0001f600": 2}) == ('{"\U0001f600":2,"\ufb33":1}'.encode())


def test_string_escaping_and_unsupported_values_match_reference_errors() -> None:
    text = '"\\\b\f\n\r\t\x00\x1f\x7f\u00e9\U0001f600'
    expected = json.dumps(text, ensure_ascii=False).encode()
    assert jcs_bytes(text) == expected
    with pytest.raises(CanonicalizationError, match="lone surrogate in string"):
        jcs_bytes("\ud800")
    with pytest.raises(CanonicalizationError, match="lone surrogate in string"):
        jcs_bytes({"value": "\udfff"})
    with pytest.raises(CanonicalizationError, match="non-finite number"):
        jcs_bytes(float("nan"))
    with pytest.raises(CanonicalizationError, match="non-finite number"):
        jcs_bytes(float("-inf"))
    with pytest.raises(CanonicalizationError, match="floats are not allowed here"):
        jcs_bytes({"a": 1.5}, reject_floats=True)
    with pytest.raises(CanonicalizationError, match="integer outside I-JSON safe range"):
        jcs_bytes(2**53)
    with pytest.raises(CanonicalizationError, match="integer outside I-JSON safe range"):
        jcs_bytes(-(2**53))
    with pytest.raises(CanonicalizationError, match="object keys must be strings"):
        jcs_bytes({1: "x"})
    with pytest.raises(CanonicalizationError, match="object keys must be strings"):
        jcs_bytes({True: "x"})
    with pytest.raises(CanonicalizationError, match="unsupported value type: set"):
        jcs_bytes({1, 2})
    with pytest.raises(CanonicalizationError, match="unsupported value type: bytes"):
        jcs_bytes(b"x")


def test_mapping_and_sequence_protocols_preserve_bytes() -> None:
    document = MappingProxyType(
        {
            "tuple": (1, "two", None, True, False),
            "mapping": MappingProxyType({"b": 2, "a": 1}),
        }
    )
    assert jcs_bytes(document) == b'{"mapping":{"a":1,"b":2},"tuple":[1,"two",null,true,false]}'
    assert json_digest(document) == (
        "sha256:" + hashlib.sha256(jcs_bytes(document)).hexdigest(),
        len(jcs_bytes(document)),
    )


def test_generated_corpus_matches_reference_serializer() -> None:
    keys = ["a", "B", "\u00e9", "\u20ac", "\U0001f600", "\ufb33", "\n", "", "\x00"]
    corpus: Any = {
        "keys": {key: index for index, key in enumerate(keys)},
        "nested": [
            {"z": [1, 2.5, -0.0, 9007199254740991, True, False, None, ""]},
            {"\u00e9": {"\U0001f600": ['text with " and \\ and \t and \x1f']}},
        ],
        "numbers": [0.1, 1e-7, 1e21, 5e-324, 0.000001, -1.5],
        "text": 'line\nbreak\r\ttab "quote" backslash \\ and \u00e9 \U0001f600',
    }
    assert jcs_bytes(corpus) == _reference_jcs(corpus).encode()
    with pytest.raises(CanonicalizationError, match="floats are not allowed here"):
        jcs_bytes(corpus, reject_floats=True)


def test_real_plan_corpus_is_byte_identical() -> None:
    golden = {
        "frontend/src/lib/curated/fixtures/lead.json": (
            41477,
            "73dfe53e454cd6ad63357dff8181ba9a07fb4713b7bcd844c7932fc56794099a",
        ),
        "backend/tests/fixtures/plan_demo.json": (
            586932,
            "60dfaf95a9c4f493442c5e61c6220195782f2a8fa5a265074f65377aedf3e527",
        ),
        "backend/tests/fixtures/plan_artpaper.json": (
            455524,
            "6a40df55aea3d0059e95fca297d513055e7ee78d83473b04bb1e39494545d305",
        ),
    }
    for relative, (size, digest) in golden.items():
        plan = json.loads((ROOT / relative).read_text())
        encoded = jcs_bytes(plan)
        assert len(encoded) == size
        assert hashlib.sha256(encoded).hexdigest() == digest
        assert encoded == _reference_jcs(plan).encode()
