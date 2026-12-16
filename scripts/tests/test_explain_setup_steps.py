"""A `SETUP` step must be non-blocking: the census reads `run:` text, not the step's shape.

Drop `continue-on-error` from "Worth report" and `test_explain.py` stays green; this reds.
Only a declared prerequisite (its failure means the runner was not built, not a judgement)
may block.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))
import explain  # noqa: E402  # pyrefly: ignore[missing-import]

# Preparation and observed-rc verdict steps may block; nothing that reports may.
PREREQUISITE = re.compile(
    r"\buv sync\b|\bnpm ci\b|npx playwright install|CREATE DATABASE|scripts/migrate\.py"
    r"|schemathesis_app|\bmake selftest\b|\bgate_rc=|\brc=|\bgh api\b"
)
RC_WRITE = re.compile(r"\b[A-Z][A-Z0-9_]*_RC\s*=")


def test_every_setup_step_is_non_blocking_or_a_declared_prerequisite() -> None:
    for path in sorted((REPO / ".github" / "workflows").glob("*.yml")):
        text = path.read_text()
        for job, spec in (yaml.safe_load(text).get("jobs") or {}).items():
            for step in spec.get("steps") or []:
                run = str(step.get("run") or "")
                if not run or explain.classify_run(run) != "setup" or PREREQUISITE.search(run):
                    continue
                step_id = step.get("id")
                id_read = bool(
                    step_id
                    and re.search(rf"steps\.{re.escape(step_id)}\.(?:outcome|conclusion)", text)
                )
                step_if = str(step.get("if") or "")
                non_blocking = step.get("continue-on-error") is True or (
                    re.match(r"(?:always|failure)\(\)", step_if) and not id_read
                )
                key = f"{path.stem}/{job}/{step.get('name', '?')}"
                assert non_blocking and not RC_WRITE.search(run), (
                    f"SETUP step {key} can block the job or writes a *_RC: coe="
                    f"{step.get('continue-on-error')!r}, if={step_if!r}, id_read={id_read}"
                )
