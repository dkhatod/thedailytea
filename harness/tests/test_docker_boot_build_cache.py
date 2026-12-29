"""Docker-boot's default stealth image must stay cacheable without weakening its smoke.

The post-opt-out K13 receipt 52409920371 at 319f278d6 built the default stealth backend
image three times (migrate/api/worker), installed the extra after the source copy, and
started the apt/browser layers behind a source-dependent COPY, so a fresh runner repeated
the full 146 s build and exported ~2 GB three times. These tests pin the smallest CI
delivery shape that keeps stealth on by default and the opt-out lean.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
DOCKERFILE = ROOT / "backend" / "Dockerfile"
COMPOSE = ROOT / "compose.yaml"
VERIFY = ROOT / ".github" / "workflows" / "verify.yml"
CACHE_OVERLAY = ROOT / ".github" / "compose-ci-cache.yaml"


def _yaml(path: Path) -> dict[str, Any]:
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(loaded, dict), f"{path} is not a mapping"
    return loaded


def _dockerfile() -> str:
    return DOCKERFILE.read_text(encoding="utf-8")


def _stage(text: str, name: str) -> str:
    marker = f" AS {name}\n"
    start = text.index(marker)
    start = text.rfind("FROM ", 0, start)
    following = text.find("\nFROM ", start + 1)
    return text[start:] if following == -1 else text[start:following]


def test_compose_runs_one_shared_backend_image_for_migrate_api_and_worker() -> None:
    services = _yaml(COMPOSE)["services"]
    tags = [services[name].get("image") for name in ("migrate", "api", "worker")]
    assert all(isinstance(tag, str) and tag for tag in tags), tags
    assert len(set(tags)) == 1, tags
    assert tags[0] != services["web"].get("image")


def test_dockerfile_puts_shared_stealth_layers_before_source_and_keeps_opt_out_lean() -> None:
    text = _dockerfile()
    deps = _stage(text, "deps")
    runtime = _stage(text, "runtime")
    assert "ARG INSTALL_STEALTH=1" in deps
    assert "COPY pyproject.toml uv.lock ./" in deps
    assert "--no-install-project --extra stealth" in deps
    assert "uv sync --frozen --no-dev --no-install-project;" in deps
    assert "COPY backend/" not in deps
    assert "COPY --from=deps /opt/venv /opt/venv" in runtime
    assert "/app/.venv" not in text
    apt = runtime.index("playwright install-deps chromium")
    browser = runtime.index("playwright install chromium --no-shell")
    fetch_script = runtime.index("COPY scripts/fetch_core_models.py ./scripts/")
    fetch_run = runtime.index("python scripts/fetch_core_models.py")
    source = runtime.index("COPY backend/ ./backend/")
    assert apt < browser < fetch_script < fetch_run < source, (
        apt,
        browser,
        fetch_script,
        fetch_run,
        source,
    )
    assert runtime.index("COPY --from=build") > source
    assert 'if [ "$INSTALL_STEALTH" = "1" ]' in runtime
    assert "playwright install chromium --no-shell" in runtime
    assert "install-deps chromium" in runtime
    assert text.count("ARG INSTALL_STEALTH=1") == 2
    assert "--no-shell" in text


def test_dockerfile_build_stage_reinstalls_project_with_the_same_extra_guard() -> None:
    build = _stage(_dockerfile(), "build")
    assert "FROM deps AS build" in build
    assert "COPY backend/ ./backend/" in build
    assert "COPY README.md ./README.md" in build
    assert "--no-dev --extra stealth" in build
    assert "uv sync --frozen --no-dev;" in build
    assert 'if [ "$INSTALL_STEALTH" = "1" ]' in build


def test_docker_boot_uses_ci_only_gha_build_cache_overlay_without_credentials() -> None:
    workflow = _yaml(VERIFY)
    docker = workflow["jobs"]["docker-boot"]
    env = docker.get("env") or {}
    compose_file = env.get("COMPOSE_FILE")
    assert compose_file == "compose.yaml:.github/compose-ci-cache.yaml", compose_file
    assert "INSTALL_STEALTH" not in env
    assert CACHE_OVERLAY.is_file(), CACHE_OVERLAY
    overlay = _yaml(CACHE_OVERLAY)
    assert set(overlay.get("services") or {}) == {"migrate", "api", "worker", "web"}
    backend_scopes = set()
    for name in ("migrate", "api", "worker", "web"):
        build = (overlay["services"][name] or {}).get("build") or {}
        assert set(build) == {"cache_from", "cache_to"}, (name, build)
        assert build["cache_from"] == [
            "type=gha,scope=tdt-backend-boot" if name != "web" else "type=gha,scope=tdt-web-boot"
        ]
        assert build["cache_to"] == [
            (
                "type=gha,mode=min,scope=tdt-backend-boot,ignore-error=true"
                if name != "web"
                else "type=gha,mode=min,scope=tdt-web-boot,ignore-error=true"
            )
        ]
        if name != "web":
            backend_scopes.add(str(build["cache_from"]))
    assert len(backend_scopes) == 1
    serialized = str(overlay)
    for forbidden in ("registry", "username", "password", "token", "secret"):
        assert forbidden not in serialized.lower(), forbidden
    assert workflow.get("permissions") == {"contents": "read"}
    jobs = workflow["jobs"]
    raw = VERIFY.read_text(encoding="utf-8")
    docker_section = raw[raw.index("  docker-boot:") : raw.index("  env-matrix:")]
    assert "INSTALL_STEALTH" not in docker_section
    assert "compose-ci-cache.yaml" not in str(
        {name: spec for name, spec in jobs.items() if name != "docker-boot"}
    )
