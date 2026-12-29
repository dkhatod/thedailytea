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


def test_cache_env_action_re_exports_only_the_runtime_cache_variables() -> None:
    action = _yaml(CACHE_ACTION / "action.yml")
    assert action["runs"]["using"] == "node20"
    assert action["runs"]["main"] == "index.js"
    script = (CACHE_ACTION / "index.js").read_text(encoding="utf-8")
    for name in (
        "ACTIONS_RUNTIME_TOKEN",
        "ACTIONS_CACHE_URL",
        "ACTIONS_RESULTS_URL",
        "ACTIONS_CACHE_SERVICE_V2",
        "ACTIONS_CACHE_MODE",
    ):
        assert name in script, name
    assert "GITHUB_ENV" in script
    assert "console.log(names.join" in script
    assert "process.env[name]" in script


def test_docker_boot_enables_buildkit_gha_cache_through_the_local_action() -> None:
    workflow = _yaml(VERIFY)
    docker = workflow["jobs"]["docker-boot"]
    env = docker.get("env") or {}
    assert env.get("COMPOSE_FILE") == "compose.yaml:.github/compose-ci-cache.yaml"
    assert "INSTALL_STEALTH" not in env
    steps = docker["steps"]
    names = [str(step.get("name") or "") for step in steps]
    uses = [str(step.get("uses") or "") for step in steps]
    assert uses.count("./.github/actions/export-cache-env") == 1
    export_at = uses.index("./.github/actions/export-cache-env")
    assert steps[export_at].get("if") == "steps.gate.outputs.skip != 'true'"
    assert export_at < names.index("Build images (migrate and app profiles)")
    overlay = _yaml(CACHE_OVERLAY)
    services = overlay["services"]
    for service in ("migrate", "api", "worker", "web"):
        scope = "tdt-web-boot" if service == "web" else "tdt-backend-boot"
        build = services[service]["build"]
        assert build["cache_from"] == [f"type=gha,scope={scope},ignore-error=true"], service
        assert build["cache_to"] == [f"type=gha,mode=max,scope={scope},ignore-error=true"], service
    raw = VERIFY.read_text(encoding="utf-8")
    docker_section = raw[raw.index("  docker-boot:") : raw.index("  env-matrix:")]
    assert "INSTALL_STEALTH" not in docker_section
    assert "type=gha" not in raw
    assert "cache_from" not in COMPOSE.read_text(encoding="utf-8")
    assert workflow.get("permissions") == {"contents": "read"}
    assert "docker login" not in raw and "registry" not in docker_section
    tooling = (ROOT / "docs" / "tooling.md").read_text(encoding="utf-8")
    assert "COMPOSE_FILE=compose.yaml:.github/compose-ci-cache.yaml" in tooling
    assert "node actions receive" in tooling
    assert "warm-cache markers are not yet observed" in tooling
