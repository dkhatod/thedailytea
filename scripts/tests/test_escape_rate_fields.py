"""Escape-rate JSON landings expose base sha, mode, selected count and base-excusal."""

from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
ROOT = SCRIPTS.parent
sys.path[:0] = [str(ROOT), str(SCRIPTS), str(SCRIPTS / "tests"), str(ROOT / "harness" / "bin")]

import escape_rate  # noqa: E402  # pyrefly: ignore[missing-import]
from test_escape_rate import _lake_path, _Seeded  # noqa: E402  # pyrefly: ignore[missing-import]


def test_json_landing_carries_base_mode_selected_and_excusal(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    path = _lake_path(tmp_path, monkeypatch)
    seeded = _Seeded(path)
    try:
        seeded.selection(
            run_id="sel-fields",
            pr="91",
            nodeids=[
                "scripts/tests/test_selected.py::test_selected",
                "scripts/tests/test_selected.py::test_fail",
            ],
        )
        seeded.truth(
            run_id="landing-fields",
            verdict="red",
            results=[
                ("scripts/tests/test_selected.py::test_selected", "passed", None),
                ("scripts/tests/test_selected.py::test_fail", "failed", "sig-f"),
            ],
        )
    finally:
        seeded.close()
    assert escape_rate.main(["--json"]) == 0
    landing = json.loads(capsys.readouterr().out)["landings"][0]
    assert landing["base_sha"] == "b" * 40 and landing["head_sha"] == "a" * 40
    assert landing["mode"] == "coverage" and landing["selected"] == 2
    assert landing["policy"] == "nodeid" and landing["failures_total"] == 1
    assert landing["base_excusal"] == "unknown_no_base_run" and landing["judged"] is True
