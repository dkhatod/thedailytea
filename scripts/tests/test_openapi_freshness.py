"""Openapi/client integration freshness: source defers, integration/wave/land fail closed."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
for _path in (str(SCRIPTS), str(REPO)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import derive_gate  # noqa: E402  # pyrefly: ignore[missing-import]
import derive_manifest  # noqa: E402  # pyrefly: ignore[missing-import]
import land_check  # noqa: E402  # pyrefly: ignore[missing-import]
import rederive  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]
from tools import openapi_codegen  # noqa: E402  # pyrefly: ignore[missing-import]


def _ran(code: int, argv: tuple[object, ...] = ()) -> Ran:
    return Ran(code, "", "", tuple(str(one) for one in argv))


def _counting_gate(result: int, seen: list[bool]):
    def gate(root: Path, *, write: bool) -> int:
        seen.append(write)
        return result

    return gate


def test_source_gate_defers_openapi_codegen_without_running_a_writer(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert "openapi codegen" not in derive_gate._checks(derive_gate.ROOT, None)
    monkeypatch.setattr(derive_manifest, "manifest_problems", lambda root=None: [])

    def boom(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("the source gate must not run the integration openapi writer")

    monkeypatch.setattr(openapi_codegen, "run", boom)
    monkeypatch.setattr(derive_gate, "_checks", lambda root, base: {})
    assert derive_gate.source_checks(derive_gate.ROOT, None) == 0
    out = capsys.readouterr().out
    assert "deferred to integration/wave" in out and "openapi codegen" in out


def test_manifest_check_includes_openapi_codegen_and_propagates_failures(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(derive_manifest, "manifest_problems", lambda root=None: [])
    monkeypatch.setattr(rederive, "_clean", lambda root: True)
    for name in (
        "_docs_check",
        "_script_count_check",
        "_reachable_check",
        "_report_check",
        "_stamps_check",
    ):
        monkeypatch.setattr(derive_manifest, name, lambda *args, **kwargs: 0)
    monkeypatch.setattr(derive_manifest, "_schema_doc", lambda *args, **kwargs: 0)
    for code in (1, 2):
        seen: list[bool] = []
        monkeypatch.setattr(derive_manifest, "_openapi_codegen", _counting_gate(code, seen))
        assert derive_manifest.check(Path(".")) == code
        assert seen == [False], "check must use the read-only path"
    monkeypatch.setattr(derive_manifest, "_openapi_codegen", lambda root, write: 0)
    assert derive_manifest.check(Path(".")) == 0


def test_manifest_commit_runs_openapi_writer_and_stops_not_measured(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(derive_manifest, "manifest_problems", lambda root=None: [])
    monkeypatch.setattr(derive_manifest, "_status", lambda root: ([], ""))
    for name in ("_docs", "_script_count", "_reachable", "_report", "_stamps"):
        monkeypatch.setattr(rederive, name, lambda *args, **kwargs: 0)
    seen: list[bool] = []

    def gate(root: Path, *, write: bool) -> int:
        seen.append(write)
        return 2

    monkeypatch.setattr(derive_manifest, "_openapi_codegen", gate)
    monkeypatch.setattr(derive_manifest, "_schema_doc", lambda root, write: 0)
    assert derive_manifest.commit(tmp_path) == 2
    assert seen == [True], "commit must regenerate the pair through the manifest writer"


def test_rederive_writer_flow_includes_openapi_and_propagates_not_measured(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(rederive, "_clean", lambda root: True)
    for name in ("_docs", "_script_count", "_reachable", "_report", "_stamps"):
        monkeypatch.setattr(rederive, name, lambda *args, **kwargs: 0)
    monkeypatch.setattr(rederive, "_openapi_codegen", lambda root: 0)
    monkeypatch.setattr(rederive, "_schema_doc", lambda root: 0)
    assert rederive.main([], root=tmp_path) == 0
    monkeypatch.setattr(rederive, "_openapi_codegen", lambda root: 2)
    assert rederive.main([], root=tmp_path) == 2


def test_land_check_integration_pins_fails_closed_on_stale_and_not_measured_openapi(
    tmp_path: Path,
) -> None:
    calls: list[tuple[str, ...]] = []
    sha = "a" * 40

    def fake(code: int):
        def run(argv, *, cwd=None, env=None, timeout=None):
            argv_t = tuple(str(one) for one in argv)
            if argv_t[0] == "git":
                if argv_t[1:3] == ("status", "--porcelain"):
                    return _ran(0, argv_t)
                if argv_t[1:3] == ("diff", "--name-only"):
                    return _ran(0, argv_t)
            if "rederive.py" in " ".join(argv_t):
                calls.append(argv_t)
                return _ran(code, argv_t)
            raise AssertionError(argv_t)

        return run

    for code in (1, 2):
        calls.clear()
        got, detail = land_check.pins(tmp_path, fake(code), source=False, base=sha)
        assert got == code and f"rederive exited {code}" in detail
        assert "--source-check" not in calls[0], "integration pins runs the exact rederive"

    def source_run(argv, *, cwd=None, env=None, timeout=None):
        argv_t = tuple(str(one) for one in argv)
        assert "--source-check" in argv_t, argv_t
        assert (env or {}).get(derive_gate.MODE_ENV) == "source"
        return _ran(0, argv_t)

    got, detail = land_check.pins(tmp_path, source_run, source=True, base=sha)
    assert got == 0
