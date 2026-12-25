"""Openapi freshness gate: stale fails, fresh passes, source defers with UNKNOWN."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import derive_manifest  # noqa: E402  # pyrefly: ignore[missing-import] - manifest owner
from tools import openapi_codegen  # noqa: E402
from tools.test_visibility.proc import Ran  # noqa: E402

from app.export_openapi import build_spec, render  # noqa: E402

OPENAPI = "openapi.json"
CLIENT = "frontend/src/lib/api/generated/client.ts"


def _tree(root: Path, spec: str, client: str) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / OPENAPI).write_text(spec, encoding="utf-8")
    client_path = root / CLIENT
    client_path.parent.mkdir(parents=True, exist_ok=True)
    client_path.write_text(client, encoding="utf-8")
    return root


def _writer(root: Path, spec: str, client: str, *, code: int = 0):
    def run(argv: tuple[str, ...], *, cwd: Path, timeout: float) -> Ran:
        if code != 0:
            return Ran(code, "", "npx offline", argv)
        (root / OPENAPI).write_text(spec, encoding="utf-8")
        (root / CLIENT).write_text(client, encoding="utf-8")
        return Ran(0, "written", "", argv)

    return run


def _declared_names(spec: dict) -> list[str]:
    schemas = spec.get("components", {}).get("schemas") or {}
    names = list(schemas)
    for schema in schemas.values():
        for member in (schema.get("enum") or []) if isinstance(schema, dict) else []:
            if isinstance(member, str):
                names.append(member)
    return names


def test_exact_check_passes_a_fresh_pair_and_reds_a_stale_pair_read_only(tmp_path: Path) -> None:
    fresh = _tree(tmp_path / "fresh", "fresh-spec\n", "fresh-client\n")
    code, detail = openapi_codegen.run(
        fresh, check=True, runner=_writer(fresh, "fresh-spec\n", "fresh-client\n")
    )
    assert code == 0 and "up to date" in detail

    stale = _tree(tmp_path / "stale", "old-spec\n", "old-client\n")
    code, detail = openapi_codegen.run(
        stale, check=True, runner=_writer(stale, "new-spec\n", "new-client\n")
    )
    assert code == 1 and "stale" in detail and OPENAPI in detail and CLIENT in detail
    assert (stale / OPENAPI).read_text(encoding="utf-8") == "old-spec\n"
    assert (stale / CLIENT).read_text(encoding="utf-8") == "old-client\n"


def test_writer_failure_or_offline_is_exit_2_not_measured_and_restores_the_pair(
    tmp_path: Path,
) -> None:
    root = _tree(tmp_path, "old-spec\n", "old-client\n")
    for check in (True, False):
        code, detail = openapi_codegen.run(
            root, check=check, runner=_writer(root, "new", "new", code=2)
        )
        assert code == 2 and "NOT MEASURED" in detail and "npx offline" in detail
        assert (root / OPENAPI).read_text(encoding="utf-8") == "old-spec\n"
        assert (root / CLIENT).read_text(encoding="utf-8") == "old-client\n"


def test_write_mode_regenerates_the_pair_from_the_manifest_writer(tmp_path: Path) -> None:
    root = _tree(tmp_path, "old-spec\n", "old-client\n")
    code, detail = openapi_codegen.run(
        root, check=False, runner=_writer(root, "new-spec\n", "new-client\n")
    )
    assert code == 0 and "regenerated" in detail
    assert (root / OPENAPI).read_text(encoding="utf-8") == "new-spec\n"
    assert (root / CLIENT).read_text(encoding="utf-8") == "new-client\n"


def test_moved_manifest_ownership_refuses_before_running_the_writer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _tree(tmp_path, "old-spec\n", "old-client\n")
    monkeypatch.setattr(derive_manifest, "owner_for", lambda path: None)

    def boom(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("moved ownership must refuse before any writer runs")

    code, detail = openapi_codegen.run(root, check=True, runner=boom)
    assert code == 2 and "ownership moved" in detail
    state, detail = openapi_codegen.disposition(root, integration=True)
    assert state == "blocked" and "ownership moved" in detail


def test_source_pr_cannot_edit_the_integration_owned_pair(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _tree(tmp_path, "new-spec\n", "new-client\n")
    monkeypatch.setenv("DERIVED_GATE_BASE", "b" * 40)

    def git_show(argv: tuple[str, ...], *, cwd: Path, timeout: float) -> Ran:
        assert argv[:2] == ("git", "show") and argv[2].startswith("b" * 40)
        return Ran(0, "old-spec\n", "", argv)

    monkeypatch.setattr("tools.test_visibility.proc.run", git_show)
    state, detail = openapi_codegen.disposition(root, integration=False)
    assert state == "blocked" and "changed by a source PR" in detail


def test_stale_reds_integration_and_defers_with_unknown_in_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("DERIVED_GATE_BASE", raising=False)
    stale = _tree(tmp_path / "stale", "{}", "export {};")
    state, detail = openapi_codegen.disposition(stale, integration=True)
    assert state == "stale" and "stale" in detail
    state, detail = openapi_codegen.disposition(stale, integration=False)
    assert state == "deferred" and "UNKNOWN" in detail and "integration/wave" in detail

    spec = build_spec()
    fresh = _tree(tmp_path / "fresh", render(spec), "\n".join(_declared_names(spec)))
    assert openapi_codegen.disposition(fresh, integration=True)[0] == "fresh"
    assert openapi_codegen.disposition(fresh, integration=False)[0] == "fresh"
