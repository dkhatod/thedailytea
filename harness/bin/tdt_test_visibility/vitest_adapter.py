"""Vitest adapter for `observe run`: native artifacts, discovery, manifest.

The parser in ``vitest.py`` reconciles three native artifacts under the
run dir: ``native/vitest-list.json`` (discovery owns identity),
``native/vitest.json`` and ``native/vitest.junit.xml`` (outcomes), plus
``native/vitest-observer.json`` from our reporter (skip notes, attempts).
One injected execute command produces the last three by stacking
reporters; discovery is collected before execution by running the
caller's command in ``list`` mode (see ``check_discovery``).

Discovery fragility, pinned by fixture test against vitest 5.1.2: no
reporter exposes collection as JSON or task locations (``task.location``
is null at every hook; ``vitest list --reporter=json`` still prints text
lines ``<file> > <full name>``). The list artifact is therefore parsed
from that text format and line/column are recovered by scanning the
source file for the leaf test title in quotes. The scan is a heuristic:
dynamic titles fall back to ``0:0``. Reconciliation matches on file +
full-name fingerprint, so a wrong line never fabricates a pass, but
``unit_key`` includes the scanned location, so the scan must stay
deterministic for identical sources.
"""

from __future__ import annotations

import re
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from .binding import CommandShapeError
from .common import canonical, digest_bytes, digest_file, write_json
from .options import RunOptions
from .runner_common import input_path, native_entry
from .vitest import (
    EMPTY_COUNTS,
    NATIVE_ROLES,
    command_signature,
    parse_list,
    versions_digest,
    vitest_versions,
)

__all__ = [
    "EMPTY_COUNTS",
    "CommandShapeError",
    "check_discovery",
    "configure_env",
    "execute_reporters",
    "finalize",
    "identifier",
    "injected_execute_command",
    "list_command",
    "manifest_fields",
    "native_path",
    "require_command",
    "rows_from_list_text",
    "versions",
]

REPORTER_PATH = Path(__file__).resolve().with_name("vitest_reporter.mjs")
OBSERVER_REL = "native/vitest-observer.json"
_ANSI = re.compile(r"\x1b\[[0-9;]*m")
_COVERAGE_VALUE_FLAGS = {
    "--coverage.reporter",
    "--coverage.reportsDirectory",
    "--coverage.include",
    "--coverage.exclude",
}


def _shape_error(code: str, params: dict[str, Any] | None = None) -> CommandShapeError:
    return CommandShapeError(
        code,
        reason={"kind": "command_shape", "code": code, "params": params or {}},
    )


def native_path(run_path: Path, options: RunOptions) -> Path:
    """Primary native artifact for last-pointer reporting."""
    if options.vitest_mode == "discovery":
        return run_path / "native" / "vitest-list.json"
    return run_path / "native" / "vitest.junit.xml"


def versions(cwd: Path) -> dict[str, str]:
    """Fail-soft vitest/vite/node versions (``unavailable`` per probe)."""
    return vitest_versions(cwd)


def identifier(value: str, bound_versions: dict[str, str]) -> str:
    """Fold runner versions into the binding identity, pytest-style."""
    payload = {"binding_id": value, "vitest_versions": bound_versions}
    return digest_bytes(canonical(payload).encode("utf-8"))


def manifest_fields(command: Sequence[str], bound_versions: dict[str, str]) -> dict[str, Any]:
    """Manifest slice merged over the runner-neutral base manifest."""
    return {
        "renderer": {"version": "3"},
        "vitest": {
            "versions": dict(bound_versions),
            "versions_digest": versions_digest(bound_versions),
            "command_signature": command_signature([str(token) for token in command]),
        },
        "native_files": [
            {"path": relative, "role": role} for role, relative in NATIVE_ROLES.items()
        ],
    }


def configure_env(env: dict[str, str], run_path: Path) -> None:
    """Point the injected reporter at this run's observer artifact."""
    (run_path / "native").mkdir(parents=True, exist_ok=True)
    env["TDT_VITEST_OBSERVER_PATH"] = str(run_path / OBSERVER_REL)


