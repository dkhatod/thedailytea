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
    # run_drills.py derives REPO from __file__; a machine-bound checkout
    # path in the job (or the script) means the drills only run on one
    # laptop. Pinned absent on both sides.
    assert "/Users/dkat/Documents/cs/tea-pgstack" not in section
    drills_script = (ROOT / "scripts" / "run_drills.py").read_text()
    assert "/Users/dkat/Documents/cs/tea-pgstack" not in drills_script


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
    # The NUL carve-out is pinned with its reason in the job comment: a
    # NUL in a paper name 500s at psycopg today (backend defect, seed
    # 777); the flag comes off when validation answers 422 instead.
    assert "--generation-allow-x00 false" in section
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
