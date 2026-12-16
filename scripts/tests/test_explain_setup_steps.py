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
import explain_setup_prerequisites  # noqa: E402  # pyrefly: ignore[missing-import]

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
                matched += [ident] if ident in explain_setup_prerequisites.ALLOWED_BLOCKING else []
                # The exemption waives only non_blocking: these two hold on every SETUP step.
                assert not RC_WRITE.search(run), f"SETUP step {key} writes a *_RC var: {run!r}"
                assert not id_read, f"SETUP step {key} carries id {step_id!r}, read downstream"
                non_blocking = step.get("continue-on-error") is True
                assert non_blocking or ident in explain_setup_prerequisites.ALLOWED_BLOCKING, (
                    f"{key} blocks: {step!r}"
                )
    assert len(matched) == len(set(matched)) == len(explain_setup_prerequisites.ALLOWED_BLOCKING), (
        sorted(matched)
    )