_OUTPUT_FILE_FLAGS = {"--outputFile", "--outputFile.json", "--outputFile.junit"}


def injected_execute_command(command: Sequence[str], run_path: Path) -> list[str]:
    """Caller command plus our reporters, minus caller output-file flags.

    Vitest 5.1.2 crashes its JSON reporter (``input.replace is not a
    function``) when ``--outputFile.json`` is given twice, so any caller
    output-file flag is dropped and ours appended last instead.
    """
    cleaned: list[str] = []
    skip_next = False
    for arg in [str(token) for token in command]:
        if skip_next:
            skip_next = False
            continue
        if arg in _OUTPUT_FILE_FLAGS:
            skip_next = True
            continue
        if any(arg.startswith(f"{flag}=") for flag in _OUTPUT_FILE_FLAGS):
            continue
        cleaned.append(arg)
    return [*cleaned, *execute_reporters(run_path)]


def execute_reporters(run_path: Path) -> list[str]:
    """Reporter flags appended to the execute command, after the caller's."""
    native = run_path / "native"
    return [
        "--reporter=json",
        f"--outputFile.json={native / 'vitest.json'}",
        "--reporter=junit",
        f"--outputFile.junit={native / 'vitest.junit.xml'}",
        f"--reporter={REPORTER_PATH}",
    ]


def _vitest_index(tokens: Sequence[str]) -> int | None:
    for index, token in enumerate(tokens):
        if Path(str(token)).name in {"vitest", "vitest.cmd", "vitest.exe"}:
            return index
    return None


def require_command(command: Sequence[str]) -> None:
    """Refuse shapes with no vitest token before anything executes."""
    if _vitest_index(command) is None:
        raise _shape_error("vitest_token_missing", {"runner": "vitest"})


def list_command(command: Sequence[str]) -> list[str]:
    """Derive the collection-only command from an execute command."""
    require_command(command)
    tokens = [str(token) for token in command]
    stripped: list[str] = []
    skip_next = False
    for arg in tokens:
        if skip_next:
            skip_next = False
            continue
        if arg == "--retry" or arg in _COVERAGE_VALUE_FLAGS:
            skip_next = True
            continue
        if arg.startswith("--retry=") or arg == "--coverage" or arg.startswith("--coverage."):
            continue
        stripped.append(arg)
    index = _vitest_index(stripped)
    assert index is not None  # require_command above found the token
    if index + 1 < len(stripped) and stripped[index + 1] == "run":
        stripped[index + 1] = "list"
    else:
        stripped.insert(index + 1, "list")
    return stripped


def rows_from_list_text(text: str, cwd: Path) -> list[dict[str, Any]]:
    """Parse `vitest list` stdout lines into discovery rows."""
    rows: list[dict[str, Any]] = []
    seen: set[tuple[str, str, int, int]] = set()
    cache: dict[Path, list[str] | None] = {}
    for raw_line in _ANSI.sub("", text).splitlines():
        line = raw_line.strip()
        file_name, separator, full_name = line.partition(" > ")
        if not separator or not full_name.strip():
            continue
        candidate = Path(file_name)
        resolved = candidate if candidate.is_absolute() else cwd / candidate
        if not resolved.is_file():
            continue
        name = full_name.strip()
        line_no, column = _scan_location(resolved, name.rpartition(">")[2].strip(), cache)
        key = (file_name, name, line_no, column)
        if key in seen:
            continue
        seen.add(key)
        rows.append(
            {
                "name": name,
                "file": file_name,
                "location": {"line": line_no, "column": column},
            }
        )
    return rows


