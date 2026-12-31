"""Docker-boot's default stealth image keeps shared layers, lean opt-out and no cache tax.

The post-opt-out K13 receipt 52409920371 at 319f278d6 built the default stealth backend
image three times (migrate/api/worker), installed the extra after the source copy, and
started the apt/browser layers behind a source-dependent COPY, so a fresh runner repeated
the full 146 s build and exported ~2 GB three times. These tests pin the smallest CI
delivery shape that keeps stealth on by default, the opt-out lean and docker-boot cache-free
after the exact-head mode=max GHA cache export penalty in run 52444539220. The doc assertion
pins the stable decision and historical run pointer; ephemeral timings stay in the run log
and Git history rather than in pinned prose.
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
CACHE_ACTION = ROOT / ".github" / "actions" / "export-cache-env"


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


APT_CHROMIUM_DEPS = (
    "fonts-noto-color-emoji fonts-unifont libfontconfig1 libfreetype6 xfonts-scalable "
    "fonts-liberation fonts-ipafont-gothic fonts-wqy-zenhei fonts-tlwg-loma-otf "
    "fonts-freefont-ttf libasound2 libatk-bridge2.0-0 libatk1.0-0 libatspi2.0-0 libcairo2 "
    "libcups2 libdbus-1-3 libdrm2 libgbm1 libglib2.0-0 libnspr4 libnss3 libpango-1.0-0 "
    "libx11-6 libxcb1 libxcomposite1 libxdamage1 libxext6 libxfixes3 libxkbcommon0 libxrandr2"
)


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
    apt = runtime.index("apt-get update")
    apt_install = runtime.index("apt-get install -y --no-install-recommends")
    assert apt_install - apt < 200, "apt-get update and install are one guarded command"
    copy_venv = runtime.index("COPY --from=deps /opt/venv /opt/venv")
    apt_block = runtime[apt:copy_venv]
    assert all(pkg in apt_block.split() for pkg in APT_CHROMIUM_DEPS.split())
    assert "xvfb" not in apt_block.split(), (
        "headed-only display server and its libgl/libllvm chain stay out"
    )
    assert "playwright install-deps chromium" not in runtime
    browser = runtime.index("playwright install chromium --no-shell")
    fetch_script = runtime.index("COPY scripts/fetch_core_models.py ./scripts/")
    fetch_run = runtime.index("python scripts/fetch_core_models.py")
    source = runtime.index("COPY backend/ ./backend/")
    assert apt < copy_venv < browser < fetch_script < fetch_run < source, (
        apt,
        copy_venv,
        browser,
        fetch_script,
        fetch_run,
        source,
    )
    assert runtime.index("COPY --from=build") > source
    assert 'if [ "$INSTALL_STEALTH" = "1" ]' in runtime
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


def test_docker_boot_stays_cache_free_after_the_measured_cold_cache_export_penalty() -> None:
    workflow = _yaml(VERIFY)
    docker = workflow["jobs"]["docker-boot"]
    env = docker.get("env") or {}
    assert "COMPOSE_FILE" not in env
    assert "INSTALL_STEALTH" not in env
    steps = docker["steps"]
    names = [str(step.get("name") or "") for step in steps]
    uses = [str(step.get("uses") or "") for step in steps]
    assert "Export cache runtime env" not in names
    assert not any("export-cache-env" in use for use in uses)
    assert not CACHE_OVERLAY.exists(), CACHE_OVERLAY
    assert not CACHE_ACTION.exists(), CACHE_ACTION
    raw = VERIFY.read_text(encoding="utf-8")
    docker_section = raw[raw.index("  docker-boot:") : raw.index("  env-matrix:")]
    assert "COMPOSE_FILE" not in docker_section
    assert "type=gha" not in raw
    assert "cache_from" not in COMPOSE.read_text(encoding="utf-8")
    assert workflow.get("permissions") == {"contents": "read"}
    assert "docker login" not in raw and "registry" not in docker_section
    tooling = (ROOT / "docs" / "tooling.md").read_text(encoding="utf-8")
    assert "COMPOSE_FILE=compose.yaml:.github/compose-ci-cache.yaml" not in tooling
    assert "`docker-boot` stays cache-free" in tooling
    assert "52444539220" in tooling
