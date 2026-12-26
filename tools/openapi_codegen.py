"""Fail-closed openapi/client freshness gate for integration, wave and land tips.

`openapi.json` and `frontend/src/lib/api/generated/client.ts` are manifest codegen artifacts owned
by integration/wave (`make docs-openapi` writes the pair, `make docs-drift` is the CI check). A
source PR never commits them: source-mode tests assert the ownership/deferral contract and record
explicit UNKNOWN rather than grading exact bytes. Integration must regenerate the pair with the
manifest writer and fail closed: exit 0 fresh/regenerated, exit 1 stale, exit 2 NOT MEASURED when
the writer fails, is offline/times out, or the manifest ownership moved. It follows the same
integration-freshness pattern as the schema-doc gate; it is wired into `derive_manifest` check /
commit and `rederive` so wave, land-train, land-check and prepush see one verdict.
"""

from __future__ import annotations

import difflib
import shlex
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "backend"), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

GREEN, STALE, NOT_MEASURED = 0, 1, 2
OPENAPI_JSON = "openapi.json"
API_CLIENT = "frontend/src/lib/api/generated/client.ts"
PATHS = (OPENAPI_JSON, API_CLIENT)
OWNER = "integration/wave"
WRITER = "make docs-openapi"
CHECK = "make docs-drift"


def _manifest() -> Any:
    import derive_manifest  # pyrefly: ignore[missing-import] - the manifest owns ownership

    return derive_manifest


def owner_problems(root: Path = ROOT) -> list[str]:
    """Bind the gate to the manifest's integration codegen owner; moved ownership refuses."""
    manifest = _manifest()
    problems: list[str] = []
    for path in PATHS:
        owner = manifest.owner_for(path)
        if owner is None:
            problems.append(f"{path}: no manifest owner")
            continue
        if owner.ownership_class != manifest.CODEGEN:
            problems.append(f"{path}: class is {owner.ownership_class}, not {manifest.CODEGEN}")
        if owner.owner != OWNER:
            problems.append(f"{path}: owner is {owner.owner!r}, not {OWNER!r}")
        if owner.writer != WRITER or owner.refresh != WRITER:
            problems.append(f"{path}: writer/refresh is not {WRITER!r}")
        if owner.check != CHECK:
            problems.append(f"{path}: check is {owner.check!r}, not {CHECK!r}")
    return problems


def writer_argv(root: Path = ROOT) -> list[str] | None:
    """The manifest's codegen refresh command, read rather than re-spelled."""
    manifest = _manifest()
    row = next((one for one in manifest.OWNERSHIP if one.ownership_class == manifest.CODEGEN), None)
    if row is None or not row.refresh:
        return None
    return shlex.split(row.refresh)


def source_mode() -> bool:
    """Source gates set `DERIVED_GATE_MODE=source`; direct tools/tests default integration."""
    from derive_gate import integration_mode  # pyrefly: ignore[missing-import]

    return not integration_mode()


def stale_report(committed: str, fresh: str) -> str:
    """The first 24 lines of the byte drift plus the command that fixes it."""
    diff = difflib.unified_diff(
        committed.splitlines(),
        fresh.splitlines(),
        "committed/openapi.json",
        "regenerated",
        n=1,
        lineterm="",
    )
    return (
        "openapi.json is stale: a schema change landed without regenerating the pair.\n"
        + "\n".join(list(diff)[:24])
        + "\n\nFix: uv run python backend/app/export_openapi.py,"
        " regenerate the client, commit both."
    )


def _snapshot(root: Path) -> tuple[str, str, list[str]]:
    from app.export_openapi import build_spec, render

    spec = build_spec()
    fresh = render(spec)
    path = root / OPENAPI_JSON
    committed = path.read_text(encoding="utf-8") if path.is_file() else ""
    schemas = spec.get("components", {}).get("schemas") or {}
    names: list[str] = list(schemas)
    for schema in schemas.values():
        for member in (schema.get("enum") or []) if isinstance(schema, dict) else []:
            if isinstance(member, str):
                names.append(member)
    client_path = root / API_CLIENT
    client = client_path.read_text(encoding="utf-8") if client_path.is_file() else ""
    missing = sorted({name for name in names if name not in client})
    return committed, fresh, missing


def source_edit_problems(root: Path = ROOT) -> list[str]:
    """In source mode a PR may not change integration-owned openapi/client vs its base."""
    import os

    from tools.test_visibility import proc

    base = os.environ.get("DERIVED_GATE_BASE")
    if not base:
        return []
    problems: list[str] = []
    for rel in PATHS:
        done = proc.run(("git", "show", f"{base}:{rel}"), cwd=root, timeout=60)
        before = str(done.stdout) if done.code == 0 else None
        path = root / rel
        current = path.read_text(encoding="utf-8") if path.is_file() else None
        if before != current:
            problems.append(
                f"{rel}: changed by a source PR against base {base[:12]}; revert it and let "
                "integration/wave regenerate"
            )
    return problems


