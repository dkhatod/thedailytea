"""CI critical path: plan -> shard matrix/fallback -> fail-closed aggregate; telemetry merges.

The required check name stays backend, now an aggregate job with needs: every blocking job and
if: always() that rejects missing, failed, cancelled and skipped scheduled jobs, validates the
plan booleans and names any bad job. Non-floor checks move to static/security/drills/telemetry;
the plan job owns the base, path gates and shard manifest; backend-test runs verify_shard.py per
matrix shard and backend-fallback preserves the whole-suite route.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
VERIFY = ROOT / ".github" / "workflows" / "verify.yml"
BLOCKING = (
    "plan",
    "backend-test",
    "backend-fallback",
    "backend-floor",
    "static",
    "frontend",
    "frontend-check",
    "e2e",
    "security",
    "docker-boot",
    "env-matrix",
    "drills",
)


def _workflow() -> dict[str, Any]:
    loaded = yaml.safe_load(VERIFY.read_text(encoding="utf-8"))
    assert isinstance(loaded, dict), "verify.yml is not a mapping"
    return loaded


def _job(name: str) -> dict[str, Any]:
    job = (_workflow().get("jobs") or {}).get(name)
    assert job, f"verify.yml has no {name} job"
    return job


def _step(job: str, name: str) -> dict[str, Any]:
    for step in _job(job).get("steps") or []:
        if step.get("name") == name:
            return step
    raise AssertionError(f"{job} has no step named {name!r}")


def _step_names(job: str) -> list[str]:
    return [str(step.get("name") or "") for step in _job(job).get("steps") or []]


def _aggregate_script() -> str:
    body = str(_step("backend", "Aggregate blocking job results").get("run") or "")
    lines = body.splitlines()
    start = next(i for i, line in enumerate(lines) if "<<'AGG'" in line) + 1
    end = next(i for i in range(start, len(lines)) if lines[i].strip() == "AGG")
    return chr(10).join(lines[start:end])


def test_backend_is_the_required_fail_closed_aggregate_job() -> None:
    aggregate = _job("backend")
    assert aggregate.get("if") == "always()", aggregate.get("if")
    assert tuple(aggregate.get("needs") or ()) == BLOCKING, aggregate.get("needs")
    assert "telemetry" not in (aggregate.get("needs") or [])
    assert "land-suite" not in (aggregate.get("needs") or [])
    assert 0 < aggregate.get("timeout-minutes", 0) <= 5
    assert "pull-requests: write" not in json.dumps(aggregate.get("permissions") or {})
    script = _aggregate_script()
    assert "invalid plan outputs" in script and "expected" in script


def test_moved_checks_live_in_parallel_blocking_jobs_not_the_floor() -> None:
    floor = _step_names("backend-floor")
    assert "Landing floor (make land-check BASE=…)" in floor
    assert "Static stage (verify-changed)" not in floor
    for moved in (
        "OpenAPI/client drift (regenerate, fail on diff; §10)",
        "Audit Python dependencies (pip-audit, PyPI CVEs)",
        "Import-linter (backend/app layering; CI-only, not a floor stage)",
        "Fault drills (absent corpus/models, drifted DB)",
        "Seam gate (executable check per touched seam, explicit base)",
        "Ingest visibility lake",
        "Record selector shadow selection",
        "Error budget (warn-only)",
        "Post visibility PR comment",
        "Upload visibility evidence",
    ):
        assert moved not in floor, moved
    static = _step_names("static")
    for present in (
        "OpenAPI/client drift (regenerate, fail on diff; §10)",
        "Import-linter (backend/app layering; CI-only, not a floor stage)",
        "Seam gate (executable check per touched seam, explicit base)",
        "Static stage (verify-changed)",
    ):
        assert present in static, present
    assert "svelte-check" not in static
    assert "svelte-check" not in _step_names("frontend")
    assert "svelte-check" in _step_names("frontend-check")
    assert "Audit Python dependencies (pip-audit, PyPI CVEs)" in _step_names("security")
    assert "Fault drills (absent corpus/models, drifted DB)" in _step_names("drills")
    telemetry = _step_names("telemetry")
    for present in (
        "Ingest visibility lake",
        "Record selector shadow selection",
        "Error budget (warn-only)",
        "Post visibility PR comment",
        "Upload visibility evidence",
    ):
        assert present in telemetry, present
    owners = {"OpenAPI/client drift": "static", "Import-linter": "static", "Fault drills": "drills"}
    for target, owner in owners.items():
        found = [
            name
            for name in _workflow()["jobs"]
            if any(target in step for step in _step_names(name))
        ]
        assert found == [owner], (target, found)


def test_plan_matrix_fallback_and_merge_wire_the_shard_contract() -> None:
    plan = _job("plan")
    assert any(step.get("id") == "ci_plan" for step in plan["steps"])
    assert "Upload plan manifest" in _step_names("plan")
    test = _job("backend-test")
    assert test["needs"] == "plan"
    assert "fromJSON(needs.plan.outputs.shards)" in str(test["strategy"]["matrix"]["shard"])
    assert test["strategy"]["fail-fast"] is False
    assert "services" not in test
    assert test["timeout-minutes"] <= 10
    for name in (
        "Pull Postgres image (DB shards)",
        "Start Postgres (DB shards)",
        "Create disposable test database",
        "Apply migrations to the disposable test database",
    ):
        assert _step("backend-test", name).get("if") == "matrix.shard.needs_db == true", name
    assert _step("backend-test", "Install ripgrep").get("if") == "matrix.shard.needs_rg == true"
    pull_pg_run = str(_step("backend-test", "Pull Postgres image (DB shards)").get("run") or "")
    for token in ("nohup sh -c 'docker pull postgres:17'", "tdt-postgres-pull.log"):
        assert token in pull_pg_run, token
    shard_pg_run = str(_step("backend-test", "Start Postgres (DB shards)").get("run") or "")
    for token in (
        "--tmpfs /var/lib/postgresql/data:rw,size=512m",
        "--no-sync",
        "fsync=off",
        "synchronous_commit=off",
        "full_page_writes=off",
        "pg_isready -h 127.0.0.1 -U dailytea -d dailytea",
        "sleep 0.25",
        "tdt-postgres-pull.log",
        "docker logs tdt-postgres || true",
    ):
        assert token in shard_pg_run, token
    steps = _job("backend-test")["steps"]
    checkout_at = next(
        index
        for index, step in enumerate(steps)
        if str(step.get("uses", "")).startswith("actions/checkout@")
    )
    pull_at = _step_names("backend-test").index("Pull Postgres image (DB shards)")
    start_at = _step_names("backend-test").index("Start Postgres (DB shards)")
    assert pull_at < checkout_at < start_at
    run = _step("backend-test", "Run shard (observed)")
    assert "--cap 140 --jobs 4" in str(run["run"])
    assert "Upload shard report" in _step_names("backend-test")
    fallback = _job("backend-fallback")
    assert fallback["needs"] == "plan"
    assert "mode == 'fallback'" in fallback["if"]
    assert "postgres" in fallback["services"]
    assert "Run whole-suite fallback (observed)" in _step_names("backend-fallback")
    assert "Upload fallback report" in _step_names("backend-fallback")
    assert "merge-reports" not in _workflow()["jobs"]
    backend = _job("backend")
    assert _step_names("backend") == ["Aggregate blocking job results"]
    assert "Merge shard reports" not in _step_names("backend")
    assert "Upload merged visibility" not in _step_names("backend")
    assert "actions/checkout@" not in json.dumps(backend["steps"])
    assert "Merge shard reports" in _step_names("telemetry")
    merge_step = _step("telemetry", "Merge shard reports")
    assert merge_step.get("continue-on-error") is not True
    body = str(merge_step["run"])
    assert "python3 -m tools.test_visibility.merge_shards" in body
    assert "--plan .cache/tdt-ci/plan.json" in body
    assert "tools/observe ingest" not in body
    assert "uv run" not in body
    assert "Upload merged visibility" in _step_names("telemetry")
    names = _step_names("telemetry")
    assert names.index("Download plan manifest") < names.index("Merge shard reports")
    assert names.index("Merge shard reports") < names.index("Upload merged visibility")
    assert "astral-sh/setup-uv@" not in VERIFY.read_text(encoding="utf-8")


def test_drills_job_has_postgres_direct_fail_and_bounded_timeout() -> None:
    drills = _job("drills")
    assert "postgres" in (drills.get("services") or {})
    assert drills["services"]["postgres"]["image"] == "postgres:17"
    assert drills.get("timeout-minutes") == 15
    step = _step("drills", "Fault drills (absent corpus/models, drifted DB)")
    assert step.get("timeout-minutes") == 10
    assert step.get("run") == "uv run python scripts/run_drills.py --only D1,D2,D4"
    assert "continue-on-error" not in step
    assert "if" not in step


def test_telemetry_is_non_blocking_always_runs_and_owns_the_single_shadow_record() -> None:
    telemetry = _job("telemetry")
    assert telemetry.get("if") == "always()"
    assert telemetry.get("needs") == ["plan", "backend-floor", "backend"]
    assert "telemetry" not in (_job("backend").get("needs") or [])
    assert (telemetry.get("permissions") or {}).get("pull-requests") == "write"
    workflow_text = VERIFY.read_text(encoding="utf-8")
    assert workflow_text.count("observe affected") == 1
    assert "observe affected" in str(_step("telemetry", "Record selector shadow selection")["run"])
    floor_runs = [str(s.get("run") or "") for s in _job("backend-floor")["steps"]]
    assert not any("observe affected" in run for run in floor_runs)
    assert "Download merged visibility run" not in _step_names("telemetry")
    plan_download = _step("telemetry", "Download plan manifest")
    assert plan_download.get("uses", "").startswith("actions/download-artifact@")
    assert (
        plan_download.get("with", {}).get("name")
        == "ci-plan-${{ github.run_id }}-${{ github.run_attempt }}"
    )
    shard_download = _step("telemetry", "Download shard reports")
    assert shard_download.get("uses", "").startswith("actions/download-artifact@")
    assert (
        shard_download.get("with", {}).get("pattern")
        == "shard-visibility-*-${{ github.run_id }}-${{ github.run_attempt }}"
    )
    upload = _step("telemetry", "Upload merged visibility")
    assert upload.get("uses", "").startswith("actions/upload-artifact@")
    assert (
        upload.get("with", {}).get("name")
        == "merged-visibility-${{ github.run_id }}-${{ github.run_attempt }}"
    )
    assert upload.get("if") == (
        "always() && needs.plan.result == 'success' && needs.plan.outputs.needs_backend == 'true'"
    )


def test_backend_jobs_install_pinned_ripgrep_and_conditional_node_only() -> None:
    test_steps = _job("backend-test")["steps"]
    node = [s for s in test_steps if str(s.get("uses", "")).startswith("actions/setup-node@")]
    assert len(node) == 1 and node[0].get("if") == "matrix.shard.needs_frontend == true"
    fallback_steps = _job("backend-fallback")["steps"]
    node = [s for s in fallback_steps if str(s.get("uses", "")).startswith("actions/setup-node@")]
    assert len(node) == 1 and node[0].get("if") == "needs.plan.outputs.needs_frontend == 'true'"
    for job_name in ("backend-test", "backend-fallback", "land-suite"):
        step = _step(job_name, "Install ripgrep")
        run = str(step.get("run") or "")
        assert "apt-get" not in run, run
        assert "ripgrep-14.1.1-x86_64-unknown-linux-musl.tar.gz" in run
        assert "4cf9f2741e6c465ffdb7c26f38056a59e2a2544b51f7cc128ef28337eeae4d8e" in run
        assert "sha256sum -c -" in run
        assert 0 < step.get("timeout-minutes", 0) <= 3
        if job_name == "backend-test":
            assert step.get("if") == "matrix.shard.needs_rg == true"
        else:
            assert "if" not in step
    static_steps = _job("static")["steps"]
    assert any(str(s.get("uses", "")).startswith("actions/setup-node@") for s in static_steps)
    script = (ROOT / "scripts" / "install_uv_ci.sh").read_text()
    assert all(t in script for t in ("uv==0.12.19", "timeout 45", "hostedtoolcache", "UV_PYTHON"))
    jobs = _workflow()["jobs"]
    runs = [str(s.get("run") or "") for j in jobs.values() for s in j["steps"]]
    assert sum(r.strip() == "bash scripts/install_uv_ci.sh" for r in runs) == 11
    for name, job in jobs.items():
        default = ((job.get("defaults") or {}).get("run") or {}).get("working-directory")
        for step in job.get("steps") or []:
            if str(step.get("run") or "").strip() == "bash scripts/install_uv_ci.sh":
                assert step.get("working-directory", default) in (None, "."), name
    sync = "timeout 25 uv sync --locked || timeout 25 uv sync --locked"
    assert all(sync in r for r in runs if "uv sync --locked" in r)
    report = _step("static", "Report page drift (report.py --check)")
    assert report.get("if") == "github.event_name != 'pull_request'", report
    assert "uv run python scripts/report.py --check" in str(report.get("run") or "")


def test_docker_boot_starts_in_parallel_and_skips_its_own_path_gate() -> None:
    docker = _job("docker-boot")
    assert "needs" not in docker, (
        "docker-boot must start in parallel with plan: a serial plan wait put 24 s plan + 6 s "
        "gap ahead of the 79 s docker-boot in run 52324166902"
    )
    assert "if" not in docker, (
        "docker-boot resolves its path gate inside the job; a job-level needs.plan condition "
        "serialises it behind plan"
    )
    checkout = docker["steps"][0]
    assert str(checkout.get("uses", "")).startswith("actions/checkout@")
    with_ = checkout.get("with") or {}
    assert with_.get("fetch-depth") == (
        "${{ github.event_name == 'pull_request' && '0' || '1' }}"
    ), with_
    assert with_.get("ref") == "${{ github.event.pull_request.head.sha || github.sha }}", with_
    gate = _step("docker-boot", "Resolve docker-boot path gate")
    assert gate.get("id") == "gate"
    gate_env = gate.get("env") or {}
    assert gate_env.get("EVENT_NAME") == "${{ github.event_name }}", gate_env
    assert gate_env.get("PR_BASE") == "${{ github.event.pull_request.base.sha }}", gate_env
    gate_run = str(gate.get("run") or "")
    assert (
        'gate="$(python3 -m tools.test_visibility.ci_plan --gate needs_docker_boot '
        '--event "$EVENT_NAME" --base "$PR_BASE")"'
    ) in gate_run, gate_run
    assert 'echo "skip=$skip" >> "$GITHUB_OUTPUT"' in gate_run, gate_run
    assert (docker.get("outputs") or {}).get("skipped") == "${{ steps.gate.outputs.skip }}"
    gated = {
        "Build images (migrate and app profiles)": "steps.gate.outputs.skip != 'true'",
        "Apply migrations explicitly (one-shot migrate profile)": (
            "steps.gate.outputs.skip != 'true'"
        ),
        "Boot the app profile (prebuilt images)": "steps.gate.outputs.skip != 'true'",
        "Check web form origin and worker storage": "steps.gate.outputs.skip != 'true'",
        "Stack logs (on failure)": "failure() && steps.gate.outputs.skip != 'true'",
    }
    names = _step_names("docker-boot")
    assert names.index("Resolve docker-boot path gate") < names.index(
        "Build images (migrate and app profiles)"
    )
    for name, condition in gated.items():
        assert _step("docker-boot", name).get("if") == condition, name


def test_tail_budget_builds_once_gates_floor_postgres_and_moves_typecheck_off_frontend() -> None:
    docker_names = _step_names("docker-boot")
    build_name = "Build images (migrate and app profiles)"
    assert docker_names.index(build_name) < docker_names.index(
        "Apply migrations explicitly (one-shot migrate profile)"
    )
    build_run = str(_step("docker-boot", build_name).get("run") or "")
    assert (
        "docker compose --profile migrate --profile app pull --ignore-buildable &" not in build_run
    )
    assert 'wait "$pull_pid"' not in build_run
    assert "docker compose --profile migrate up -d --wait postgres &" in build_run
    assert "docker compose --profile migrate --profile app build migrate web" in build_run
    assert "build migrate web api worker" not in build_run
    assert 'wait "$pg_pid"' in build_run
    assert build_run.index("up -d --wait postgres &") < build_run.index("build migrate web")
    assert build_run.index("build migrate web") < build_run.index('wait "$pg_pid"')
    migrate = _step("docker-boot", "Apply migrations explicitly (one-shot migrate profile)")
    assert str(migrate.get("run")) == "docker compose --profile migrate run --rm migrate"
    boot = _step("docker-boot", "Boot the app profile (prebuilt images)")
    assert "docker compose --profile app up -d --no-build" in str(boot.get("run"))
    assert "--build" not in str(boot.get("run"))
    floor = _job("backend-floor")
    assert "services" not in floor
    assert "Static stage (verify-changed)" not in _step_names("backend-floor")
    pg = _step("backend-floor", "Start Postgres (integration-mode pins)")
    assert pg.get("timeout-minutes") == 3
    assert (pg.get("env") or {}).get("PR_BASE") == "${{ github.event.pull_request.base.sha }}"
    pg_run = str(pg.get("run") or "")
    assert 'echo "BASE_SHA=$base" >> "$GITHUB_ENV"' in pg_run
    decision = pg_run.index("derive_gate.pull_request_source")
    docker_at = pg_run.index("docker run -d --name tdt-postgres")
    assert decision < docker_at
    assert "exit 0" in pg_run[decision:docker_at]
    for token in (
        "postgres:17",
        "POSTGRES_USER=dailytea",
        "POSTGRES_PASSWORD=dailytea",
        "POSTGRES_DB=dailytea",
        "POSTGRES_INITDB_ARGS",
        "--no-sync",
        "--tmpfs /var/lib/postgresql/data:rw,size=512m",
        "fsync=off",
        "synchronous_commit=off",
        "full_page_writes=off",
        "pg_isready -h 127.0.0.1 -U dailytea -d dailytea",
        "sleep 0.25",
    ):
        assert token in pg_run, token
    frontend_check = _job("frontend-check")
    assert frontend_check.get("needs") == "plan"
    assert frontend_check.get("if") == (
        "needs.plan.result == 'success' && needs.plan.outputs.needs_frontend == 'true'"
    )
    install = _step("frontend-check", "Install")
    check = _step("frontend-check", "svelte-check")
    defaults = frontend_check.get("defaults") or {}
    assert (defaults.get("run") or {}).get("working-directory") == "frontend"
    assert "npm ci --no-audit --no-fund" in str(install.get("run"))
    assert str(check.get("run")) == "npm run check"
    static_stage = _step("static", "Static stage (verify-changed)")
    assert (static_stage.get("env") or {}).get("BASE_SHA") == "${{ needs.plan.outputs.base }}"
    assert "--static-only" in str(static_stage.get("run"))
    assert "npm run check" not in " ".join(
        str(step.get("run") or "") for step in _job("frontend")["steps"]
    )


def test_full_history_checkouts_stay_on_seam_shadow_and_floor_jobs() -> None:
    for job_name in (
        "plan",
        "backend-test",
        "backend-fallback",
        "backend-floor",
        "static",
        "drills",
        "telemetry",
    ):
        checkout = next(
            step
            for step in _job(job_name)["steps"]
            if str(step.get("uses", "")).startswith("actions/checkout@")
        )
        with_ = checkout.get("with") or {}
        assert with_.get("fetch-depth") == 0, (job_name, with_)
        assert with_.get("ref") == "${{ github.event.pull_request.head.sha || github.sha }}", (
            job_name,
            with_,
        )


def test_static_timeout_and_docs_drift_failure_message_are_preserved() -> None:
    static = _job("static")
    assert static.get("timeout-minutes") == 5
    assert "services" not in static
    step = _step("static", "OpenAPI/client drift (regenerate, fail on diff; §10)")
    run = str(step.get("run") or "")
    assert "timeout 240 make docs-drift" in run
    assert "docs-drift timed out" in run
    assert "The drift check did not run." in run
    seam = _step("static", "Seam gate (executable check per touched seam, explicit base)")
    assert (seam.get("env") or {}).get("SEAM_BASE") == "${{ env.COMPARE_BASE }}"
    assert "check --fail-on-seam --base" in str(seam.get("run") or "")
