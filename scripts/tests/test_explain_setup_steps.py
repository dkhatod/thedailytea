"""A `SETUP` step must be non-blocking: the census reads `run:` text, not the step's shape.
Only `continue-on-error: true` is non-blocking; `if: always()/failure()` still fails the job.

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

# The SETUP steps that may block: named prerequisites (installs, scratch DB, selftest, lake GC)
# and verdict re-raises/failure logs; identity only, so an inline token is never exempt.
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
        ("nightly", "coverage", "Coverage verdict (observed rc)"),
        ("nightly", "drills", "Install"),
        ("nightly", "drills", "Create disposable test database"),
        ("nightly", "schemathesis", "Install"),
        ("nightly", "schemathesis", "Create disposable test database"),
        ("nightly", "schemathesis", "Provision scratch database"),
        ("nightly", "schemathesis", "Mint fuzz-user session cookie"),
        ("nightly", "schemathesis", "Drop scratch database"),
        ("nightly", "vulture-triage", "Install"),
        ("nightly", "guards", "Install"),
        ("nightly", "guards", "Install ripgrep"),
        ("nightly", "guards", "Instrument registry (make selftest)"),
        ("nightly", "deps", "Install"),
        ("nightly", "scripts-tests", "Install"),
        ("nightly", "nightly-lake-gc", "Delete all but the newest three nightly-lake artifacts"),
        ("verify", "backend", "Install"),
        ("verify", "backend", "Create disposable test database"),
        ("verify", "backend", "Apply migrations to the disposable test database"),
        ("verify", "backend", "Test gate verdict (observed rc)"),
        ("verify", "frontend", "Install"),
        ("verify", "frontend", "Install (Python toolchain for the observer)"),
        ("verify", "frontend", "Test gate verdict (observed rc)"),
        ("verify", "e2e", "Install"),
        ("verify", "e2e", "Install Chromium"),
        ("verify", "env-matrix", "Install"),
        ("verify", "docker-boot", "Stack logs (on failure)"),
    }
)
RC_WRITE = re.compile(r"\b[A-Z][A-Z0-9_]*_RC\s*=")


def _key(path: Path, job: str, step: dict) -> tuple[str, str, str]:
    """The step's identity: an unnamed step is named by the first line of its `run:`."""
    run = str(step.get("run") or "")
    return (path.stem, job, str(step.get("name") or " ".join(run.splitlines()[0].split())))


def test_every_setup_step_is_non_blocking_or_a_declared_prerequisite() -> None:
    matched: list[tuple[str, str, str]] = []
    for path in sorted((REPO / ".github" / "workflows").glob("*.yml")):
        text = path.read_text()
        for job, spec in (yaml.safe_load(text).get("jobs") or {}).items():
            for step in spec.get("steps") or []:
                run = str(step.get("run") or "")
                if not run or explain.classify_run(run) != "setup":
                    continue
                ident = _key(path, job, step)
                key = "/".join(ident)
                step_id = step.get("id")
                id_pat = rf"steps\.{re.escape(f'{step_id}')}\.(?:outcome|conclusion)"
                id_read = bool(step_id and re.search(id_pat, text))
                matched += [ident] if ident in ALLOWED_BLOCKING else []
                # The exemption waives only non_blocking: these two hold on every SETUP step.
                assert not RC_WRITE.search(run), f"SETUP step {key} writes a *_RC var: {run!r}"
                assert not id_read, f"SETUP step {key} carries id {step_id!r}, read downstream"
                non_blocking = step.get("continue-on-error") is True
                assert non_blocking or ident in ALLOWED_BLOCKING, f"{key} blocks: {step!r}"
    assert len(matched) == len(set(matched)) == len(ALLOWED_BLOCKING), sorted(matched)