def disposition(root: Path = ROOT, *, integration: bool | None = None) -> tuple[str, str]:
    """Offline verdict without the network: fresh, stale, deferred (source) or blocked."""
    if integration is None:
        integration = not source_mode()
    manifest_issues = owner_problems(root)
    if manifest_issues:
        return "blocked", "[openapi] NOT MEASURED: ownership moved: " + "; ".join(manifest_issues)
    if not integration:
        edits = source_edit_problems(root)
        if edits:
            return "blocked", "[openapi] source PR changed integration-owned path: " + "; ".join(
                edits
            )
    committed, fresh, missing = _snapshot(root)
    parts: list[str] = []
    if committed != fresh:
        parts.append(stale_report(committed, fresh))
    if missing:
        parts.append(
            "client.ts is stale: the spec declares names it does not carry\n"
            f"  missing ({len(missing)}): {', '.join(missing[:12])}\n"
            "Fix: make docs-drift (regenerates both), then commit the pair."
        )
    if integration:
        if parts:
            return "stale", "[openapi] stale: " + "\n".join(parts)
        return "fresh", "[openapi] openapi.json and client.ts up to date"
    if parts:
        return "deferred", (
            "[openapi] UNKNOWN: openapi/client freshness deferred to integration/wave "
            f"(owner {OWNER}, check {CHECK}, refresh {WRITER}); source PRs never commit derived "
            "openapi/client; integration/land must regenerate and fail closed.\n" + "\n".join(parts)
        )
    return "fresh", "[openapi] openapi.json and client.ts up to date (source mode, exact match)"


def _read_bytes(path: Path) -> bytes | None:
    return path.read_bytes() if path.is_file() else None


def _restore(root: Path, saved: dict[str, bytes | None]) -> None:
    for rel, data in saved.items():
        path = root / rel
        if data is None:
            if path.exists():
                path.unlink()
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)


def _tail(ran: Any) -> str:
    text = str(getattr(ran, "stderr", "") or "") + "\n" + str(getattr(ran, "stdout", "") or "")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines[-1][:200] if lines else ""


def run(root: Path = ROOT, *, check: bool = True, runner: Any = None) -> tuple[int, str]:
    """Regenerate the pair with the manifest writer; check compares read-only; fail closed."""
    manifest_issues = owner_problems(root)
    if manifest_issues:
        return NOT_MEASURED, "[openapi] NOT MEASURED: ownership moved: " + "; ".join(
            manifest_issues
        )
    argv = writer_argv(root)
    if not argv:
        return NOT_MEASURED, "[openapi] NOT MEASURED: manifest has no codegen writer"
    from tools.test_visibility import proc

    execute = proc.run if runner is None else runner
    saved = {rel: _read_bytes(root / rel) for rel in PATHS}
    try:
        ran = execute(tuple(argv), cwd=root, timeout=300)
    except Exception as exc:
        _restore(root, saved)
        return NOT_MEASURED, f"[openapi] NOT MEASURED: writer failed ({type(exc).__name__}): {exc}"
    if int(getattr(ran, "code", 1)) != 0:
        _restore(root, saved)
        code = getattr(ran, "code", 1)
        tail = _tail(ran)
        detail = f"[openapi] NOT MEASURED: {' '.join(argv)} exited {code}"
        return NOT_MEASURED, detail + (f": {tail}" if tail else "")
    produced = {rel: _read_bytes(root / rel) for rel in PATHS}
    absent = [rel for rel, data in produced.items() if data is None]
    if absent:
        _restore(root, saved)
        return NOT_MEASURED, "[openapi] NOT MEASURED: writer produced no " + ", ".join(absent)
    changed = [rel for rel in PATHS if produced[rel] != saved[rel]]
    if check:
        _restore(root, saved)
        if changed:
            return STALE, (
                "[openapi] stale: "
                + ", ".join(changed)
                + f" differ from the manifest writer `{' '.join(argv)}`; run `make docs-openapi` "
                "and commit the pair"
            )
        return GREEN, "[openapi] openapi.json and client.ts up to date"
    if changed:
        return GREEN, "[openapi] regenerated " + ", ".join(changed) + f" via `{' '.join(argv)}`"
    return GREEN, "[openapi] openapi.json and client.ts up to date"


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="compare read-only; exit 1 on stale")
    args = parser.parse_args(argv)
    code, detail = run(ROOT, check=args.check)
    print(detail, file=sys.stdout if code == 0 else sys.stderr)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