def _scan_location(path: Path, leaf: str, cache: dict[Path, list[str] | None]) -> tuple[int, int]:
    """First quoted leaf-title occurrence as (line, column), else (0, 0)."""
    if not leaf:
        return 0, 0
    if path not in cache:
        try:
            cache[path] = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            cache[path] = None
    lines = cache[path]
    if lines is None:
        return 0, 0
    needles = (f'"{leaf}"', f"'{leaf}'", f"`{leaf}`")
    for line_no, text in enumerate(lines, start=1):
        for needle in needles:
            column = text.find(needle)
            if column >= 0:
                return line_no, column + 1
    return 0, 0


def _write_list(run_path: Path, rows: list[dict[str, Any]]) -> Path:
    path = run_path / "native" / "vitest-list.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    write_json(path, rows)
    return path


def _discovery_error(code: str) -> CommandShapeError:
    return CommandShapeError(
        code,
        reason={"kind": "discovery", "code": code, "params": {}},
    )


def check_discovery(
    run_path: Path,
    command: Sequence[str],
    input_pairs: list[str],
    cwd: Path,
    binding: dict[str, Any],
    bound_versions: dict[str, str],
) -> None:
    """Bind discovery before execution: caller input, else a list run.

    A caller-supplied ``--input discovery=PATH`` must still hash to the
    bound input digest and reference only existing files; it is copied
    verbatim so the summary's discovery-digest check compares like with
    like. Without a supplied input the adapter collects discovery itself
    via the derived ``list`` command. Either way a failure is a setup
    error (rc 2), never a blind execute.
    """
    del bound_versions  # versions bind through identifier/manifest instead
    supplied = input_path(input_pairs, "discovery", cwd)
    if supplied is not None:
        bound_hashes = binding.get("input_hashes")
        bound = bound_hashes.get("discovery") if isinstance(bound_hashes, dict) else None
        try:
            current = digest_file(supplied)
        except OSError as error:
            raise _discovery_error("discovery_unreadable") from error
        if bound is not None and current != bound:
            raise _discovery_error("discovery_digest_mismatch")
        try:
            discovery = parse_list(supplied, cwd)
        except ValueError as error:
            raise _discovery_error("discovery_unreadable") from error
        if any(digest == "missing" for digest in discovery.file_digests.values()):
            raise _discovery_error("discovery_stale")
        # Byte-verbatim: the summary compares this file's digest to the
        # bound input hash, so no re-serialization may intervene.
        target = run_path / "native" / "vitest-list.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(supplied.read_bytes())
        return

    try:
        result = subprocess.run(
            list_command(command),
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise _discovery_error("discovery_failed") from error
    if result.returncode != 0:
        raise CommandShapeError(
            "discovery_failed",
            reason={
                "kind": "discovery",
                "code": "discovery_failed",
                "params": {"exit": result.returncode},
            },
        )
    _write_list(run_path, rows_from_list_text(result.stdout, cwd))


def finalize(
    run_path: Path,
    manifest: dict[str, Any],
    input_pairs: list[str],
    cwd: Path,
    mode: str,
) -> set[str]:
    """Bind the discovery artifact into the manifest; return unit keys."""
    del input_pairs  # discovery arrived via check_discovery / stdout log
    list_path = run_path / "native" / "vitest-list.json"
    if mode == "discovery" and not list_path.is_file():
        log_path = run_path / "logs" / "stdout.log"
        try:
            text = log_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            text = ""
        _write_list(run_path, rows_from_list_text(text, cwd))
    if not list_path.is_file():
        return set()
    try:
        discovery = parse_list(list_path, cwd)
    except ValueError:
        return set()
    section = manifest.setdefault("vitest", {})
    if isinstance(section, dict):
        section.update(
            {
                "key_digest": discovery.key_digest,
                "discovery_digest": digest_file(list_path),
                "test_file_digests": dict(discovery.file_digests),
            }
        )
    entries = [
        entry
        for role, relative in NATIVE_ROLES.items()
        if (entry := native_entry(run_path, relative, role)) is not None
    ]
    observer = native_entry(run_path, OBSERVER_REL, "vitest-observer")
    if observer is not None:
        entries.append(observer)
    manifest["native_files"] = entries
    return {unit.key for unit in discovery.units}
