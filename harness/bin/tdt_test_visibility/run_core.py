"""Runner-neutral execution lifecycle for `observe run`.

Adapter modules are imported only inside the runner branch that needs them, so
a pytest run never loads Playwright or Vitest code.
"""

from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
from contextlib import suppress
from dataclasses import replace
from pathlib import Path
from typing import Any

from .binding import (
    CommandShapeError,
    binding_id,
    build_binding,
    inspect_command,
    parse_inputs,
)
from .collection import not_measured_line
from .common import (
    HEARTBEAT_SECONDS,
    RUN_DIR_NAME,
    TOOL_DIR,
    EventWriter,
    atomic_write_text,
    canonical,
    digest_bytes,
    new_run_dir,
    prune_runs,
    utc_now,
    write_json,
)
from .coverage_collect import CHILD_COVERAGE_ENV, COVERAGE_ENV
from .evidence_scrub import scrub_run_evidence
from .home import run_root
from .killer import for_child
from .manifest import build as build_manifest
from .options import RunOptions, parse_run_options
from .progress import finish as finish_progress
from .progress import note_kill
from .progress import start as start_progress
from .pytest_runner import selection_ids as pytest_selection_ids
from .render_markdown import render_for_run
from .runner_common import run_line, write_snapshot
from .summary import build_summary, with_staleness

USAGE = (
    "usage: observe run <stage> [--runner playwright --playwright-mode discovery|execute "
    "[--playwright-port PORT ...] | --runner vitest --vitest-mode discovery|execute] "
    "[--input NAME=PATH ...] [--progress-every SECONDS] -- <command ...>\n"
    "       observe show <run-id|current> [--json] | resume [<run-id>|current] [flags]\n"
    "       observe report <name|--list> [--limit N --runs-window N --threshold-ms N] "
    "[--strict|--strict-metric csv]\n"
    '       observe sql "<SELECT/WITH query>"\n'
    "       observe ingest [--from <path>]\n"
    "       observe affected --base <ref> [--head <ref>] [--json] [--record --pr <n>]\n"
    "       observe mttc | attribute <run-id> <file>\n"
    "       observe digest|brief [file ...]|quarantine|run-health|friction|pr-comment [flags]"
)

LAST_DIR = "last"

GENERIC_COUNTS = {
    "passed": 0,
    "failed": 0,
    "skipped": 0,
    "xfail": 0,
    "not_run": 0,
    "still_running": 0,
    "killed": 0,
    "unknown": 1,
}

# Backend settings reject unknown TDT_* names. Drop only the names this tool
# owns; other TDT_* variables may be real settings and must reach the child.
# `home.HOME_ENV` is absent: the app accepts it, so the child keeps it.
OBSERVER_OWNED_TDT_ENV = (
    "TDT_OBSERVER",
    "TDT_RUN_DIR",
    "TDT_RUN_ID",
    "TDT_BINDING_ID",
    "TDT_STAGE",
    "TDT_ATTEMPT",
)


def parse_run_args(args: list[str]) -> tuple[str, list[str], list[str]]:
    if not args:
        raise ValueError(USAGE)
    stage = args[0]
    inputs: list[str] = []
    index = 1
    while index < len(args) and args[index] == "--input":
        if index + 1 >= len(args):
            raise ValueError("--input needs NAME=PATH")
        inputs.append(args[index + 1])
        index += 2
    if index >= len(args) or args[index] != "--":
        raise ValueError(USAGE)
    command = args[index + 1 :]
    if not command:
        raise ValueError("no command after --")
    return stage, inputs, command


def _heartbeat(writer: EventWriter, stop: threading.Event) -> None:
    while not stop.wait(HEARTBEAT_SECONDS):
        try:
            writer.emit("heartbeat")
        except OSError:
            return


def last_pointer_path(root: Path, stage: str) -> Path:
    """Map a stage name to one stable pointer without allowing path escape."""
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", stage)
    return root / LAST_DIR / f"{safe or 'unknown'}.json"


