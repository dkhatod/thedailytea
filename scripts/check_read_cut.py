"""The read cut over every tracked documentation page, as a ratchet with a data baseline.

The standard's only mechanical length is the read cut (owner ruling 14 Dec, no byte cap): a page
under 8 KB is read whole, a longer page opens with a `**TL;DR:**` signpost so a reader who stops
there knows where to jump. `scripts/harness_docs.py` enforces it on the 19 promoted pages in
`docs/harness/`; this file widens the same contract to the corpus a lane actually opens and pins
today's offenders in a baseline that may only shrink.

**Scope (decided here):** every tracked `*.md` under `docs/`, every tracked `AGENTS.md` at any
depth (root and per-dir routers are read before acting), and the three root-level owned docs
`README.md`, `CONTRIBUTING.md`, `SECURITY.md`. Records (`evidence/**`, `docs/adr/` and
`docs/archive/` are inside `docs/` and therefore scanned — they are long by design and sit in the
baseline like any other page) and `STATE.md` are left to their own owners. The predicate is data
(`in_scope`), not a shell glob.

**What counts as a TL;DR:** a line in the first `TLDR_LINES` (20) lines that *opens* with `TL;DR`
after emphasis (`**TL;DR:**`, `TL;DR:`), the same signpost rule `harness_docs._opens_with_tldr`
uses. Prose that merely mentions the marker does not satisfy it. `harness_docs` is stricter for
`docs/harness/` (before the first `## ` and at most five lines); this gate is the corpus-wide
ratchet, so it uses the wider 20-line window the scout measured.

**The ratchet (`--check`).** The baseline JSON records each current offender and its byte count:
- a **new** page over 8 KB without a TL;DR is red;
- a baseline page that **grew** past its recorded bytes is red ("not improved");
- a baseline row whose page is no longer an offender is a **stale row** (red until
  `--write-baseline` shrinks the baseline and lowers `pinned`) — the list may only fall.
`--write-baseline` refuses to add a row or raise a byte count, so a lane cannot hide an offender by
re-running the writer.

Exit: 0 report printed / check green · 1 a finding (or a refused baseline write) · 2 not measured
(not a git checkout, no tracked markdown, or no baseline to check against).

    uv run python scripts/check_read_cut.py                              # count + top 10 offenders
    uv run python scripts/check_read_cut.py --json                       # every offender as data
    uv run python scripts/check_read_cut.py --check                      # the ratchet
    uv run python scripts/check_read_cut.py --write-baseline             # shrink the baseline
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]

#: The read cut and the signpost window. No byte cap: a page is never asked to be short.
READ_CUT = 8 * 1024
TLDR_LINES = 20
#: Marker ownership mirrors `scripts/harness_docs.py::TLDR_MARKER` (case-insensitive).
TLDR_MARKER = "tl;dr"
#: Root-level owned docs in scope (Agent-facing docs beyond `docs/`).
ROOT_OWNED = ("README.md", "CONTRIBUTING.md", "SECURITY.md")
#: The default baseline, under the repository root.
DEFAULT_BASELINE = "evidence/read-cut-baseline.json"
SCOPE_NOTE = (
    "tracked *.md under docs/, every tracked AGENTS.md, and root "
    "README.md/CONTRIBUTING.md/SECURITY.md"
)
#: The default report prints this many offenders, biggest first (the rest are in `--json`).
TOP = 10


class Unmeasurable(Exception):
    """Nothing was measured: not a checkout, no tracked markdown, or no baseline."""


def _resolve(root: Path, value: str | Path) -> Path:
    """A caller-supplied path: absolute stays, relative resolves under `root`."""
    path = Path(value)
    return path if path.is_absolute() else root / path


def tracked_md(root: Path) -> list[str]:
    """Every tracked `*.md` in sorted order, or `Unmeasurable` when there is nothing to measure."""
    if proc.run(["git", "rev-parse", "--git-dir"], cwd=root).code != 0:
        raise Unmeasurable(f"{root} is not a git repository")
    done = proc.run(["git", "ls-files", "-z", "--", "*.md"], cwd=root, text=False)
    docs = [one.decode("utf-8", "replace") for one in done.stdout.split(b"\0") if one]
    if not docs:
        raise Unmeasurable(f"no tracked *.md in {root}")
    return sorted(docs)


def in_scope(rel: str) -> bool:
    """The corpus this gate owns: `docs/**`, any `AGENTS.md`, and the root-owned docs."""
    if rel.startswith("docs/"):
        return True
    if PurePosixPath(rel).name == "AGENTS.md":
        return True
    return rel in ROOT_OWNED


def has_tldr(text: str) -> bool:
    """A signpost opens one of the first `TLDR_LINES` lines (emphasis stripped)."""
    for line in text.splitlines()[:TLDR_LINES]:
        if line.strip().lstrip("*_ ").lower().startswith(TLDR_MARKER):
            return True
    return False


def _read(root: Path, rel: str) -> str:
    return (root / rel).read_text(encoding="utf-8", errors="replace")


def scan(root: Path, tracked: Sequence[str] | None = None) -> dict[str, Any]:
    """Measure every page in scope: counts, offenders (sorted path) and the top 10 by bytes."""
    docs = list(tracked) if tracked is not None else tracked_md(root)
    scope = [rel for rel in sorted(docs) if in_scope(rel)]
    over_cut = 0
    with_tldr = 0
    offenders: list[dict[str, Any]] = []
    for rel in scope:
        target = root / rel
        if not target.is_file():
            continue
        size = target.stat().st_size
        if size <= READ_CUT:
            continue
        over_cut += 1
        if has_tldr(_read(root, rel)):
            with_tldr += 1
            continue
        offenders.append({"path": rel, "bytes": size})
    offenders.sort(key=lambda row: row["path"])
    top = sorted(offenders, key=lambda row: (-row["bytes"], row["path"]))[:TOP]
    return {
        "schema": 1,
        "read_cut_bytes": READ_CUT,
        "tldr_lines": TLDR_LINES,
        "scope_pages": len(scope),
        "over_cut": over_cut,
        "with_tldr": with_tldr,
        "offenders": offenders,
        "top": top,
    }


def _baseline_document(pages: dict[str, int]) -> dict[str, Any]:
    ordered = {path: pages[path] for path in sorted(pages)}
    return {
        "schema": 1,
        "read_cut_bytes": READ_CUT,
        "tldr_lines": TLDR_LINES,
        "scope": SCOPE_NOTE,
        "pinned": len(ordered),
        "pages": ordered,
    }


def load_baseline(path: Path) -> dict[str, int]:
    """The baseline's page map, or `Unmeasurable` when the file cannot be read as a baseline."""
    if not path.is_file():
        raise Unmeasurable(f"no baseline at {path} — run --write-baseline once")
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
        pages = document["pages"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise Unmeasurable(f"unreadable baseline {path}: {exc}") from exc
    if not isinstance(pages, dict):
        raise Unmeasurable(f"baseline {path} has no pages map")
    return {str(key): int(value) for key, value in pages.items()}


def check(
    root: Path, baseline_path: Path, tracked: Sequence[str] | None = None
) -> tuple[list[str], dict[str, Any]]:
    """Compare the measured offenders with the baseline; findings are prose lines for a reader."""
    base = load_baseline(baseline_path)
    result = scan(root, tracked)
    current = {row["path"]: row["bytes"] for row in result["offenders"]}
    findings: list[str] = []
    new = sorted(set(current) - set(base))
    for path in new:
        findings.append(
            f"new >8 KB page without a TL;DR: {path} ({current[path]} B) — open it with a "
            f"`**TL;DR:**` in the first {TLDR_LINES} lines, or keep it under {READ_CUT} B"
        )
    grew = sorted(path for path in set(current) & set(base) if current[path] > base[path])
    for path in grew:
        findings.append(
            f"baseline entry not improved: {path} grew {base[path]} -> {current[path]} B "
            "(a page over the cut may not grow past its recorded baseline)"
        )
    fixed = sorted(set(base) - set(current))
    for path in fixed:
        findings.append(
            f"stale baseline row (no longer an offender): {path} — run --write-baseline to "
            "shrink the baseline and lower pinned"
        )
    info = {
        "scope_pages": result["scope_pages"],
        "over_cut": result["over_cut"],
        "without_tldr": len(current),
        "pinned": len(base),
        "new": new,
        "grew": grew,
        "fixed": fixed,
    }
    return findings, info


def write_baseline(root: Path, target: Path, tracked: Sequence[str] | None = None) -> int:
    """Record today's offenders; refuse to add a row or raise a byte count."""
    result = scan(root, tracked)
    current = {row["path"]: row["bytes"] for row in result["offenders"]}
    if target.is_file():
        base = load_baseline(target)
        added = sorted(set(current) - set(base))
        grown = sorted(path for path in set(current) & set(base) if current[path] > base[path])
        if added or grown:
            for path in added:
                print(
                    f"read-cut baseline: refuses to add {path} ({current[path]} B) — fix the page "
                    "or add its TL;DR instead"
                )
            for path in grown:
                print(
                    f"read-cut baseline: refuses to record growth of {path} "
                    f"({base[path]} -> {current[path]} B) — a baseline may only fall"
                )
            return 1
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(_baseline_document(current), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        f"read-cut baseline: pinned {len(current)} page(s) over {READ_CUT} B without a TL;DR "
        f"-> {target.name}"
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-cut ratchet over tracked documentation.")
    parser.add_argument(
        "--root", default=str(ROOT), help="repository root (default: this checkout)"
    )
    parser.add_argument("--check", action="store_true", help="ratchet against the baseline")
    parser.add_argument("--baseline", default=DEFAULT_BASELINE, help="baseline JSON to read")
    parser.add_argument("--out", default=None, help="baseline JSON to write (default: --baseline)")
    parser.add_argument(
        "--write-baseline", action="store_true", help="shrink the baseline to today's offenders"
    )
    parser.add_argument("--json", action="store_true", help="print the full scan as JSON")
    args = parser.parse_args(argv)
    root = Path(args.root)
    try:
        if args.write_baseline:
            target = _resolve(root, args.out if args.out is not None else args.baseline)
            return write_baseline(root, target)
        if args.check:
            findings, info = check(root, _resolve(root, args.baseline))
            if findings:
                for line in findings:
                    print(f"read-cut: {line}")
                print(
                    f"read-cut: check red — {len(findings)} finding(s) · "
                    f"{info['without_tldr']} offender(s) of {info['over_cut']} page(s) over "
                    f"{READ_CUT} B in {info['scope_pages']} in scope"
                )
                return 1
            print(
                f"read-cut: check green — {info['without_tldr']} pinned offender(s) of "
                f"{info['over_cut']} page(s) over {READ_CUT} B in {info['scope_pages']} in scope"
            )
            return 0
        result = scan(root)
        if args.json:
            print(json.dumps(result, indent=2, sort_keys=True))
            return 0
        print(
            f"read-cut: {len(result['offenders'])} of {result['over_cut']} page(s) over "
            f"{READ_CUT} B lack a TL;DR in the first {TLDR_LINES} lines "
            f"({result['scope_pages']} page(s) in scope · {result['with_tldr']} have one)"
        )
        print(f"top {TOP} offender(s) by bytes:")
        for row in result["top"]:
            print(f"  {row['bytes']:>7} B  {row['path']}")
        return 0
    except Unmeasurable as exc:
        print(f"read-cut: NOT MEASURED — {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
