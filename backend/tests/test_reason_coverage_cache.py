"""The reason census parses each source file once per process, not once per test."""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

import pytest

from tests.test_reason_coverage import _plant, covering_literals, uncovered


def test_repeated_census_calls_parse_no_source_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app, tests = _plant(tmp_path, blaming=False)
    covering_literals(tests)
    uncovered(app, tests)
    parsed: list[int] = []
    real_parse = ast.parse

    def counting_parse(*args: Any, **kwargs: Any) -> ast.AST:
        parsed.append(1)
        return real_parse(*args, **kwargs)

    monkeypatch.setattr(ast, "parse", counting_parse)
    covering_literals(tests)
    assert uncovered(app, tests)
    assert parsed == []
