"""Exercise the real Make/npm verification graph with harmless command stubs."""

import json
import os
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("fail", ["", "pytest-slow", "test"])
def test_full_graph_runs_suites_once_and_stops_on_failure(tmp_path: Path, fail: str) -> None:
    log = tmp_path / "calls"
    stub = tmp_path / "uv"
    stub.write_text("""#!/bin/sh
case "$*" in
  *pytest*'not slow'*) phase=pytest-fast ;;
  *pytest*' -m slow'*) phase=pytest-slow ;;
  *) phase=other ;;
esac
echo "$phase" >> "$CALLS"
[ "$phase" != "$FAIL" ]
""")
    stub.chmod(0o755)
    npm = tmp_path / "npm"
    npm.write_text("""#!/bin/sh
case "$*" in
  'run check') phase=check ;;
  'run test') phase=test ;;
  *) phase=unexpected ;;
esac
echo "$phase" >> "$CALLS"
[ "$phase" != "$FAIL" ]
""")
    npm.chmod(0o755)
    env = os.environ | {"PATH": f"{tmp_path}:{os.environ['PATH']}", "CALLS": str(log), "FAIL": fail}
    result = subprocess.run(
        ["make", "verify-full"], cwd=ROOT, env=env, capture_output=True, text=True
    )
    calls = log.read_text().splitlines()
    assert calls.count("pytest-fast") == 1
    assert calls.count("pytest-slow") == 1
    if fail == "pytest-slow":
        assert result.returncode != 0 and "test" not in calls
    else:
        assert calls.count("test") == 1
        assert (result.returncode == 0) == (not fail)


def test_frontend_scripts_run_each_suite_once_without_install() -> None:
    scripts = json.loads((ROOT / "frontend/package.json").read_text())["scripts"]
    assert scripts["test"] == "npm run test:unit -- --run && npm run test:e2e"
    assert scripts["test:e2e"] == "playwright test"
    assert scripts["test:e2e:smoke"] == "playwright test --grep @smoke"
    assert "playwright install" in scripts["test:e2e:install"]


def _run_commands(workflow: Path) -> list[str]:
    """The single-line `run:` commands of a workflow (a `run: |` block reads `|`)."""
    return [
        line.split("run:", 1)[1].strip()
        for line in workflow.read_text().splitlines()
        if line.strip().startswith("run:")
    ]


def test_push_runs_the_smoke_subset_and_the_nightly_runs_the_rest() -> None:
    # ADR-0034: `make verify-full` is the proof for a change. CI's job is an
    # early signal on a push and a second environment at night, so neither
    # workflow may run the other's selection — two selectors is one definition
    # too many, and `test:e2e:smoke` contains `test:e2e` as a prefix.
    verify = ROOT / ".github/workflows/verify.yml"
    assert "npm run test:e2e:smoke" in _run_commands(verify)
    assert "npm run test:e2e\n" not in verify.read_text()

    nightly = ROOT / ".github/workflows/nightly.yml"
    assert "npm run test:e2e" in _run_commands(nightly)
    assert "npm run test:e2e:smoke" not in _run_commands(nightly)
    assert "cron:" in nightly.read_text()
    assert "workflow_dispatch:" in nightly.read_text()


