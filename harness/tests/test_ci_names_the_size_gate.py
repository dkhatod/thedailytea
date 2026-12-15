"""CI must call the size gate, not merely describe it.

Three files drifted over budget while every pull request was green: `verify.yml`'s
"verify-fast, Python half" step spelled out ruff, pyrefly, lint-imports and pytest, and
`scripts/check_sizes.py` — the only whole-tree size gate — had no caller in any workflow.
A gate nothing calls is a promise, not a check, which is the same lesson as a docstring
naming a mechanism nobody ran. So the workflow is parsed here rather than trusted, and the
command is pinned to the whole-tree form `make check-sizes` runs: `--changed` in CI would be
a different gate answering about a diff, not about the tree.
"""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
VERIFY = ROOT / ".github" / "workflows" / "verify.yml"
#: `make check-sizes`'s own command, verbatim. A paraphrase here would let the workflow call
#: something else — or the same script with a flag that weakens it — and still pass.
GATE_COMMAND = "uv run python scripts/check_sizes.py"
#: Steps are named for humans and renamed; the id is what the workflow's gate reads.
FAST_STEP_ID = "backend-fast"


def _executed(step: dict[str, object]) -> list[str]:
    """The step's `run` lines that are commands: a commented-out gate is not a caller."""
    body = step.get("run") or ""
    if not isinstance(body, str):
        return []
    return [
        line.strip()
        for line in body.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


def test_the_backend_ci_step_runs_the_whole_tree_size_gate() -> None:
    workflow = yaml.safe_load(VERIFY.read_text(encoding="utf-8"))
    steps = workflow["jobs"]["backend"]["steps"]
    measured = [step for step in steps if step.get("id") == FAST_STEP_ID]
    assert measured, f"no step with id {FAST_STEP_ID!r}: the size gate's caller is unfindable"
    commands = [command for step in measured for command in _executed(step)]
    assert GATE_COMMAND in commands, (
        f"verify.yml's {FAST_STEP_ID} step never runs {GATE_COMMAND!r}, so the whole-tree "
        f"size gate has no CI caller and a file can drift over budget on a green PR. "
        f"It runs: {commands}"
    )
