"""Shared fixtures for the bundle-cache strictness and hit-validator tests."""

from __future__ import annotations

import json
import sys
from concurrent.futures import Future
from pathlib import Path
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(REPO / "backend"))


import compose_days as compose_days  # noqa: E402
import reel as reel  # noqa: E402
from compose_days import cached_compose as cached_compose  # noqa: E402
from compose_days import write_bundle as write_bundle  # noqa: E402

from app.curated.contracts.block_rows import UNKNOWN_RULE_TONE as UNKNOWN_RULE_TONE  # noqa: E402
from app.curated.flow.placement_errors import FlowError as FlowError  # noqa: E402
from app.curated.styles import load_style as load_style  # noqa: E402

REAL = REPO / "harness-local" / "corpus" / "real"
DAY = "watching-2026-11-28"
NIGHT = REAL / f"{DAY}.json"


def need_corpus() -> None:
    if not NIGHT.is_file():
        pytest.skip(f"the private corpus day is absent ({NIGHT})")


def refused_style():
    from app.curated.contracts.block_language import Block

    house = load_style()
    blocks = dict(house.blocks)
    blocks["cell-title"] = Block.model_validate(
        {"needs": ["title"], "primitives": [{"type": "rule", "tone": "paper"}]}
    )
    return house.model_copy(update={"blocks": blocks})


def codes(bundle: dict[str, Any]) -> set[str]:
    return {
        str(finding.get("code"))
        for finding in bundle.get("findings", [])
        if isinstance(finding, dict)
    } | {
        str(finding.get("code"))
        for frame in bundle.get("frames", [])
        for finding in frame.get("findings", [])
        if isinstance(finding, dict)
    }


def inline_pool(records: list[tuple[tuple[Any, ...], dict[str, Any]]]):
    class InlinePool:
        def __init__(self, max_workers: int) -> None:
            self.max_workers = max_workers

        def __enter__(self) -> InlinePool:
            return self

        def __exit__(self, *args: object) -> bool:
            return False

        def submit(self, function, *args: Any, **kwargs: Any) -> Future:
            records.append((args, kwargs))
            future: Future = Future()
            try:
                future.set_result(function(*args, **kwargs))
            except BaseException as error:
                future.set_exception(error)
            return future

    return InlinePool


def write_state(out: Path, result: dict[str, Any]) -> None:
    state = {
        "schema": "tdt.edition-reel.state.v1",
        "cold_compose_seconds": 0.0,
        "days": {
            DAY: {
                "input_key": result["input_key"],
                "bundle_sha256": result["bundle_sha256"],
                "timings": result.get("timings", {}),
                "pages": result.get("pages", {}),
            }
        },
    }
    (out / "STATE.json").write_text(json.dumps(state))


def write_entry(entry: Path, day: str, bundle: dict[str, Any]) -> Path:
    entry.mkdir(parents=True, exist_ok=True)
    (entry / f"{day}.json").write_text(json.dumps(bundle))
    for frame in bundle["frames"]:
        if frame["plan"] is not None:
            name = frame["frame"]["frame_id"]
            (entry / f"{day}-{name}.json").write_text(json.dumps(frame["plan"]))
    return entry


def cache_options(tmp_path: Path, *, variant: str = "") -> dict[str, Any]:
    measured = tmp_path / "measured"
    measured.mkdir(exist_ok=True)
    return {
        "corpus_dir": REAL,
        "measured_dir": measured,
        "engine_sha": "engine",
        "style_hash": "style",
        "cache_dir": tmp_path / "cache",
        "desks": True,
        "variant": variant,
    }