def write_last_pointer(
    root: Path,
    stage: str,
    *,
    run_id: str,
    verdict: str,
    rc: int | None,
    started_utc: str,
    ended_utc: str | None,
    run_path: Path,
    native_path: Path,
) -> dict[str, Any]:
    """Publish the newest run for a stage; never rewrite an older run dir."""
    pointer = {
        "schema": 1,
        "stage": stage,
        "run": run_id,
        "verdict": verdict,
        "rc": rc,
        "started_utc": started_utc,
        "ended_utc": ended_utc,
        "summary_path": str(run_path / "summary.json"),
        "native_junit_path": str(native_path),
    }
    path = last_pointer_path(root, stage)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_json(path, pointer)
    return pointer


def protected_run_paths(root: Path, run_path: Path) -> list[Path]:
    """Read every published pointer so retention cannot break its own links."""
    names = {run_path.name}
    pointers = [root / "CURRENT"]
    last_dir = root / LAST_DIR
    if last_dir.is_dir():
        pointers.extend(sorted(last_dir.glob("*.json")))
    for pointer in pointers:
        try:
            text = pointer.read_text(encoding="utf-8").strip()
        except OSError:
            continue
        if not text or len(text) > 4096 or "\n" in text:
            continue
        if text.startswith("{"):
            try:
                value = json.loads(text)
            except ValueError:
                continue
            candidate = value.get("run") if isinstance(value, dict) else None
        else:
            candidate = text
        if isinstance(candidate, str) and RUN_DIR_NAME.fullmatch(candidate):
            names.add(candidate)
    return [root / name for name in sorted(names) if RUN_DIR_NAME.fullmatch(name)]


def compact_failure(summary: dict[str, Any], summary_path: Path) -> str:
    """Render the published claim as a short, body-free stderr block."""
    counts = summary.get("counts")
    verdict = f"verdict={summary.get('verdict', 'unknown')}"
    verdict += f" stage={summary.get('stage', 'unknown')}"
    verdict += f" run={summary.get('run', '?')}"
    error = summary.get("observer_error")
    if error:
        verdict += f" observer_error={error}"
    lines = [verdict, "counts=" + canonical(counts if counts else {})]
    failure = summary.get("first_failure")
    if isinstance(failure, dict):
        lines.append(
            "failure="
            + canonical(
                {
                    "file": failure.get("file"),
                    "line": failure.get("line"),
                    "reason": failure.get("reason", {}),
                    "fingerprint": failure.get("fingerprint"),
                }
            )
        )
    reason = summary.get("reason")
    if reason is not None:
        lines.append("reason=" + canonical(reason))
    issues = summary.get("issues", [])
    lines.append("issues=" + canonical(issues if isinstance(issues, list) else []))
    lines.append(f"summary={summary_path}")
    return "\n".join(lines) + "\n"


def print_failure(summary: dict[str, Any], run_path: Path, message: str | None = None) -> None:
    if message is not None:
        print(f"observer error: {message}", file=sys.stderr)
    sys.stderr.write(compact_failure(summary, run_path / "summary.json"))
    sys.stderr.flush()


