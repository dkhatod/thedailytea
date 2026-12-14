"""The static and doc checks a PR could be green without: one job, one owner each.

A blind review (`evidence/blind-workflow/REVIEW.md` §5) read the workflows against the
Makefile's targets and found that `ruff format --check`, `vulture` at 100%, `check_sizes`,
`harness scrub`, `check_doc_citations` and `scripts/tests` ran in no workflow at all, so a
pull request could be fully green while `make verify-static` and `make verify-docs` were red
on the same commit. The `static` job in `verify.yml` is the fix; this is the test that stops
it drifting back. It parses the workflow as data -- the same file read as structure, not as
prose -- so a deleted step, a renamed step, a step that stops running its check, or a second
copy of a check fails in the same commit that breaks it.

Deliberately not in that job, each with its reason in the job's own comment: `scripts/tests`
(red at 1084f1eaa -- `test_report.py`'s committed page records a static-delta value the tool
no longer prints), `scripts/edition_reel/tests` (`test_page_shots.py`'s render does not
finish within 25 s on a dev machine), and `make verdict` (it reads the visibility lake at
this sha, which a PR runner does not have: exit 2 UNKNOWN by design, ADR-0194).
"""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]

# (the step's name, the command that proves *this* check runs). The command, never the
# target's name: `make verify-static` also runs, and the whole defect was a job that looked
# like it ran the gate and did not. `--min-confidence 100` is the gate; nightly's @60
# set-diff shares the command name and is the triage ratchet, a different check.
STATIC_STEPS = (
    # cheapest first: the order is the fail-fast budget, not a preference
    ("Python formatter drift (ruff format --check)", "ruff format --check ."),
    (
        "Dead code at 100% confidence (vulture)",
        "vulture backend/app backend/vulture_whitelist.py --min-confidence 100",
    ),
    ("File size budgets (check_sizes)", "python scripts/check_sizes.py"),
    ("PII scrub (harness scrub)", "harness/bin/harness.py scrub"),
    ("Doc citations resolve (check_doc_citations)", "python scripts/check_doc_citations.py"),
)


def _jobs() -> dict:
    return yaml.safe_load((ROOT / ".github/workflows/verify.yml").read_text())["jobs"]


def test_each_check_no_workflow_ran_is_one_named_step_of_the_static_job() -> None:
    static = _jobs()["static"]
    steps = static["steps"]
    for name, command in STATIC_STEPS:
        matching = [s for s in steps if s.get("name") == name]
        assert len(matching) == 1, name
        assert command in matching[0].get("run", ""), name
        # One owner for the check: `[s for s in steps if command in s.get("run", "")]`
        # catches a second copy under another name, which is the drift being closed.
        assert [s.get("name") for s in steps if command in s.get("run", "")] == [name], name


def test_the_static_job_is_ordered_cheapest_first_and_has_no_dependencies() -> None:
    static = _jobs()["static"]
    names = [s.get("name") for s in static["steps"]]
    positions = [names.index(name) for name, _ in STATIC_STEPS]
    assert positions == sorted(positions)
    # No Postgres service and no Node: every check reads the tree. A service here would be
    # a promise nobody keeps, and the one check that wanted a database (the lake, for
    # `make verdict`) is named as out in the job comment instead of wired and red.
    assert "services" not in static
    # The ceiling is part of the contract: 5 minutes against 4 s of measured work.
    assert static["timeout-minutes"] == 5


def test_no_other_workflow_runs_a_check_without_enforcing_it() -> None:
    # Nightly's vulture is the @60 triage ratchet against a baseline file, and it is the one
    # place a check may exist outside this job: it judges new findings, not the gate. Anything
    # else appearing in a workflow must be the enforced step above, not a comment that says so.
    nightly = yaml.safe_load((ROOT / ".github/workflows/nightly.yml").read_text())
    runs = [
        step.get("run", "")
        for job in nightly["jobs"].values()
        for step in job.get("steps") or []
        if isinstance(step, dict)
    ]
    assert not [r for r in runs if "ruff format --check" in r]
    assert not [r for r in runs if "check_sizes.py" in r]
    assert [r for r in runs if "--min-confidence 60" in r], "nightly's triage ratchet is gone"
    assert not [r for r in runs if "--min-confidence 100" in r]


# Deliberate red, proved then reverted: see the revert commit for the run id.
DELIBERATE_RED = {  "probe": 1 }
