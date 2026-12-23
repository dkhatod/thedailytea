"""The nightly lake chain, its GC, and the warn-only window-3 error budget.

Split from `test_verification_workflow.py` when that file grew past its 973-line budget (the
nightly lake upload guard pinning both paths). Same subject: what nightly.yml uploads next
night, what it deletes, and what the coverage job's warn-only error-budget step says -- all read
out of the committed workflow, never executed.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# pyrefly: ignore[missing-import] - a sibling test module, resolved by pytest's package import
from harness.tests.test_verification_workflow import _nightly_job, _step_block  # noqa: E402


def test_nightly_coverage_accumulates_the_lake_across_runs() -> None:
    # The lake chain: tonight's lake is uploaded alone as evidence first
    # (14d, unchanged), then merged into the previous run's accumulated
    # lake and re-uploaded as a separate nightly-lake artifact (90d --
    # the prune horizon prune_lake itself uses). Accumulation is
    # fail-soft like the ingest above it: every step is always() +
    # continue-on-error, so a broken chain degrades the history, never
    # the verdict.
    section = _nightly_job("coverage")
    # Serialized per ref: two accumulators must never merge from the same
    # previous lake in parallel (job-level concurrency overrides the
    # workflow-level cancel-in-progress for this job only).
    assert "concurrency:" in section
    assert "group: nightly-lake-${{ github.event.inputs.ref || github.ref_name }}" in section
    assert "cancel-in-progress: false" in section
    # Job permissions: actions:read to find/download the previous lake.
    # contents:read rides along because listing any scope nils the rest,
    # and checkout still needs it.
    assert "actions: read" in section
    assert "contents: read" in section
    assert "actions: write" not in section
    # The six accumulation steps, in order, after the evidence upload
    # (which must package tonight's lake before the stage step moves it)
    # and before the verdict, which stays the last step.
    names = (
        "Upload visibility evidence",
        "Find previous nightly lake",
        "Download previous nightly lake",
        "Stage tonight nightly lake",
        "Merge previous lake with tonight",
        "Prune accumulated nightly lake",
        "Upload accumulated nightly lake",
        "Coverage verdict (observed rc)",
    )
    positions = [section.index(f"- name: {name}") for name in names]
    assert positions == sorted(positions)
    for name in names[1:-1]:
        step = _step_block(section, name)
        assert "if: always()" in step, name
        assert "continue-on-error: true" in step, name
    # Discovery: newest completed run on this branch (current run
    # excluded) holding a non-expired nightly-lake-* artifact.
    discover = _step_block(section, "Find previous nightly lake")
    assert "actions/workflows/nightly.yml/runs?status=completed&per_page=10" in discover
    assert "select(.id != $current_id)" in discover
    assert "select(.display_title == $branch)" in discover
    assert 'startswith("nightly-lake-")' in discover
    assert "expired == false" in discover
    assert "PREV_RUN_ID=" in discover and '>> "$GITHUB_ENV"' in discover
    assert "PREV_ARTIFACT_NAME=" in discover
    assert "::notice" in discover
    # Download via the gh CLI (no new action pin to review); the find
    # step's env contract is the only coupling between the two steps.
    download = _step_block(section, "Download previous nightly lake")
    assert 'gh run download "$PREV_RUN_ID"' in download
    assert '--repo "$REPO"' in download
    assert '-n "$PREV_ARTIFACT_NAME"' in download
    assert "-D prev-lake" in download
    assert "GH_TOKEN" in download
    assert "actions/download-artifact" not in (ROOT / ".github/workflows/nightly.yml").read_text()
    # Stage tonight out of the cache so the previous lake can be
    # restored to the canonical path merge_lake_file targets.
    stage = _step_block(section, "Stage tonight nightly lake")
    assert "mv .cache/tdt-visibility/visibility.duckdb tonight-lake.duckdb" in stage
    # Merge: restore prev, fold tonight in; any failure (or no prev)
    # makes tonight the fresh chain head instead of failing the job.
    merge = _step_block(section, "Merge previous lake with tonight")
    assert "cp prev-lake/visibility.duckdb .cache/tdt-visibility/visibility.duckdb" in merge
    assert "uv run python tools/observe ingest --from tonight-lake.duckdb" in merge
    assert merge.count("cp tonight-lake.duckdb .cache/tdt-visibility/visibility.duckdb") == 2
    assert "::warning" in merge
    # The --from merge path does not prune (see cli.py), so the
    # accumulated lake gets an explicit prune + checkpoint, reporting
    # both the surviving and pruned run counts.
    prune = _step_block(section, "Prune accumulated nightly lake")
    assert "from tools.test_visibility.lake import connect, prune_lake" in prune
    assert "prune_lake(conn)" in prune
    assert "CHECKPOINT" in prune
    assert "pruned=" in prune
    # The accumulated upload is its own artifact: same pin discipline,
    # 90-day retention, the lake and the memory row it was written beside
    # (03e6e9ff2 primed the row so a cold runner reads it next to its coverage).
    upload = _step_block(section, "Upload accumulated nightly lake")
    assert "actions/upload-artifact@" in upload
    assert "name: nightly-lake-${{ github.run_id }}-${{ github.run_attempt }}" in upload
    carried = [
        line.strip()
        for line in upload.split("path: |", 1)[1].split("if-no-files-found", 1)[0].splitlines()
        if line.strip()
    ]
    assert carried == [
        ".cache/tdt-visibility/visibility.duckdb",
        ".cache/tdt-visibility/memory.jsonl",
    ], carried
    assert "retention-days: 90" in upload
    for ref in re.findall(r"uses:\s*\S+@(\S+)", section):
        assert re.fullmatch(r"[0-9a-f]{40}", ref), ref


def test_nightly_lake_accumulation_cannot_leak_into_coverage_gate() -> None:
    # The verdict reads only the recorded test rc. Accumulation must not
    # write it (or any *_RC), and the gate block's executable lines stay
    # exactly the observed-rc shape the job landed with.
    section = _nightly_job("coverage")
    gate = _step_block(section, "Coverage verdict (observed rc)")
    executable = "\n".join(line for line in gate.splitlines() if not line.lstrip().startswith("#"))
    assert 'rc="${NIGHTLY_COVERAGE_RC:-0}"' in executable
    assert 'exit "$rc"' in executable
    assert "PREV_" not in executable
    assert "tonight" not in executable
    assert "lake" not in executable.lower()
    # Exactly two mentions in the whole job: the capture that writes the
    # var and the gate that reads it. A third would be a leak path.
    assert section.count("NIGHTLY_COVERAGE_RC") == 2


def test_nightly_lake_gc_job_keeps_only_the_newest_three_artifacts() -> None:
    # Retention bounds the chain (90d), but the GC is the rollback
    # guarantee: every Monday (scheduled runs only) it deletes every
    # nightly-lake artifact except the newest three, so a corrupted
    # chain head still has two known-good predecessors. The write
    # permission is scoped to this job alone -- the accumulation job
    # above can read/download but never delete its own history.
    text = (ROOT / ".github/workflows/nightly.yml").read_text()
    section = _nightly_job("nightly-lake-gc")
    assert "if: github.event_name == 'schedule'" in section
    assert "actions: write" in section
    assert text.count("actions: write") == 1
    # Monday gate inside the step (in addition to the schedule guard):
    # ISO weekday 1, in UTC.
    assert "date -u +%u" in section
    assert '!= "1"' in section
    # No checkout: explicit repo paths only, gh CLI does the rest.
    assert "actions/checkout" not in section
    assert "GH_TOKEN" in section
    assert "actions/artifacts?per_page=100" in section
    assert 'startswith("nightly-lake-")' in section
    assert "expired == false" in section
    assert "sort_by(.created_at)" in section
    assert "reverse" in section
    assert ".[3:]" in section
    assert 'gh api -X DELETE "repos/$REPO/actions/artifacts/$artifact_id"' in section


def test_nightly_coverage_reports_error_budget_at_window_3_warn_only() -> None:
    # Warn-only phase 1 over the accumulated persistent lake: window 3
    # evaluates flake/failure from night 3 (budget.py needs >=3 complete
    # runs in-window), where verify.yml's W20 needs 20 (21 for drift).
    # Plain report, deliberately NOT --strict: --strict exits 1 on ANY
    # BREACH incl. duration drift, which is do-not-gate until a
    # matched-nodeid p95 replaces the pooled metric -- so a strict rc
    # would mix drift noise into the flake/failure signal. The table
    # (BREACH rows included) still prints; the step stays warn-only via
    # continue-on-error, like every accumulation step around it.
    section = _nightly_job("coverage")
    step = _step_block(section, "Error budget at window 3 (warn-only)")
    assert ("run: uv run python tools/observe report error-budget --runs-window 3") in step
    assert "--strict" not in step
    assert "--runs-window 20" not in step
    assert "if: always()" in step
    assert "continue-on-error: true" in step
    assert section.count("report error-budget") == 1
    # Placement: after tonight's evidence upload and the whole
    # accumulation chain (the lake it reads is tonight's merged lake),
    # and before the verdict, which stays the last step.
    names = (
        "Upload visibility evidence",
        "Upload accumulated nightly lake",
        "Error budget at window 3 (warn-only)",
        "Coverage verdict (observed rc)",
    )
    positions = [section.index(f"- name: {name}") for name in names]
    assert positions == sorted(positions)
    # The rationale travels with the step (pinned so it cannot rot
    # silently): graduation criteria, window rationale, the plain
    # choice, and the verify.yml W20 follow-up. Prose lives in the
    # comments before the step, i.e. in this job section.
    assert ">=12 evaluated W3 windows" in section
    assert "no unexplained breaches" in section
    assert "matched-nodeid" in section
    assert "night 3" in section
    assert "until the lake persists there" in section
    assert "plain" in section.lower()


def test_nightly_error_budget_cannot_leak_into_coverage_gate() -> None:
    # The verdict reads only the recorded coverage rc. The budget step
    # writes no *_RC and the gate block carries no budget reference at
    # all -- a reference there would let shadow budget data fail (or
    # pass) a job it must never influence.
    section = _nightly_job("coverage")
    gate = _step_block(section, "Coverage verdict (observed rc)")
    assert "error-budget" not in gate
    assert "budget" not in gate.lower()
    assert "--runs-window" not in gate
    executable = "\n".join(line for line in gate.splitlines() if not line.lstrip().startswith("#"))
    assert 'rc="${NIGHTLY_COVERAGE_RC:-0}"' in executable
    assert 'exit "$rc"' in executable
