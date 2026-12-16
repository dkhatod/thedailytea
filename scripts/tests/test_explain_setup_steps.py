"""A `SETUP` step must be non-blocking: the census reads `run:` text, not the step's shape.

Drop `continue-on-error` from "Worth report" and `test_explain.py` stays green; this reds.
Only a declared prerequisite step (its failure means the runner was not built, not a judgement)
may block, named by its identity (workflow, job, step), never by a token inside its `run:` text.
Every SETUP step, exempt or not, writes no `*_RC` var and carries no `id` read downstream.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))
import explain  # noqa: E402  # pyrefly: ignore[missing-import]

# The SETUP steps that may block: named prerequisites (installs, scratch DB, selftest, lake GC).
# Identity only, so `echo rc=0; uv sync --locked` in a new blocking step is not exempt.
ALLOWED_BLOCKING = frozenset(
    {
        ("audit", "advisories", "npm ci --no-audit --no-fund"),
        ("nightly", "e2e", "Install"),
        ("nightly", "e2e", "Install Chromium and WebKit"),
        ("nightly", "bombadil-sources", "Install"),
        ("nightly", "coverage", "Install"),
        ("nightly", "coverage", "Create disposable test database"),
        ("nightly", "coverage", "Apply migrations to the disposable test database"),
        ("nightly", "coverage", "Install frontend tree (nightly vitest coverage)"),
        ("nightly", "drills", "Install"),
        ("nightly", "schemathesis", "Install"),
        ("nightly", "schemathesis", "Provision scratch database"),
        ("nightly", "schemathesis", "Mint fuzz-user session cookie"),
        ("nightly", "vulture-triage", "Install"),
        ("nightly", "guards", "Install"),
        ("nightly", "guards", "Instrument registry (make selftest)"),
        ("nightly", "deps", "Install"),
        ("nightly", "scripts-tests", "Install"),
        ("nightly", "nightly-lake-gc", "Delete all but the newest three nightly-lake artifacts"),
        ("verify", "backend", "Install"),
        ("verify", "backend", "Create disposable test database"),
        ("verify", "backend", "Apply migrations to the disposable test database"),
        ("verify", "frontend", "Install"),
        ("verify", "frontend", "Install (Python toolchain for the observer)"),
        ("verify", "e2e", "Install"),
        ("verify", "e2e", "Install Chromium"),
        ("verify", "env-matrix", "Install"),
    }
)
RC_WRITE = re.compile(r"\b[A-Z][A-Z0-9_]*_RC\s*=")


def _key(path: Path, job: str, step: dict) -> tuple[str, str, str]:
    """The step's identity: an unnamed step is named by the first line of its `run:`."""
    run = str(step.get("run") or "")
    return (path.stem, job, str(step.get("name") or " ".join(run.splitlines()[0].split())))


def test_every_setup_step_is_non_blocking_or_a_declared_prerequisite() -> None:
    for path in sorted((REPO / ".github" / "workflows").glob("*.yml")):
        text = path.read_text()
        for job, spec in (yaml.safe_load(text).get("jobs") or {}).items():
            for step in spec.get("steps") or []:
                run = str(step.get("run") or "")
                if not run or explain.classify_run(run) != "setup":
                    continue
                key = "/".join(_key(path, job, step))
                step_id = step.get("id")
                id_read = bool(
                    step_id
                    and re.search(rf"steps\.{re.escape(step_id)}\.(?:outcome|conclusion)", text)
                )
                step_if = str(step.get("if") or "")
                non_blocking = step.get("continue-on-error") is True or bool(
                    re.match(r"(?:always|failure)\(\)", step_if)
                )
                # The exemption waives only non_blocking: these two hold on every SETUP step.
                assert not RC_WRITE.search(run), f"SETUP step {key} writes a *_RC var: {run!r}"
                assert not id_read, (
                    f"SETUP step {key} carries id {step_id!r}, read downstream as steps.{step_id}"
                )
                assert non_blocking or _key(path, job, step) in ALLOWED_BLOCKING, (
                    f"SETUP step {key} can block the job and is not a declared prerequisite: "
                    f"coe={step.get('continue-on-error')!r}, if={step_if!r}, id_read={id_read}"
                )