def run_command(args: list[str]) -> int:
    cwd = Path.cwd()
    stage = args[0] if args else "unknown"
    root = run_root()
    run_id, run_path = new_run_dir(run_root())
    started_utc = utc_now()
    native_path = run_path / "native" / "pytest.xml"
    # Publish first: a setup error or a later kill must not leave the prior
    # green run at CURRENT.
    atomic_write_text(root / "CURRENT", run_id + "\n")
    write_last_pointer(
        root,
        stage,
        run_id=run_id,
        verdict="unknown",
        rc=None,
        started_utc=started_utc,
        ended_utc=None,
        run_path=run_path,
        native_path=native_path,
    )
    prune_runs(root, keep=20, protected=protected_run_paths(root, run_path))
    writer: EventWriter | None = None
    child: subprocess.Popen[bytes] | None = None
    reporter = None
    stop = threading.Event()
    heartbeat: threading.Thread | None = None
    termination: str | None = None
    stdout_handle = None
    stderr_handle = None
    options = RunOptions()
    process_checks: list[dict[str, Any]] = []
    before_checks: Any = []
    owned: set[int] | None = set()
    child_pgid: int | None = None
    started = time.monotonic()
    runner_mod: Any = None

    def on_signal(signum: int, _frame: Any) -> None:
        nonlocal termination
        termination = signal.Signals(signum).name
        note_kill(reporter, termination)
        if child is not None and child.poll() is None:
            with suppress(ProcessLookupError):
                os.killpg(child.pid, signum)

    try:
        plain_args, options = parse_run_options(args)
        default_runner = options.runner == "auto"
        if options.runner == "auto":
            options = replace(options, runner="pytest")
        elif options.runner == "vitest":
            from . import vitest_adapter as runner_mod
        elif options.runner in {"playwright", "generic"}:
            raise CommandShapeError(
                "runner_unavailable",
                reason={
                    "kind": "runner",
                    "code": "runner_unavailable",
                    "params": {"runner": options.runner},
                },
            )
        stage, input_pairs, command = parse_run_args(plain_args)
        input_hashes = parse_inputs(input_pairs, cwd)
        # Adapter runners import lazily in their branch above, so a pytest
        # run never loads Vitest code.
        if options.runner == "playwright":
            native_path = runner_mod.native_path(run_path)
        elif options.runner == "vitest":
            native_path = runner_mod.native_path(run_path, options)
        else:
            native_path = run_path / "native" / "pytest.xml"

        # A default run still infers its shape from the real pytest token; only
        # an explicitly forced pytest runner requires that token.
        info = inspect_command(
            command,
            native_path,
            runner="auto" if default_runner else options.runner,
        )
        if options.runner == "vitest":
            info.runner = "vitest"
            assert runner_mod is not None
            runner_mod.require_command(command)
            if options.vitest_mode == "execute":
                info.injected_command = runner_mod.injected_execute_command(
                    info.injected_command, run_path
                )
            elif options.vitest_mode == "discovery":
                info.injected_command = runner_mod.list_command(info.injected_command)
        binding = build_binding(
            cwd,
            command,
            input_hashes,
            digest_bytes(canonical(command).encode("utf-8")),
            info.selection_inputs,
        )
        versions = runner_mod.versions(cwd) if options.runner == "vitest" else {}
        if options.runner == "vitest" and options.vitest_mode == "execute":
            assert runner_mod is not None
            runner_mod.check_discovery(run_path, command, input_pairs, cwd, binding, versions)
        identifier = binding_id(binding, info)
        if options.runner == "vitest":
            identifier = runner_mod.identifier(identifier, versions)
        manifest = build_manifest(
            run_id=run_id,
            stage=stage,
            attempt=1,
            identifier=identifier,
            binding=binding,
            input_hashes=input_hashes,
            input_pairs=input_pairs,
            command=command,
            info=info,
            options=options,
            versions=versions,
            memguard_receipt=os.environ.get("MEMGUARD_RECEIPT") or None,
        )
        if options.runner == "playwright":
            runner_mod.update_manifest(manifest, options)
        elif options.runner == "vitest":
            manifest.update(runner_mod.manifest_fields(command, versions))
        write_json(run_path / "manifest.json", manifest)
        # Snapshot at start; lake ingest reads it later. Fail-soft: a broken
        # probe must never turn an otherwise observed run unknown.
        with suppress(Exception):
            write_snapshot(run_path, cwd=cwd)

        writer = EventWriter(
            run_path / "events.jsonl",
            run=run_id,
            stage=stage,
            attempt=1,
            binding_id=identifier,
        )
        shape = (
            options.runner
            if options.runner in {"playwright", "vitest"}
            else ("pytest" if info.is_pytest else "generic")
        )
        writer.emit("run.begin", payload={"command_shape": shape})
        writer.emit("stage.begin")

        if options.runner == "playwright" and options.playwright_ports:
            process_checks, before_checks = runner_mod.preflight(options.playwright_ports, owned)
            manifest["process_checks"] = process_checks
            write_json(run_path / "manifest.json", manifest)
            if any(check.status != "clean" for check in before_checks):
                raise runner_mod.ExternalCondition(before_checks)

        env = dict(os.environ)
        for name in OBSERVER_OWNED_TDT_ENV:
            env.pop(name, None)
        # The child *is* the app: `Settings` refuses an unknown `TDT_` name at construction, and
        # 18 modules build it at import. The knob crosses under the harness spelling instead.
        coverage = env.pop(COVERAGE_ENV, None)
        if coverage is not None:
            env[CHILD_COVERAGE_ENV] = coverage
        env.update(
            {
                "TDTOBS_RUN_DIR": str(run_path),
                "TDTOBS_RUN_ID": run_id,
                "TDTOBS_BINDING_ID": identifier,
                "TDTOBS_STAGE": stage,
                "TDTOBS_ATTEMPT": "1",
            }
        )
        if info.is_pytest:
            existing = env.get("PYTHONPATH")
            env["PYTHONPATH"] = str(TOOL_DIR) + os.pathsep + existing if existing else str(TOOL_DIR)
        if options.runner == "playwright":
            runner_mod.configure_env(env, run_path, options)
        elif options.runner == "vitest":
            runner_mod.configure_env(env, run_path)

        stdout_handle = (run_path / "logs" / "stdout.log").open("wb")
        stderr_handle = (run_path / "logs" / "stderr.log").open("wb")
        previous = {
            signum: signal.signal(signum, on_signal) for signum in (signal.SIGTERM, signal.SIGINT)
        }
        try:
            child = subprocess.Popen(
                info.injected_command,
                cwd=cwd,
                env=env,
                stdout=stdout_handle,
                stderr=stderr_handle,
                start_new_session=True,
            )
            # Capture ownership while the child is alive; a holder may
            # outlive it, and a child-written PID file is only a locator.
            if options.runner == "playwright" and options.playwright_ports:
                try:
                    child_pgid = os.getpgid(child.pid)
                except OSError:
                    child_pgid = None
                owned = runner_mod.capture_owned(child.pid, child_pgid)
            heartbeat = threading.Thread(target=_heartbeat, args=(writer, stop), daemon=True)
            heartbeat.start()
            reporter = start_progress(run_path, options.progress_every, started, info.is_pytest)
            while child.poll() is None:
                if options.runner == "playwright" and options.playwright_ports:
                    snapshot = runner_mod.capture_owned(child.pid, child_pgid)
                    if snapshot is not None and owned is not None:
                        owned |= snapshot
                time.sleep(0.05)
            returncode = child.returncode
        finally:
            for signum, handler in previous.items():
                signal.signal(signum, handler)

        if options.runner == "playwright":
            runner_mod.record_child_events(
                writer, manifest, native_path, options.playwright_mode or "execute"
            )
        if options.runner == "playwright" and options.playwright_ports:
            # Refresh after the child exits: descendants may have started in
            # their own process groups, and a holder can outlive the child.
            snapshot = runner_mod.capture_owned(child.pid, child_pgid)
            if snapshot is not None and owned is not None:
                owned |= snapshot
            process_checks = runner_mod.postcheck(options.playwright_ports, before_checks, owned)
            manifest["process_checks"] = process_checks

        stop.set()
        if heartbeat is not None:
            heartbeat.join(timeout=2)
        finish_progress(reporter)
        reporter = None
        code = returncode if returncode >= 0 else 128 + abs(returncode)
        wall_ms = int((time.monotonic() - started) * 1000)
        killer = for_child(returncode, wall_ms, manifest.get("memguard_receipt"))
        writer.emit("stage.end", payload={"exit": code, "wall_ms": wall_ms})
        writer.emit(
            "run.exit",
            # `termination` keeps the SIGNAL NAME (or null), not the brief's vocabulary:
            # `summary.py` reads any non-null as "terminated", so writing "exit" here would
            # mark every clean run killed. That vocabulary lives in `killer`, field below.
            payload={
                "exit": code,
                "termination": termination,
                "killer": killer,
                "wall_ms": wall_ms,
            },
        )
        writer.emit("run.end", payload={"exit": code})
        stdout_handle.close()
        stderr_handle.close()
        writer.close()
        writer = None

        # Finalize the local manifest with the IDs discovery actually emitted.
        if options.runner == "playwright":
            selection_ids = set(
                runner_mod.finalize(
                    run_path,
                    manifest,
                    input_pairs,
                    cwd,
                    options.playwright_mode or "execute",
                )
            )
        elif options.runner == "vitest":
            selection_ids = set(
                runner_mod.finalize(
                    run_path,
                    manifest,
                    input_pairs,
                    cwd,
                    options.vitest_mode or "execute",
                )
            )
        else:
            selection_ids = pytest_selection_ids(run_path)
        manifest["selection_ids"] = sorted(selection_ids)
        write_json(run_path / "manifest.json", manifest)

        # Federation step 3: scrub digest-bound evidence (native JUnit +
        # child logs) BEFORE the summary digest is computed, so local
        # evidence, published digest and CI upload all carry the same
        # scrubbed bytes and a re-ingested run dir keeps its verdict.
        # Fail-soft like the snapshot probe above: a scrub failure must
        # never turn an otherwise observed run unknown.
        if info.is_pytest:
            with suppress(Exception):
                scrub_run_evidence(run_path)

        # Bootstrap the published summary, then revalidate it under the same
        # strict reader that `show` uses. The run and the reader cannot disagree.
        draft = build_summary(run_path, cwd=cwd, require_published=False)
        write_json(run_path / "summary.json", draft)
        summary = with_staleness(
            build_summary(run_path, cwd=cwd, require_published=True), run_path, cwd=cwd
        )
        mode = (
            options.playwright_mode
            if options.runner == "playwright"
            else options.vitest_mode
            if options.runner == "vitest"
            else None
        )
        discovery_only = mode == "discovery" and summary["verdict"] in {
            "green",
            "indeterminate",
        }
        if code == 0 and summary["verdict"] != "green" and not discovery_only:
            summary["observer_error"] = "observation_not_green"
            observer_code = 2
        elif code == 0:
            observer_code = 0
        else:
            observer_code = code
            if summary["verdict"] == "unknown":
                summary["observer_error"] = "observation_unverified"
        collection = summary.get("collection_errors")
        if collection:
            print(not_measured_line(collection), file=sys.stderr, flush=True)
            observer_code = 2
        write_json(run_path / "summary.json", summary)
        atomic_write_text(run_path / "summary.md", render_for_run(summary, run_path))
        write_last_pointer(
            root,
            stage,
            run_id=run_id,
            verdict=summary["verdict"],
            rc=observer_code,
            started_utc=started_utc,
            ended_utc=utc_now(),
            run_path=run_path,
            native_path=native_path,
        )
        print(run_line(run_id, summary, run_path), flush=True)
        if observer_code != 0 or summary["verdict"] != "green":
            message = (
                f"child exited 0 but observation is {summary['verdict']}"
                if observer_code == 2
                else None
            )
            print_failure(summary, run_path, message)
        return observer_code
    except (ValueError, CommandShapeError, OSError) as error:
        reason = getattr(error, "reason", None)
        message = str(reason["code"]) if reason is not None else str(error)
        if options.runner in {"playwright", "vitest"} and runner_mod is not None:
            counts = dict(runner_mod.EMPTY_COUNTS)
        else:
            counts = dict(GENERIC_COUNTS)
        counts["unknown"] = 1
        summary = {
            "schema": 1,
            "run": run_id,
            "stage": stage,
            "runner": options.runner,
            "verdict": "unknown",
            "observer_error": str(type(error).__name__),
            "issues": [
                "external_condition"
                if options.runner == "playwright" and type(error).__name__ == "ExternalCondition"
                else "setup_error"
            ],
            "counts": counts,
        }
        if options.runner == "playwright":
            summary["evidence"] = {"process_check": process_checks}
        if reason is not None:
            summary["reason"] = reason
        try:
            write_json(run_path / "summary.json", summary)
            atomic_write_text(run_path / "summary.md", render_for_run(summary, run_path))
        except OSError:
            pass
        with suppress(OSError):
            write_last_pointer(
                root,
                stage,
                run_id=run_id,
                verdict=summary["verdict"],
                rc=2,
                started_utc=started_utc,
                ended_utc=utc_now(),
                run_path=run_path,
                native_path=native_path,
            )
        print_failure(summary, run_path, message)
        return 2
    finally:
        stop.set()
        finish_progress(reporter)
        if writer is not None:
            with suppress(OSError):
                writer.close()
        for handle in (stdout_handle, stderr_handle):
            if handle is not None and not handle.closed:
                handle.close()