def test_explicit_browser_setup_calls_install(tmp_path: Path) -> None:
    npm = tmp_path / "npm"
    npm.write_text('#!/bin/sh\necho "$*" > "$CALLS"\n')
    npm.chmod(0o755)
    log = tmp_path / "calls"
    result = subprocess.run(
        ["make", "setup-browsers"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        env=os.environ | {"PATH": f"{tmp_path}:{os.environ['PATH']}", "CALLS": str(log)},
    )
    assert result.returncode == 0
    assert log.read_text().strip() == "run test:e2e:install"


def _nightly_job(job: str) -> str:
    """One job's section of nightly.yml: its header to the next job (or EOF)."""
    text = (ROOT / ".github/workflows/nightly.yml").read_text()
    match = re.search(rf"^  {job}:\n.*?^(?=  [\w-]+:\n|\Z)", text, re.M | re.S)
    assert match, job
    return match.group(0)


def test_nightly_coverage_job_runs_backend_tests_observed() -> None:
    # Per-test coverage is nightly-only and opt-in: the env flag must ride the
    # observed run, and the selection is the fast backend suite (the lane
    # nightly did not run at all before -- e2e is the browser layer's).
    section = _nightly_job("coverage")
    assert "TDT_COVERAGE_NIGHTLY=1" in section
    assert "observe run nightly-coverage" in section
    assert "uv run pytest backend/tests -q" in section
    assert '-m "not slow" -n auto --dist loadfile -p no:randomly' in section
    assert "uv sync --locked" in section
    # Verify.yml's backend Postgres shape, not a bare runner: DB-backed fast
    # tests skip without TEST_DATABASE_URL, and their lines would then read
    # as uncovered in the lake this job exists to fill.
    assert "image: postgres:17" in section
    assert "TEST_DATABASE_URL" in section
    # Deferred verdict, as in verify.yml: the observed rc is captured so the
    # artifact upload still runs, and the final gate fails with it.
    assert "NIGHTLY_COVERAGE_RC" in section


def test_nightly_coverage_uploads_narrowed_visibility_artifact() -> None:
    # Same narrowed paths verify.yml uploads (per-run evidence + the lake),
    # never the whole runs/ tree or the native event store (size/privacy).
    section = _nightly_job("coverage")
    assert "actions/upload-artifact@" in section
    for name in ("events.jsonl", "manifest.json", "snapshot.json", "summary.json"):
        assert f".cache/tdt-visibility/runs/*/{name}" in section
    assert ".cache/tdt-visibility/visibility.duckdb" in section
    assert "native/" not in section
    assert "runs/**" not in (ROOT / ".github/workflows/nightly.yml").read_text()
    assert "retention-days: 14" in section
    assert "if: always()" in section


def test_nightly_drills_job_runs_full_drills_against_postgres() -> None:
    # D4 (drifted DB) is the drill that needs a reachable Postgres, so the
    # job carries verify.yml's service instead of splitting D4 away: a
    # nightly that quietly skips the DB-drift proof proves less than it says.
    section = _nightly_job("drills")
    assert "run: make drills" in section
    assert "image: postgres:17" in section
    assert "pg_isready -U dailytea" in section
    assert "TEST_DATABASE_URL" in section
    # A machine-bound checkout path means the drills only run on one laptop; pinned absent on
    # both sides, and generically: no `/Users/...` or `/home/...` path, so no spelling slips by.
    home_path = re.compile(r"/(?:Users|home)/[A-Za-z0-9_.-]+/")
    assert not home_path.search(section), home_path.search(section)
    drills_script = (ROOT / "scripts" / "run_drills.py").read_text()
    assert not home_path.search(drills_script), home_path.search(drills_script)


def test_nightly_actions_are_pinned_to_full_shas() -> None:
    # Zizmor discipline, copied from verify.yml: every action (including the
    # new jobs') is pinned to the full commit SHA, never a moving tag.
    text = (ROOT / ".github/workflows/nightly.yml").read_text()
    uses = re.findall(r"uses:\s*\S+@(\S+)", text)
    assert uses
    for ref in uses:
        assert re.fullmatch(r"[0-9a-f]{40}", ref), ref


def test_nightly_e2e_and_verify_shapes_survive_new_jobs() -> None:
    # Diff scope: the new jobs parallel the existing lanes, never rewire them.
    e2e = _nightly_job("e2e")
    assert "npm run test:e2e" in e2e
    assert "test:e2e:smoke" not in e2e
    assert "playwright install --with-deps chromium webkit" in e2e
    verify = (ROOT / ".github/workflows/verify.yml").read_text()
    assert "observe run ci-backend" in verify
    assert "npm run test:e2e:smoke" in verify
    assert "make test-env-stripped" in verify


def _verify_job(job: str) -> str:
    """One job's section of verify.yml: its header to the next job (or EOF)."""
    text = (ROOT / ".github/workflows/verify.yml").read_text()
    match = re.search(rf"^  {job}:\n.*?^(?=  [\w-]+:\n|\Z)", text, re.M | re.S)
    assert match, job
    return match.group(0)


def _step_block(section: str, name: str) -> str:
    """One named step of a job section, up to the next step (or section end)."""
    match = re.search(
        rf"^      - name: {re.escape(name)}\n.*?^(?=      - (?:name|uses):|\Z)",
        section,
        re.M | re.S,
    )
    assert match, name
    return match.group(0)


def test_backend_records_selector_shadow_selection_after_ingest() -> None:
    # Shadow measurement only: the selector records what it *would* run
    # (selection_runs in the uploaded lake) beside the full suite the job
    # already ran. It never skips a test and must never gate -- so the step
    # is PR-only (no base to diff on push), continue-on-error like the
    # error-budget warn step, and writes no CI_BACKEND_*_RC env vars.
    section = _verify_job("backend")
    verify = (ROOT / ".github/workflows/verify.yml").read_text()
    assert verify.count("observe affected") == 1
    assert "observe affected" in section
    step = _step_block(section, "Record selector shadow selection")
    assert (
        "run: uv run python harness/bin/observe affected "
        "--base ${{ github.event.pull_request.base.sha }} "
        "--record --pr ${{ github.event.number }}"
    ) in step
    assert "if: always() && github.event_name == 'pull_request'" in step
    assert "continue-on-error: true" in step
    # Executable lines only: the block capture also spans the next step's
    # leading comments (the error-budget rationale mentions $GITHUB_ENV
    # in prose), and comments cannot write env vars or fail a gate.
    executable = "\n".join(line for line in step.splitlines() if not line.lstrip().startswith("#"))
    assert "GITHUB_ENV" not in executable
    assert "CI_BACKEND" not in executable
    # Placement: after the explicit ingest (fresh lake to read, and the
    # record lands in visibility.duckdb before the upload artifact step
    # packages it) and before that upload.
    ingest_at = section.index("- name: Ingest visibility lake")
    selector_at = section.index("- name: Record selector shadow selection")
    upload_at = section.index("- name: Upload visibility evidence")
    assert ingest_at < selector_at < upload_at
    # The rationale travels with the step: shadow-only, and the uploaded
    # selection_runs are the dataset for the enforcement decision.
    assert "shadow-only measurement" in section
    assert "selection_runs" in section


def test_selector_shadow_step_cannot_leak_into_backend_gate() -> None:
    # The final gate reads only the recorded test/observer rcs. A selector
    # reference there would let shadow data fail (or pass) a job it must
    # never influence -- the error-budget warn-step pattern, pinned.
    section = _verify_job("backend")
    gate = _step_block(section, "Test gate verdict (observed rc)")
    executable = "\n".join(line for line in gate.splitlines() if not line.lstrip().startswith("#"))
    assert "affected" not in executable
    assert "selector" not in executable
    assert "selection" not in executable
    assert "CI_BACKEND_FAST_RC" in executable
    assert "CI_BACKEND_SLOW_RC" in executable


def test_backend_checkout_fetches_full_history_for_selector_diff() -> None:
    # The selector diffs base..head; the backend checkout already fetches
    # full history (fetch-depth: 0) for the seam gate's explicit base, so
    # the shadow step reuses it instead of paying for a second fetch.
    # Other jobs keep their defaults -- pinned by the selector step living
    # only in this job's section (asserted above).
    section = _verify_job("backend")
    checkout = re.search(
        r"^      - uses: actions/checkout@\S+[^\n]*\n.*?^(?=      - (?:name|uses):)",
        section,
        re.M | re.S,
    )
    assert checkout, "backend checkout step"
    assert "fetch-depth: 0" in checkout.group(0)


def test_nightly_schemathesis_job_fuzzes_the_curated_operations() -> None:
    # The contract fuzz is its own nightly job (parallel, never a gate on
    # another lane): scratch DB, separate-process cookie mint, then the
    # curated four operations against the committed spec + baseline.
    section = _nightly_job("schemathesis")
    assert "timeout-minutes: 10" in section
    # Verify.yml's Postgres shape, as in coverage/drills: the fixture
    # provisions its scratch database from TEST_DATABASE_URL's server.
    assert "image: postgres:17" in section
    assert "pg_isready -U dailytea" in section
    assert "TEST_DATABASE_URL" in section
    assert "uv sync --locked" in section
    # Full-SHA pins, copied from the shapes above (zizmor discipline; the
    # file-wide pin test covers every job, this pins the copies exist here).
    for ref in re.findall(r"uses:\s*\S+@(\S+)", section):
        assert re.fullmatch(r"[0-9a-f]{40}", ref), ref
    assert "actions/checkout@11d5960a326750d5838078e36cf38b85af677262" in section
    assert "astral-sh/setup-uv@38f3f104447c67c051c4a08e39b64a148898af3a" in section
    # Provision and mint are their own steps (separate processes — the
    # async-engine loop binding the spike proved), before the fuzz run.
    assert "harness.tests.schemathesis_app provision" in section
    assert "harness.tests.schemathesis_app mint" in section
    assert "harness.tests.schemathesis_app drop" in section
    provision_at = section.index("schemathesis_app provision")
    mint_at = section.index("schemathesis_app mint")
    fuzz_at = section.index("schemathesis run")
    assert provision_at < mint_at < fuzz_at
    # The curated command: four operations, stated exclusions, rotating
    # seed, workers pinned to 1 (one ASGI app, one engine), baseline on.
    assert "schemathesis run ./openapi.json" in section
    assert "--app harness.tests.schemathesis_app:app_wrapper" in section
    for operation in (
        "post_paper_v1_profiles_post",
        "list_user_papers_v1_profiles_get",
        "get_providers_v1_connections_providers_get",
        "list_editions_v1_profiles__profile_id__editions_get",
    ):
        assert f"--include-operation-id {operation}" in section
    assert "--exclude-checks content_type_conformance" in section
    # No NUL generation carve-out: profile validation rejects NUL strings
    # with a 422 (seed 777's psycopg 500 is fixed), so generated NULs are
    # fuzzed like everything else and must never answer 500.
    assert "--generation-allow-x00" not in section
    assert "-n 20 -w 1" in section
    assert "$(date +%s) % 100000" in section
    assert "--baseline harness/tests/schemathesis-baseline.json" in section
    # No artifact upload in this lane (nothing here feeds the lake): the
    # narrowed-artifact discipline of the coverage job must not regress
    # into a whole-tree or native-event upload.
    assert "upload-artifact" not in section
    assert "native/" not in section


def test_schemathesis_baseline_records_only_the_accepted_classes() -> None:
    # The baseline is the contract: exactly the accepted classes, keyed by
    # operation+check+status, so a new failure class failing nightly is a
    # finding, never silently absorbed. Regenerate deliberately with
    # `--baseline-update` and re-pin here when a class is accepted/retired.
    baseline_path = ROOT / "harness/tests/schemathesis-baseline.json"
    assert baseline_path.is_file()
    entries = json.loads(baseline_path.read_text())["entries"]
    accepted = {(e["operation"], e["check"], e["failure"], e["signature"]) for e in entries}
    assert accepted == {
        # ST202: free-form layout validated server-side rejects
        # schema-valid bodies (POST /v1/profiles).
        ("POST /v1/profiles", "positive_data_acceptance", "RejectedPositiveData", "422"),
        # ST103: fuzzed profile ids answer 404 until seeded ids exist.
        (
            "GET /v1/profiles/{profile_id}/editions",
            "status_code_conformance",
            "UndefinedStatusCode",
            "404",
        ),
        # ST103: malformed-JSON bodies from coverage mutations answer 400.
        ("POST /v1/profiles", "status_code_conformance", "UndefinedStatusCode", "400"),
    }
    # The fuzz target itself is committed beside its baseline.
    assert (ROOT / "harness/tests/schemathesis_app.py").is_file()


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
    assert "group: nightly-lake-${{ github.ref }}" in section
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
    assert "select(.head_branch == $branch)" in discover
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
    assert "uv run python harness/bin/observe ingest --from tonight-lake.duckdb" in merge
    assert merge.count("cp tonight-lake.duckdb .cache/tdt-visibility/visibility.duckdb") == 2
    assert "::warning" in merge
    # The --from merge path does not prune (see cli.py), so the
    # accumulated lake gets an explicit prune + checkpoint, reporting
    # both the surviving and pruned run counts.
    prune = _step_block(section, "Prune accumulated nightly lake")
    assert "from tdt_test_visibility.lake import connect, prune_lake" in prune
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
    assert ("run: uv run python harness/bin/observe report error-budget --runs-window 3") in step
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


DRILLS_STEP = "Fault drills (absent corpus/models, drifted DB)"


def test_backend_runs_fast_fault_drills_before_seam_gate_direct_fail() -> None:
    # The fast drills prove the stated fallbacks (absent corpus/models,
    # drifted test DB) that the regular suite cannot distinguish on a
    # corpus-present dev machine: there the absence/drift paths never
    # execute, so only an injected fault proves them. D1/D2/D4 run in PR
    # CI; D3's ceiling trio is redundant beside the PR suite, and D3/D5
    # stay nightly/full (`make drills`). D4 needs no extra provisioning
    # here: the backend job already carries the Postgres service and the
    # workflow-level TEST_DATABASE_URL it derives its (local) server
    # from, creating/dropping a scratch DB as the service superuser --
    # the same shape the nightly drills job runs against.
    section = _verify_job("backend")
    verify = (ROOT / ".github/workflows/verify.yml").read_text()
    assert verify.count("run_drills.py --only") == 1
    assert "run_drills.py --only" in section
    step = _step_block(section, DRILLS_STEP)
    assert "run: uv run python scripts/run_drills.py --only D1,D2,D4" in step
    assert "timeout-minutes: 10" in step
    # Direct-fail, unlike the observed steps: no rc capture into
    # $GITHUB_ENV and no continue-on-error/|| swallow, so a drill
    # failure fails the job at this step instead of deferring to the
    # final gate (which reads only the observed test rcs).
    assert "continue-on-error" not in step
    executable = "\n".join(line for line in step.splitlines() if not line.lstrip().startswith("#"))
    assert "GITHUB_ENV" not in executable
    assert "CI_BACKEND" not in executable
    assert "if:" not in executable
    assert "D3" not in executable
    assert "D5" not in executable
    # D4's premise, pinned: the job's Postgres service and the
    # workflow-level TEST_DATABASE_URL (localhost -- inside D4's
    # is-local guard) the drill derives its server from.
    assert "image: postgres:17" in section
    assert "TEST_DATABASE_URL: >-" in verify
    assert "postgresql+psycopg://dailytea:dailytea@localhost:5432/dailytea_test" in verify
    # Placement: after the observed fast step (its rc is already
    # captured in $GITHUB_ENV, so the drills need no capture of their
    # own) and before the seam gate, the slow suite and the final gate,
    # so an env-class regression dies before their minutes are spent.
    fast_at = section.index("- name: verify-fast, Python half")
    drills_at = section.index(f"- name: {DRILLS_STEP}")
    seam_at = section.index("- name: Seam gate")
    slow_at = section.index("- name: Run slow tests")
    gate_at = section.index("- name: Test gate verdict (observed rc)")
    assert fast_at < drills_at < seam_at < slow_at < gate_at
    # The rationale travels with the step: fallbacks the corpus-present
    # suite cannot distinguish, and D3/D5 remaining nightly/full.
    assert "cannot distinguish" in section
    assert "D3/D5 remain nightly/full" in section


def test_backend_upload_includes_scrubbed_digest_bound_evidence() -> None:
    # Federation step 3: the run-dir fallback re-ingests from the uploaded
    # artifact alone, so the upload set must be digest-complete. raw_digest
    # binds events + manifest + native/pytest.xml + logs/*.log; the observer
    # scrubs the native/log files at finalize before publish, so uploading
    # the named scrubbed files preserves the published verdict (red stays
    # red) without leaking raw failure text. Broad trees stay banned, and
    # the lake file remains the primary federation unit.
    section = _verify_job("backend")
    step = _step_block(section, "Upload visibility evidence")
    assert ".cache/tdt-visibility/runs/*/events.jsonl" in step
    assert ".cache/tdt-visibility/runs/*/manifest.json" in step
    assert ".cache/tdt-visibility/runs/*/native/pytest.xml" in step
    assert ".cache/tdt-visibility/runs/*/logs/*.log" in step
    assert ".cache/tdt-visibility/runs/*/summary.json" in step
    assert ".cache/tdt-visibility/visibility.duckdb" in step
    assert "runs/**" not in step
    assert "native/*" not in step


def test_backend_drills_cannot_leak_into_gate_verdict() -> None:
    # The final gate reads only the recorded test/observer rcs. The
    # drills step fails the job directly and writes no *_RC, so a
    # drills reference in the gate would let it influence a verdict
    # that must stay a pure function of the observed suites.
    section = _verify_job("backend")
    gate = _step_block(section, "Test gate verdict (observed rc)")
    executable = "\n".join(line for line in gate.splitlines() if not line.lstrip().startswith("#"))
    assert "run_drills" not in executable
    assert "drill" not in executable.lower()
    assert "CI_BACKEND_FAST_RC" in executable
    assert "CI_BACKEND_SLOW_RC" in executable


ESCAPES_STEP = "Compute selector escapes (shadow)"


def test_nightly_coverage_computes_selector_escapes_after_upload_warn_only() -> None:
    # Shadow escape-rate over the accumulated lake: the latest recorded
    # selection is scored against later runs and reported in one log line.
    # Reported, never gated -- thresholds (warn >=1 escape/30 PRs or
    # rate>2% at n>=50 pairs, hold >5%, from the spike; gating only after
    # >=12 evaluated windows, a separate change) travel with the step so
    # the log line is read against them, not as a verdict. Any failure --
    # missing/empty selections included -- warns and exits 0, and the
    # step writes no *_RC env var, so the coverage verdict below stays a
    # pure function of the recorded coverage rc.
    section = _nightly_job("coverage")
    assert section.count(f"- name: {ESCAPES_STEP}") == 1
    step = _step_block(section, ESCAPES_STEP)
    assert "if: always()" in step
    assert "continue-on-error: true" in step
    assert "PYTHONPATH=harness/bin" in step
    assert "compute_escapes" in step
    assert "selection_runs" in step
    assert "escapes: escaped=" in step
    assert "excused=" in step
    assert "rate=" in step
    assert "failures_total=" in step
    assert "escapes: no recorded selections yet (shadow clock starts with first PR)" in step
    assert "::warning" in step
    # Executable lines only (the block capture spans the next step's
    # leading comments): the step must write no rc the verdict could read.
    executable = "\n".join(line for line in step.splitlines() if not line.lstrip().startswith("#"))
    assert "GITHUB_ENV" not in executable
    assert "NIGHTLY_COVERAGE_RC" not in executable
    # Exact placement: after the accumulated-lake upload (the lake it
    # scores is the merged accumulated lake), before the warn-only
    # error-budget report, and before the verdict, which stays last.
    # The budget step keeps its place behind this one.
    names = (
        "Upload accumulated nightly lake",
        ESCAPES_STEP,
        "Error budget at window 3 (warn-only)",
        "Coverage verdict (observed rc)",
    )
    positions = [section.index(f"- name: {name}") for name in names]
    assert positions == sorted(positions)
    # The rationale travels with the step (pinned, like the budget
    # step's): reported-not-gated thresholds and the >=12-window
    # gating decision.
    assert "warn >=1 escape/30 PRs or rate>2% (n>=50 pairs)" in section
    assert "hold >5%" in section
    assert ">=12 evaluated windows" in section


def test_nightly_selector_escapes_cannot_leak_into_coverage_gate() -> None:
    # The verdict reads only the recorded coverage rc. The escapes step
    # is warn-only shadow reporting (no *_RC writes, exit 0 on any
    # failure), so a selector reference in the gate would let shadow
    # escape data fail (or pass) a job it must never influence -- the
    # error-budget/selector warn-step pattern, pinned for nightly too.
    section = _nightly_job("coverage")
    gate = _step_block(section, "Coverage verdict (observed rc)")
    assert "compute_escapes" not in gate
    assert "selector" not in gate.lower()
    assert "selection" not in gate.lower()
    assert "escapes" not in gate.lower()
    executable = "\n".join(line for line in gate.splitlines() if not line.lstrip().startswith("#"))
    assert 'rc="${NIGHTLY_COVERAGE_RC:-0}"' in executable
    assert 'exit "$rc"' in executable


VULTURE_STEP = "Vulture @60 vs baseline (ratchet)"


def test_nightly_vulture_triage_job_is_a_baseline_ratchet() -> None:
    # Dead-code ratchet, nightly-only: vulture @60 measured ~30% precision
    # on backend/app (spike verdict, 530 findings on the clean tree), far too
    # noisy to gate PRs -- @100 already does that in verify-static. @60's
    # value here is triage without FP-gate noise: the job fails ONLY on
    # findings new vs the committed baseline, so the known-dead set is
    # tolerated (and shrinkable) while new dead code turns the night red.
    # Its own job, parallel like drills/schemathesis: folding it into
    # coverage would tangle a second verdict into that job's observed-rc
    # gate and extend its critical path for a seconds-long scan.
    section = _nightly_job("vulture-triage")
    assert "timeout-minutes: 10" in section
    # Same pinned setup as the coverage job (file-wide SHA pinning is
    # test_nightly_actions_are_pinned_to_full_shas's job; these pin the copy).
    assert "actions/checkout@11d5960a326750d5838078e36cf38b85af677262" in section
    assert "astral-sh/setup-uv@38f3f104447c67c051c4a08e39b64a148898af3a" in section
    assert "uv sync --locked" in section
    assert "--min-confidence 60" in section
    assert "backend/vulture_whitelist.py" in section
    assert "backend/vulture_baseline.txt" in section
    # The ratchet is red on new findings: nothing swallows the verdict
    # (executable lines only -- the job comment names the key it refuses).
    executable = "\n".join(
        line for line in section.splitlines() if not line.lstrip().startswith("#")
    )
    assert "continue-on-error" not in executable
    step = _step_block(section, VULTURE_STEP)
    assert "::error" in step
    assert "::notice" in step
    # Removals shrink the baseline for free: reported, never failed.
    assert "removed" in step
    # Rationale travels with the job (pinned like schemathesis's): the
    # spike numbers a reader needs to judge a red night.
    assert "30% precision" in section
    assert "@100 already gates" in section


def test_nightly_vulture_triage_cannot_leak_into_coverage_gate() -> None:
    # The ratchet owns its job's exit code directly and writes no *_RC env
    # var, so it cannot reach the coverage verdict (a pure function of the
    # recorded coverage rc) -- and vulture never enters the coverage job.
    section = _nightly_job("vulture-triage")
    executable = "\n".join(
        line for line in section.splitlines() if not line.lstrip().startswith("#")
    )
    assert "GITHUB_ENV" not in executable
    assert "NIGHTLY_COVERAGE_RC" not in executable
    coverage = _nightly_job("coverage")
    assert "vulture" not in coverage.lower()


def test_vulture_baseline_is_sorted_unique_and_normalized() -> None:
    # Normalized lines only: `path: kind 'name'` -- no line numbers, no
    # confidence suffix -- so pure line shifts never churn the baseline.
    # The header documents regeneration; a stale baseline is re-derived
    # there, never hand-edited finding by finding.
    text = (ROOT / "backend" / "vulture_baseline.txt").read_text()
    assert "--min-confidence 60" in text
    findings = [line for line in text.splitlines() if line and not line.startswith("#")]
    assert findings, "baseline must record the known-dead set, not be empty"
    assert findings == sorted(set(findings))
    for line in findings:
        assert re.fullmatch(r"backend/app/\S+\.py: unused [\w ]+ '.+'", line), line


FRONTEND_OBSERVED = (
    "uv run --locked python ../harness/bin/observe run ci-frontend "
    "--runner vitest --vitest-mode execute -- npx vitest --run"
)


def test_frontend_runs_vitest_through_the_observer() -> None:
    # The frontend suite is the half of the repository the lake could not
    # see: pytest runs were observed, `npm run test:unit` was not. The same
    # tests still run, wrapped; the plain unobserved command must be gone,
    # or the job would prove the suite twice and land evidence for neither.
    section = _verify_job("frontend")
    assert FRONTEND_OBSERVED in section
    step = _step_block(section, "Vitest (observed)")
    executable = "\n".join(line for line in step.splitlines() if not line.lstrip().startswith("#"))
    assert "npm" not in executable
    # No continue-on-error around the real test step: only the rc capture and
    # the final gate may decide the verdict.
    assert "continue-on-error" not in step
    assert "CI_FRONTEND_RC=$ci_frontend_rc" in step
    assert "GITHUB_ENV" in step


def test_frontend_observed_command_is_one_the_adapter_accepts() -> None:
    # Why the workflow spells `npx vitest --run` and not the npm script: the
    # adapter refuses a command with no `vitest` token before anything runs
    # (vitest_adapter.require_command). Pin the contract, so a future
    # "tidy-up" back to `npm run test:unit` fails here instead of on the
    # first PR that finds out.
    import sys

    sys.path.insert(0, str(ROOT / "harness" / "bin"))
    from tdt_test_visibility import vitest_adapter

    command = FRONTEND_OBSERVED.split(" -- ", 1)[1].split()
    assert command == ["npx", "vitest", "--run"]
    vitest_adapter.require_command(command)
    with pytest.raises(vitest_adapter.CommandShapeError):
        vitest_adapter.require_command(["npm", "run", "test:unit", "--", "--run"])


def test_frontend_gate_verdict_is_separate_and_reads_only_the_observed_rc() -> None:
    # Mirrors the backend job: ingestion and the upload run even on red, and
    # the final step fails iff the observed rc failed (1) or observation was
    # untrustworthy (2). Anything else that fails the job -- npm ci,
    # svelte-check -- must not be laundered into this gate.
    section = _verify_job("frontend")
    gate = _step_block(section, "Test gate verdict (observed rc)")
    executable = "\n".join(line for line in gate.splitlines() if not line.lstrip().startswith("#"))
    assert "CI_FRONTEND_RC" in executable
    assert 'exit "$gate_rc"' in executable
    assert '= "2"' in executable
    for foreign in ("CI_BACKEND", "npm ", "observe run", "ingest", "svelte-check"):
        assert foreign not in executable
    ingest = _step_block(section, "Ingest visibility lake")
    assert "continue-on-error: true" in ingest
    assert "if: always()" in ingest


def test_frontend_upload_carries_only_scrubbed_safe_vitest_evidence() -> None:
    # `scrub_run_evidence` runs for pytest today, so a vitest run's raw
    # failure text (native/vitest.json, native/vitest.junit.xml, logs/*.log)
    # is unscrubbed on disk. Never package it: the lake holds the scrubbed
    # samples, and this upload is per-run evidence, not a text dump. The
    # titles in list/observer are node identifiers, like the backend's
    # pytest.xml.
    section = _verify_job("frontend")
    step = _step_block(section, "Upload visibility evidence")
    assert "if: always()" in step
    for name in ("events.jsonl", "manifest.json", "snapshot.json", "summary.json"):
        assert f".cache/tdt-visibility/runs/*/{name}" in step
    assert ".cache/tdt-visibility/runs/*/native/vitest-list.json" in step
    assert ".cache/tdt-visibility/runs/*/native/vitest-observer.json" in step
    assert ".cache/tdt-visibility/visibility.duckdb" in step
    for raw in ("native/vitest.json", "native/vitest.junit.xml", "logs/*.log", "runs/**"):
        assert raw not in step
    assert "retention-days: 14" in step


def test_frontend_pr_run_collects_no_coverage() -> None:
    # Nightly-only, same rule as the pytest lane: a PR pays nothing for
    # coverage. The flags live in the adapter (it owns the run dir), so the
    # workflow must not set the opt-in at all.
    section = _verify_job("frontend")
    assert "TDT_COVERAGE_NIGHTLY" not in section
    assert "--coverage" not in section


def test_nightly_coverage_also_runs_the_frontend_suite_observed() -> None:
    section = _nightly_job("coverage")
    assert (
        "TDT_COVERAGE_NIGHTLY=1 uv run --locked python ../harness/bin/observe "
        "run nightly-fe-coverage --runner vitest --vitest-mode execute -- npx vitest --run"
    ) in section
    assert "working-directory: frontend" in section
    assert "NIGHTLY_FRONTEND_COVERAGE_RC" in section
    assert "actions/setup-node@" in section
    assert "npm ci --no-audit --no-fund" in section


def test_nightly_coverage_gate_reads_both_observed_rcs() -> None:
    # One verdict over two observed runs, the verify.yml shape: the first
    # non-zero rc wins, rc=2 is named as untrustworthy. A step that writes no
    # rc (the lake chain, escapes, budgets) cannot reach this gate.
    section = _nightly_job("coverage")
    gate = _step_block(section, "Coverage verdict (observed rc)")
    executable = "\n".join(line for line in gate.splitlines() if not line.lstrip().startswith("#"))
    assert "${NIGHTLY_COVERAGE_RC:-0}" in executable
    assert "${NIGHTLY_FRONTEND_COVERAGE_RC:-0}" in executable
    assert 'exit "$rc"' in executable
    for foreign in ("NIGHTLY_LAKE", "escapes", "error-budget", "vulture"):
        assert foreign not in executable


def test_nightly_guards_job_runs_the_instrument_alarms_that_prove_the_guards() -> None:
    # Two alarms that check the guards themselves, nightly because both are
    # slow-ish and neither belongs on a push: `make sabotage` proves every guard
    # still fails when its own subject breaks (~35 s), `make flake-test` bare
    # runs the flake hunt's --selftest (~4 s). A guard whose assertion was
    # weakened still passes its own gate; only these two notice.
    section = _nightly_job("guards")
    assert "timeout-minutes: 20" in section
    # Same pinned setup as the coverage job (file-wide pinning is
    # test_nightly_actions_are_pinned_to_full_shas's job; these pin the copy).
    assert "actions/checkout@11d5960a326750d5838078e36cf38b85af677262" in section
    assert "astral-sh/setup-uv@38f3f104447c67c051c4a08e39b64a148898af3a" in section
    assert "uv sync --locked" in section
    # The flake selftest is the bare target: a sweep here would measure the
    # suite, not the instrument, and `--selftest` is what bare means.
    flake = _step_block(section, "Flake instrument selftest (make flake-test)")
    assert "make flake-test" in flake
    assert "--files" not in flake
    # A mutation is a real edit for the length of one gate command, so sabotage
    # runs in a detached worktree of tonight's revision (the Makefile comment's
    # instruction), never in the checkout the job's other steps share.
    sabotage = _step_block(section, "Sabotage tonight's revision in a detached worktree")
    assert "git worktree add --detach" in sabotage
    assert "make sabotage" in sabotage
    assert sabotage.index("git worktree add --detach") < sabotage.index("make sabotage")
    assert 'cd "$worktree"' in sabotage
    # No verdict swallowing: an alarm that goes quiet is the red this job exists
    # for, and it owns its own exit code rather than any observer's.
    executable = "\n".join(
        line for line in section.splitlines() if not line.lstrip().startswith("#")
    )
    assert "continue-on-error" not in executable
    assert "GITHUB_ENV" not in executable
    assert "NIGHTLY_COVERAGE_RC" not in executable


def test_nightly_deps_job_asks_both_dependency_questions() -> None:
    # `deptry` (do the declared sets still match the imports?) and `pip-audit`
    # (does tonight's lock carry a known CVE?) are separate questions with
    # separate verdicts, one job, off the per-push path.
    section = _nightly_job("deps")
    assert "timeout-minutes: 15" in section
    assert "actions/checkout@11d5960a326750d5838078e36cf38b85af677262" in section
    assert "astral-sh/setup-uv@38f3f104447c67c051c4a08e39b64a148898af3a" in section
    assert "uv sync --locked" in section
    # Scope is what ships: backend/app is the product package, plugins/ each
    # their own package. scripts/ and harness/bin/ import siblings by bare name
    # by design and would flood DEP001 with false positives.
    assert "uv run deptry backend/app plugins" in section
    # The audit reads the locked, hashed export (verify.yml's shape), from the
    # dev dependency rather than a floating uvx pin: the version the lock names.
    audit = _step_block(section, "Audit tonight's lock (pip-audit, PyPI CVEs)")
    assert "uv export --frozen --no-emit-project" in audit
    assert "uv run pip-audit --disable-pip" in audit
    assert "-r /tmp/tdt-reqs.txt" in audit
    # The one dated exception verify.yml carries (orjson has no fixed release)
    # travels verbatim: a night must be red for a NEW advisory, never for the
    # known-unfixable one that already has an owner and an expiry date.
    for vuln in ("PYSEC-2026-4403", "PYSEC-2026-4404", "PYSEC-2026-4405", "PYSEC-2026-4406"):
        assert f"--ignore-vuln {vuln}" in audit
    assert "2027-01-31" in section
    executable = "\n".join(
        line for line in section.splitlines() if not line.lstrip().startswith("#")
    )
    assert "continue-on-error" not in executable
    assert "NIGHTLY_COVERAGE_RC" not in executable


FAST_STEP = "verify-fast, Python half (ruff, pyrefly, import-linter, fast tests)"
SLOW_STEP = "Run slow tests (fast tests already ran inside verify-fast)"


def test_gate_names_the_step_that_was_skipped_instead_of_blaming_itself() -> None:
    # Run 49331920870: the docs-drift step failed, so the verify-fast step never
    # ran, so CI_BACKEND_FAST_RC was never exported -- and the always() gate
    # reported "the gate did not run" about a step that never had the chance. The
    # gate must still fail (a missing measurement is not a pass), but it has to
    # say which step was skipped and that a prior step is the failure, not it.
    section = _verify_job("backend")
    gate = _step_block(section, "Test gate verdict (observed rc)")
    executable = "\n".join(line for line in gate.splitlines() if not line.lstrip().startswith("#"))
    # Both measurement steps are addressable, and the gate reads their outcomes.
    fast = _step_block(section, FAST_STEP)
    slow = _step_block(section, SLOW_STEP)
    assert "id: backend-fast" in fast
    assert "id: backend-slow" in slow
    assert "steps.backend-fast.outcome" in gate
    assert "steps.backend-slow.outcome" in gate
    # The skipped case names the step and points at the prior failure.
    assert "skipped" in executable
    assert "a prior step failed" in executable
    assert "'$FAST_STEP_NAME'" in executable or "verify-fast, Python half" in executable
    # Strictness kept: a missing rc that is *not* a skip still fails the gate.
    assert "is unset or non-numeric" in executable
    assert 'exit "$gate_rc"' in executable
