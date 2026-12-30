"""Edition response contract projections: drift gate, consumer compile and no hand mirror."""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for _path in (str(ROOT), str(ROOT / "scripts"), str(ROOT / "backend")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from tools import openapi_codegen  # noqa: E402  # pyrefly: ignore[missing-import]
import derive_gate  # noqa: E402  # pyrefly: ignore[missing-import]

CONTRACT = "backend/app/curated/contracts/edition_response.py"
CLIENT = "frontend/src/lib/api/generated/client.ts"
HAS_NODE_MODULES = (ROOT / "frontend/node_modules").is_dir()
HAS_APP_TYPES = (ROOT / "frontend/node_modules/$app").is_dir()
WIRE_EXPORTS = (
    "EditionDetailResponse",
    "EditionPreviewResponse",
    "EditionItemEntry",
    "EditionSummary",
    "EditionListResponse",
    "ComposeJobResponse",
    "EditionCutEntry",
    "EditionCutsResponse",
    "EditionLookupResponse",
    "EditionWhyResponse",
    "EditionVerifyResponse",
    "EditionProvenanceResponse",
)
MIGRATED_CONSUMERS = (
    "frontend/src/lib/paper/types.ts",
    "frontend/src/lib/layout/adapt.ts",
    "frontend/src/lib/server/editions.ts",
    "frontend/src/routes/archive/+page.server.ts",
    "frontend/src/routes/sources/+page.server.ts",
)


def _baseline_openapi() -> str:
    from app.export_openapi import build_spec, render

    return render(build_spec())


def projection_tree(tmp_path: Path, *, frontend: bool = False) -> Path:
    root = tmp_path / "tree"
    ignore = shutil.ignore_patterns("__pycache__")
    for rel in ("backend/app", "plugins", "scripts", "tools", "harness"):
        shutil.copytree(ROOT / rel, root / rel, ignore=ignore)
    (root / "openapi.json").write_text(_baseline_openapi(), encoding="utf-8")
    client = root / CLIENT
    client.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / CLIENT, client)
    if frontend:
        shutil.copytree(
            ROOT / "frontend",
            root / "frontend",
            ignore=shutil.ignore_patterns("node_modules", "build", ".svelte-kit"),
            dirs_exist_ok=True,
        )
        source_modules = ROOT / "frontend/node_modules"
        modules = root / "frontend/node_modules"
        modules.mkdir()
        for entry in source_modules.iterdir():
            if entry.name == "$app":
                shutil.copytree(entry, modules / entry.name)
            else:
                (modules / entry.name).symlink_to(entry, target_is_directory=entry.is_dir())
    return root


def _temp_export(root: Path) -> None:
    env = {**os.environ, "PYTHONPATH": str(root / "backend")}
    done = proc.run(
        [
            sys.executable,
            "-c",
            "from app.export_openapi import main; main()",
        ],
        cwd=root,
        timeout=120,
        env=env,
    )
    assert done.code == 0, str(done.stderr) + str(done.stdout)


def _temp_gate(root: Path) -> tuple[str, str]:
    env = {**os.environ, "PYTHONPATH": f"{root}{os.pathsep}{root / 'backend'}"}
    code = (
        "import json; from pathlib import Path; from tools import openapi_codegen; "
        "state, detail = openapi_codegen.disposition(Path.cwd(), integration=True); "
        "print(json.dumps({'state': state, 'detail': detail}))"
    )
    done = proc.run([sys.executable, "-c", code], cwd=root, timeout=120, env=env)
    assert done.code == 0, str(done.stderr) + str(done.stdout)
    data = json.loads(str(done.stdout).strip().splitlines()[-1])
    return data["state"], data["detail"]


def test_a_seeded_edition_contract_field_makes_the_openapi_drift_gate_stale(
    tmp_path: Path,
) -> None:
    root = projection_tree(tmp_path)
    state, detail = openapi_codegen.disposition(root, integration=True)
    if derive_gate.requested_mode() == "source":
        if state != "fresh":
            assert state == "stale" and "client.ts is stale" in detail, detail
    else:
        assert state == "fresh", detail
    source = root / CONTRACT
    text = source.read_text(encoding="utf-8")
    anchor = "    paper_generation: int = 0\n"
    assert text.count(anchor) == 1
    source.write_text(
        text.replace(anchor, anchor + '    seeded_projection_field: str = ""\n'),
        encoding="utf-8",
    )
    state, detail = _temp_gate(root)
    assert state == "stale", detail
    assert "openapi.json is stale" in detail
    assert "seeded_projection_field" in detail


def test_a_seeded_edition_field_rename_reds_consumer_compile_after_regeneration(
    tmp_path: Path,
) -> None:
    if not HAS_NODE_MODULES or not HAS_APP_TYPES:
        pytest.skip("frontend/node_modules is absent; run the compile witness where npm check runs")
    root = projection_tree(tmp_path, frontend=True)
    env = {**os.environ, "CI": "1"}

    def check():
        return proc.run(["npm", "run", "check"], cwd=root / "frontend", timeout=600, env=env)

    baseline = check()
    assert baseline.code == 0, baseline.stdout + baseline.stderr
    source = root / CONTRACT
    text = source.read_text(encoding="utf-8")
    class_anchor = "class EditionItemEntry(EditionResponseModel):\n"
    assert text.count(class_anchor) == 1
    start = text.index(class_anchor)
    body = text[start:]
    body_anchor = "    section_key: str\n    position: int\n"
    assert body.count(body_anchor) == 1
    seeded_body = body.replace(body_anchor, "    section_key_seeded: str\n    position: int\n", 1)
    source.write_text(text[:start] + seeded_body, encoding="utf-8")
    _temp_export(root)
    generated = proc.run(
        [
            "npx",
            "-y",
            "openapi-typescript@7.13.0",
            "../openapi.json",
            "-o",
            "src/lib/api/generated/client.ts",
        ],
        cwd=root / "frontend",
        timeout=180,
    )
    assert generated.code == 0, generated.stdout + generated.stderr
    seeded = check()
    combined = seeded.stdout + seeded.stderr
    plain = re.sub(r"\x1b\[[0-9;]*m", "", combined)
    assert seeded.code != 0, combined
    assert "svelte-check found" in plain and "Error:" in plain, plain
    assert "section_key" in plain, plain


def test_frontend_consumers_use_generated_edition_schemas_without_a_hand_mirror() -> None:
    assert not (ROOT / "frontend/src/lib/api/editions.ts").exists()
    for path in ROOT.joinpath("frontend/src").rglob("*"):
        if path.suffix not in (".ts", ".svelte") or "generated" in path.parts:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for name in WIRE_EXPORTS:
            assert f"export interface {name}" not in text, (path, name)
            assert f"export type {name} =" not in text, (path, name)
        assert not re.search(r"from\s+['\"][^'\"]*api/editions['\"]", text), path
    paper = (ROOT / "frontend/src/lib/paper/types.ts").read_text(encoding="utf-8")
    for name in ("ComposeJobResponse", "EditionSummary", "EditionListResponse"):
        assert f"export type {name}" not in paper


def test_migrated_edition_consumers_read_no_cross_tree_source() -> None:
    for rel in MIGRATED_CONSUMERS:
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert "backend/" not in text, rel
        assert "app.curated" not in text, rel
        assert "openapi.json" not in text, rel
