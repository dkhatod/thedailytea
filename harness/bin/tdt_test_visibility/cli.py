"""Public `observe run` / `observe show` interface."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from .common import digest_bytes, read_json, run_root
from .render_markdown import render_for_run as render_for
from .run_core import USAGE
from .run_core import run_command as core_run_command
from .summary import build_summary, with_staleness


def run_command(args: list[str]) -> int:
    """Dispatch an execution to the runner-neutral lifecycle."""
    return core_run_command(args)


def _check_markdown(summary: dict[str, Any], run_path: Path) -> dict[str, Any]:
    """The human artifact is a claim: compare it, never repair it."""
    markdown = run_path / "summary.md"
    observed = markdown.read_text(encoding="utf-8") if markdown.is_file() else None
    version = str((summary.get("renderer") or {}).get("version") or "1")
    try:
        manifest = json.loads((run_path / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        manifest = {}
    published_version = str((manifest.get("renderer") or {}).get("version") or "1")
    vitest = manifest.get("runner") == "vitest"
    if published_version not in ({"1", "2", "3"} if vitest else {"1", "2"}):
        # The manifest is the authority; an unsupported version is never
        # rendered, whatever a derived summary claims.
        version = published_version
        summary = dict(
            summary,
            verdict="unknown",
            issues=sorted(set(summary.get("issues", [])) | {"renderer_unsupported"}),
        )
    binding: dict[str, Any] = {
        "status": "ok",
        "observed_sha256": digest_bytes(observed.encode("utf-8"))
        if observed is not None
        else None,
        "expected_sha256": None,
        "renderer_version": version,
    }
    if version not in ({"1", "2", "3"} if vitest else {"1", "2"}):
        binding["status"] = "unsupported"
        return dict(summary, summary_md=binding)
    expected = render_for(summary, run_path)
    binding["expected_sha256"] = digest_bytes(expected.encode("utf-8"))
    if observed != expected:
        counts = dict(summary.get("counts", {}))
        counts["unknown"] = 1
        binding["status"] = "mismatch"
        summary = dict(
            summary,
            verdict="unknown",
            issues=sorted(set(summary.get("issues", [])) | {"summary_md_mismatch"}),
            counts=counts,
        )
    return dict(summary, summary_md=binding)


def show_command(args: list[str]) -> int:
    as_json = "--json" in args
    refs = [arg for arg in args if arg != "--json"]
    if len(refs) != 1:
        print(USAGE, file=sys.stderr)
        return 2
    reference = refs[0]
    if reference == "current":
        pointer = run_root() / "CURRENT"
        if not pointer.is_file():
            print("observer error: no CURRENT run", file=sys.stderr)
            return 2
        reference = pointer.read_text(encoding="utf-8").strip()
    if not reference or any(char not in "0123456789abcdefT-_" for char in reference):
        print("observer error: invalid run id", file=sys.stderr)
        return 2
    run_path = run_root() / reference
    if not run_path.is_dir():
        print(f"observer error: unknown run {reference}", file=sys.stderr)
        return 2
    try:
        manifest = read_json(run_path / "manifest.json")
    except (OSError, ValueError):
        manifest = {}
    runner = manifest.get("runner")
    if runner in {"playwright", "vitest"}:
        reason = {
            "kind": "manifest",
            "code": "runner_unavailable",
            "params": {"runner": runner},
        }
        print(json.dumps({"reason": reason}), file=sys.stderr)
        return 2
    summary = with_staleness(
        build_summary(run_path, cwd=Path.cwd(), require_published=True),
        run_path,
        cwd=Path.cwd(),
    )
    summary = _check_markdown(summary, run_path)
    if as_json:
        print(json.dumps(summary, indent=2, sort_keys=True))
    elif summary.get("summary_md", {}).get("status") == "unsupported":
        sys.stdout.write("UNSUPPORTED RENDERER: no summary rendered\n")
    else:
        sys.stdout.write(render_for(summary, run_path))
    return 0


def main(argv: list[str]) -> int:
    if not argv:
        print(USAGE, file=sys.stderr)
        return 2
    if argv[0] == "run":
        return run_command(argv[1:])
    if argv[0] == "show":
        return show_command(argv[1:])
    print(USAGE, file=sys.stderr)
    return 2
