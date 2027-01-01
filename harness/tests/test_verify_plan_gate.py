"""The aggregate backend check: plan validation, mode expectations and gated-job results."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

import yaml

from harness.core import proc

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
GATED_BOOLS = {
    "needs_frontend": "frontend",
    "needs_e2e": "e2e",
    "needs_env_matrix": "env-matrix",
    "needs_static": "static",
    "needs_security": "security",
    "needs_drills": "drills",
}


def _script() -> str:
    loaded = yaml.safe_load(VERIFY.read_text(encoding="utf-8"))
    step = next(
        step
        for step in loaded["jobs"]["backend"]["steps"]
        if step.get("name") == "Aggregate blocking job results"
    )
    body = str(step["run"])
    lines = body.splitlines()
    start = next(i for i, line in enumerate(lines) if "<<'AGG'" in line) + 1
    end = next(i for i in range(start, len(lines)) if lines[i].strip() == "AGG")
    return chr(10).join(lines[start:end])


def _outputs(mode: str) -> dict[str, str]:
    true = "true"
    if mode == "doc-only":
        return {
            "mode": mode,
            "needs_backend": "false",
            "needs_frontend": "false",
            "needs_e2e": "false",
            "needs_docker_boot": "false",
            "needs_env_matrix": "false",
            "needs_static": true,
            "needs_security": true,
            "needs_drills": "false",
        }
    return {
        "mode": mode,
        "needs_backend": true,
        "needs_frontend": true,
        "needs_e2e": true,
        "needs_docker_boot": true,
        "needs_env_matrix": true,
        "needs_static": true,
        "needs_security": true,
        "needs_drills": true,
    }


def _results(mode: str) -> dict[str, str]:
    if mode == "selected":
        backend = {
            "backend-test": "success",
            "backend-fallback": "skipped",
        }
    elif mode == "fallback":
        backend = {
            "backend-test": "skipped",
            "backend-fallback": "success",
        }
    else:
        backend = {
            "backend-test": "skipped",
            "backend-fallback": "skipped",
        }
    results = dict.fromkeys(BLOCKING, "success")
    results.update(backend)
    if mode == "doc-only":
        for flag, job in GATED_BOOLS.items():
            results[job] = "success" if _outputs(mode)[flag] == "true" else "skipped"
        results["frontend-check"] = (
            "success" if _outputs(mode)["needs_frontend"] == "true" else "skipped"
        )
    return results


def _needs(mode: str = "selected", **overrides: Any) -> dict[str, Any]:
    outputs = _outputs(mode)
    results = _results(mode)
    if "outputs" in overrides:
        outputs = overrides.pop("outputs")
    if "results" in overrides:
        results.update(overrides.pop("results"))
    for key, value in overrides.items():
        if key.startswith("needs_"):
            outputs[key] = value
        else:
            results[key] = value
    needs: dict[str, Any] = {name: {"result": result} for name, result in results.items()}
    needs["plan"]["outputs"] = outputs
    needs["docker-boot"]["outputs"] = {
        "skipped": "true" if outputs["needs_docker_boot"] == "false" else "false"
    }
    return needs


def _run(needs: dict[str, Any]) -> Any:
    return proc.run(
        [sys.executable, "-c", _script()],
        env={**os.environ, "NEEDS_JSON": json.dumps(needs)},
        timeout=30,
    )


def test_selected_fallback_and_doc_only_green_and_name_every_blocking_job() -> None:
    for mode in ("selected", "fallback", "doc-only"):
        ok = _run(_needs(mode))
        assert ok.code == 0, (mode, ok.stdout, ok.stderr)
        for job in BLOCKING:
            assert job in ok.stdout, (mode, job, ok.stdout)
        assert "all blocking jobs succeeded" in ok.stdout


def test_plan_failure_cancelled_skipped_or_missing_fails_naming_plan() -> None:
    for result in ("failure", "cancelled", "skipped"):
        broken = _needs()
        broken["plan"] = {"result": result, "outputs": _outputs("selected")}
        ran = _run(broken)
        assert ran.code == 1 and f"plan={result}" in ran.stdout, (result, ran.stdout)
    missing = _needs()
    del missing["plan"]
    ran = _run(missing)
    assert ran.code == 1 and "plan=missing" in ran.stdout, ran.stdout


def test_invalid_or_missing_plan_booleans_fail_with_the_job_name() -> None:
    for flag, job in (("needs_static", "static"), ("needs_backend", "backend-test")):
        outputs = _outputs("selected")
        outputs[flag] = "yes"
        ran = _run(_needs(outputs=outputs))
        assert ran.code == 1 and flag in ran.stdout and job in ran.stdout, ran.stdout
        del outputs[flag]
        ran = _run(_needs(outputs=outputs))
        assert ran.code == 1 and flag in ran.stdout and job in ran.stdout, ran.stdout


def test_mode_must_agree_with_needs_backend() -> None:
    for mode, backend in (("selected", "false"), ("fallback", "false"), ("doc-only", "true")):
        ran = _run(_needs(mode, needs_backend=backend))
        assert ran.code == 1 and "mode=" in ran.stdout, (mode, ran.stdout)
    outputs = _outputs("selected")
    outputs["mode"] = "mystery"
    ran = _run(_needs(outputs=outputs))
    assert ran.code == 1 and "mode='mystery'" in ran.stdout, ran.stdout


def test_docker_boot_must_succeed_and_its_in_job_gate_must_agree_with_plan() -> None:
    for result in ("failure", "cancelled", "skipped"):
        ran = _run(_needs("selected", results={"docker-boot": result}))
        assert ran.code == 1 and f"docker-boot={result}" in ran.stdout, (result, ran.stdout)
    mismatch = _needs("selected")
    mismatch["docker-boot"]["outputs"] = {"skipped": "true"}
    ran = _run(mismatch)
    assert ran.code == 1 and "docker-boot skipped='true'" in ran.stdout, ran.stdout
    extra = _needs("doc-only")
    extra["docker-boot"]["outputs"] = {"skipped": "false"}
    ran = _run(extra)
    assert ran.code == 1 and "docker-boot skipped='false'" in ran.stdout, ran.stdout
    missing = _needs("selected")
    missing["docker-boot"]["outputs"] = {}
    ran = _run(missing)
    assert ran.code == 1 and "docker-boot skipped=None" in ran.stdout, ran.stdout


def test_skipped_gated_jobs_are_accepted_only_when_the_boolean_is_false() -> None:
    accepted = _run(_needs("doc-only"))
    assert accepted.code == 0, accepted.stdout
    wrong = _needs("doc-only", static="skipped")
    ran = _run(wrong)
    assert ran.code == 1 and "static=skipped" in ran.stdout, ran.stdout
    wrong = _needs("doc-only", results={"frontend": "success"})
    ran = _run(wrong)
    assert ran.code == 1 and "frontend=success (expected skipped" in ran.stdout, ran.stdout


def test_failed_cancelled_or_missing_scheduled_jobs_are_rejected() -> None:
    for result in ("failure", "cancelled", "skipped"):
        ran = _run(_needs("selected", results={"frontend": result}))
        assert ran.code == 1 and f"frontend={result}" in ran.stdout, (result, ran.stdout)
    missing = _needs("selected")
    del missing["backend-test"]
    ran = _run(missing)
    assert ran.code == 1 and "backend-test=missing" in ran.stdout, ran.stdout


def test_backend_mode_expectations_and_floor_are_strict() -> None:
    for mode, job, result in (
        ("selected", "backend-test", "skipped"),
        ("selected", "backend-fallback", "success"),
        ("fallback", "backend-fallback", "skipped"),
        ("doc-only", "backend-test", "success"),
        ("selected", "backend-floor", "failure"),
    ):
        ran = _run(_needs(mode, results={job: result}))
        assert ran.code == 1 and f"{job}={result}" in ran.stdout, (mode, job, ran.stdout)
