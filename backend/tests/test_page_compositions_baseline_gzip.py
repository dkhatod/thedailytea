"""The tracked page-composition baseline is deterministic gzip."""

from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Any

import pytest

from tests import page_compositions_baseline as baseline


def _prim(text: str) -> dict[str, Any]:
    return {"type": "text", "lines": [{"text": text}]}


def test_the_default_baseline_is_deterministic_gzip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert baseline.BASELINE.name == "page_compositions_baseline.json.gz"
    path = tmp_path / "baseline.json.gz"
    path.write_bytes(
        gzip.compress(json.dumps({"kept-night": {"news#1": [_prim("kept")]}}).encode(), mtime=0)
    )
    monkeypatch.setattr(baseline, "night_plan", lambda name: name)
    monkeypatch.setattr(baseline, "pinned_pages", lambda plan: {"news#1": [_prim(plan)]})

    baseline.write(names=(baseline.NIGHTS[0],), baseline=path)
    first = path.read_bytes()
    baseline.write(names=(baseline.NIGHTS[0],), baseline=path)
    second = path.read_bytes()

    payload = json.loads(gzip.decompress(first))
    assert payload["kept-night"] == {"news#1": [_prim("kept")]}
    assert payload[baseline.NIGHTS[0]] == {"news#1": [_prim(baseline.NIGHTS[0])]}
    assert first == second
