"""The layer budgets as data, the always-read stack, the three task read-sets and the scoreboard.

The scout measured a stale checkout (385 tracked docs); re-measured here on the base tip the
numbers moved and are recorded in `evidence/context-budget.json`, not hand-typed. The budgets are
data (`LAYER_BUDGETS`, `ALWAYS_READ_BUDGET`, `TASK_BUDGET`, `TASKS`); a budget is a fact about
bytes. The remaining over-budget facts are accepted debt pinned in a never-raise baseline
(`evidence/context-budget-baseline.json`): `--check` is green while today's violations are a
subset of the baseline and no pinned number grows, red on a new violation or a grown number, and
2 when nothing could be measured. `--write-baseline` lowers the baseline to today's violations
and refuses to add a row or raise a number.

**Layers (L0-L5).** L0 root router (`AGENTS.md`, <=4 KB); L1 task map (`docs/README.md`, <=6 KB);
L2 per-dir `CONTEXT.md` (<=1.5 KB each); L3 one-owner page (<=8 KB read-whole OR a TL;DR in the
first 20 lines — no byte cap); L4 generated/record (queried, not read); L5 executable spec (a rule
pinned by a failing exit code). L4 and L5 are counted, not read before a task.

**The always-read stack** is the four pages a lane reads before its first command on this tree:
root `AGENTS.md`, the task map, and the two directory `AGENTS.md` files (`backend/`, `frontend/`).
Per-directory `CONTEXT.md` pages are L2, routed by `context_map.py`, not in the global stack.

**The three task read-sets** are data in `TASKS`: the minimal routed set and the extra files the
route links for (T1) changing a composition stage, (T2) adding a source plugin and (T3) adding a
review gate. `TASK_BUDGET` is the 32 KB first ratchet for the minimal set.

**Token figures are `bytes / 4`** (a stated approximation, not a tokenizer measurement).

**The scoreboard** composes one owner per fact: `docs_dupes.rule_report` (restatements),
`check_read_cut.scan` (read-cut offenders), `context_map.index` (link-graph orphans),
`check_doc_freshness.front_matter` (verified pages), and the two doc gates the scout found red
(`scripts/harness_docs.py`, `scripts/concepts.py --check`), run only when present under `--root`.
`--write` records it; `--check-evidence` reds when the stored JSON differs from this tree.

    uv run python scripts/context_budget.py                # human report (shows the recorded floor)
    uv run python scripts/context_budget.py --check        # 0 at floor · 1 new/grown · 2 not measured
    uv run python scripts/context_budget.py --write        # evidence/context-budget.json
    uv run python scripts/context_budget.py --check-evidence
    uv run python scripts/context_budget.py --write-baseline  # lower the recorded floor only
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from datetime import date
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]

from scripts import check_doc_freshness as freshness  # noqa: E402
from scripts import check_read_cut, context_map, docs_dupes  # noqa: E402

KB = 1024
DEFAULT_EVIDENCE = "evidence/context-budget.json"
DEFAULT_BASELINE = "evidence/context-budget-baseline.json"
#: One owner for the accepted floor; a fresh --write-baseline seeds these until edited in the file.
FLOOR_DEFAULTS = {
    "reason": "accepted floor recorded from this tree — see docs/decisions.md",
    "owner": "docs/harness (context-budget gate)",
    "reversal": "trim the page or task route below its budget and run --write-baseline to lower it",
}
BASELINE_NOTE = (
    "Recorded floor of accepted context-budget violations: --check is green while today's "
    "violations are a subset of these rows and no number grows; --write-baseline lowers only."
)
#: Stated approximation: no tokenizer is vendored, and bytes are the fact the gate compares.
APPROXIMATION_NOTE = "bytes / 4 (approximation, not a tokenizer)"
READ_CUT = check_read_cut.READ_CUT
TLDR_LINES = check_read_cut.TLDR_LINES
#: The budgets, one row per layer. `read` says whether a lane reads it before acting.
LAYER_BUDGETS: tuple[dict[str, Any], ...] = (
    {
        "id": "L0",
        "name": "root router",
        "target": "AGENTS.md",
        "budget_bytes": 4 * KB,
        "read": True,
        "rule": "contracts + pointers only, read whole",
    },
    {
        "id": "L1",
        "name": "task map",
        "target": "docs/README.md",
        "budget_bytes": 6 * KB,
        "read": True,
        "rule": "one row per task: start here, then next question",
    },
    {
        "id": "L2",
        "name": "per-dir context",
        "target": "**/CONTEXT.md",
        "budget_bytes": 1536,
        "read": True,
        "rule": "each CONTEXT.md <= 1.5 KB, pointers only",
    },
    {
        "id": "L3",
        "name": "one-owner page",
        "target": "docs/**/*.md",
        "budget_bytes": READ_CUT,
        "read": True,
        "rule": "<= 8 KB read whole OR a TL;DR in the first 20 lines; no byte cap",
    },
    {
        "id": "L4",
        "name": "generated/record",
        "target": "docs/adr/, docs/archive/, docs/concepts.md, evidence/, harness/report/",
        "budget_bytes": 0,
        "read": False,
        "rule": "queried by route, never read whole",
    },
    {
        "id": "L5",
        "name": "executable spec",
        "target": "tests, --check scripts, harness.toml, import-linter, openapi.json",
        "budget_bytes": 0,
        "read": False,
        "rule": "a rule is pinned by a failing exit code",
    },
)
#: The pages read before the first command, in order.
ALWAYS_READ_FILES = ("AGENTS.md", "docs/README.md", "backend/AGENTS.md", "frontend/AGENTS.md")
ALWAYS_READ_BUDGET = 8 * KB
#: The three task read-sets measured: minimal routed files, plus the extra files the route links.
TASKS: tuple[dict[str, Any], ...] = (
    {
        "id": "T1",
        "name": "Change a composition stage",
        "minimal": (
            "AGENTS.md",
            "docs/README.md",
            "docs/composition-engine.md",
            "docs/composition-engine-decisions.md",
            "docs/composition-engine-operating.md",
        ),
        "linked": (
            "docs/extension-seams.md",
            "docs/picture-facts.md",
            "docs/curated-edition-design.md",
        ),
    },
    {
        "id": "T2",
        "name": "Add a source plugin",
        "minimal": (
            "AGENTS.md",
            "docs/README.md",
            "docs/plugins.md",
            "docs/extension-seams.md",
            "backend/AGENTS.md",
        ),
        "linked": (
            "docs/data-model.md",
            "docs/connect-spotify.md",
            "docs/notebook-source-discovery-design.md",
        ),
    },
    {
        "id": "T3",
        "name": "Add a review gate",
        "minimal": (
            "AGENTS.md",
            "docs/README.md",
            "docs/testing-and-deployment.md",
            "harness/README.md",
        ),
        "linked": (
            "docs/testing-visibility.md",
            "docs/test-value.md",
            "docs/harness/HOWTO-tooling.md",
            "docs/harness/TOOLBELT.md",
            "docs/harness/CAPACITY.md",
            "docs/harness/FRAMEWORK.md",
            "docs/harness/HOWTO-change.md",
        ),
    },
)
TASK_BUDGET = 32 * KB
#: The two doc gates the scout found red on its tree; recorded as exit codes when present.
RED_GATES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("harness_docs", "scripts/harness_docs.py", ()),
    ("concepts_check", "scripts/concepts.py", ("--check",)),
)
#: Prefixes classified as L4 records/generated, never read before a task.
RECORD_PREFIXES = ("docs/adr/", "docs/archive/", "evidence/", "harness/report/")
RECORD_FILES = ("docs/concepts.md", "STATE.md")


class Unmeasurable(Exception):
    """Nothing was measured: not a checkout, no tracked markdown, or a missing router."""


def _resolve(root: Path, value: str | Path) -> Path:
    path = Path(value)
    return path if path.is_absolute() else root / path


def _size(root: Path, rel: str) -> int:
    target = root / rel
    return target.stat().st_size if target.is_file() else 0


def _files_in(root: Path, paths: Sequence[str]) -> tuple[list[dict[str, Any]], int, list[str]]:
    rows: list[dict[str, Any]] = []
    missing: list[str] = []
    total = 0
    for rel in paths:
        size = _size(root, rel)
        present = (root / rel).is_file()
        rows.append({"path": rel, "bytes": size, "present": present})
        total += size
        if not present:
            missing.append(rel)
    return rows, total, missing


def _valid_day(value: str | None) -> bool:
    if not value:
        return False
    try:
        date.fromisoformat(value.strip())
    except ValueError:
        return False
    return True


def _verified_counts(root: Path, docs: Sequence[str]) -> tuple[int, int]:
    verified = 0
    present = 0
    for rel in docs:
        target = root / rel
        if not target.is_file():
            continue
        present += 1
        fields = freshness.front_matter(target.read_text(encoding="utf-8", errors="replace"))
        governs = [one for one in freshness.SEPARATOR.split(fields.get("governs", "")) if one]
        if governs and _valid_day(fields.get("verified")):
            verified += 1
    return verified, present - verified


def _layer_rows(
    root: Path, docs: Sequence[str], all_tracked: Sequence[str]
) -> dict[str, dict[str, Any]]:
    """One row per layer: budget, measured bytes, verdict and layer-specific detail."""
    rows: dict[str, dict[str, Any]] = {}
    constants = {row["id"]: row for row in LAYER_BUDGETS}
    l0 = _size(root, "AGENTS.md")
    rows["L0"] = {
        **constants["L0"],
        "measured_bytes": l0,
        "over": l0 > constants["L0"]["budget_bytes"],
        "over_by": max(0, l0 - constants["L0"]["budget_bytes"]),
    }
    l1 = _size(root, "docs/README.md")
    rows["L1"] = {
        **constants["L1"],
        "measured_bytes": l1,
        "over": l1 > constants["L1"]["budget_bytes"],
        "over_by": max(0, l1 - constants["L1"]["budget_bytes"]),
    }
    contexts = [
        {"path": rel, "bytes": _size(root, rel)}
        for rel in docs
        if PurePosixPath(rel).name == "CONTEXT.md" and (root / rel).is_file()
    ]
    l2_over = [row for row in contexts if row["bytes"] > constants["L2"]["budget_bytes"]]
    rows["L2"] = {
        **constants["L2"],
        "files": sorted(contexts, key=lambda row: row["path"]),
        "measured_bytes": max((row["bytes"] for row in contexts), default=0),
        "total_bytes": sum(row["bytes"] for row in contexts),
        "over": bool(l2_over),
        "over_by": max(
            (row["bytes"] - constants["L2"]["budget_bytes"] for row in l2_over), default=0
        ),
    }
    pages = [
        rel
        for rel in docs
        if rel.startswith("docs/")
        and rel != "docs/README.md"
        and not rel.startswith(RECORD_PREFIXES)
        and rel not in RECORD_FILES
        and (root / rel).is_file()
    ]
    over_cut = [rel for rel in pages if _size(root, rel) > READ_CUT]
    without = [
        rel
        for rel in over_cut
        if not check_read_cut.has_tldr((root / rel).read_text(encoding="utf-8", errors="replace"))
    ]
    rows["L3"] = {
        **constants["L3"],
        "pages": len(pages),
        "measured_bytes": sum(_size(root, rel) for rel in pages),
        "over_cut": len(over_cut),
        "without_tldr": len(without),
        "offender_paths": sorted(without)[:10],
        "over": bool(without),
        "over_by": len(without),
    }
    records = [rel for rel in docs if rel.startswith(RECORD_PREFIXES) or rel in RECORD_FILES]
    rows["L4"] = {
        **constants["L4"],
        "files": len([rel for rel in records if (root / rel).is_file()]),
        "measured_bytes": sum(_size(root, rel) for rel in records),
        "over": False,
        "over_by": 0,
    }
    spec = len(
        [
            rel
            for rel in all_tracked
            if rel.endswith(".py") or rel in ("Makefile", "harness/harness.toml", "openapi.json")
        ]
    )
    rows["L5"] = {
        **constants["L5"],
        "files": spec,
        "measured_bytes": 0,
        "over": False,
        "over_by": 0,
    }
    return rows


def _always_read(root: Path) -> dict[str, Any]:
    pages, total, missing = _files_in(root, ALWAYS_READ_FILES)
    return {
        "files": list(ALWAYS_READ_FILES),
        "pages": pages,
        "missing": missing,
        "bytes": total,
        "tokens_approx": total // 4,
        "budget_bytes": ALWAYS_READ_BUDGET,
        "over": total > ALWAYS_READ_BUDGET,
        "over_by": max(0, total - ALWAYS_READ_BUDGET),
        "ratio": round(total / ALWAYS_READ_BUDGET, 2),
    }


def _tasks(root: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for task in TASKS:
        minimal, minimal_bytes, minimal_missing = _files_in(root, task["minimal"])
        linked, linked_bytes, linked_missing = _files_in(root, task["linked"])
        rows.append(
            {
                "id": task["id"],
                "name": task["name"],
                "minimal": minimal,
                "minimal_bytes": minimal_bytes,
                "minimal_tokens_approx": minimal_bytes // 4,
                "minimal_missing": minimal_missing,
                "linked": linked,
                "linked_bytes": linked_bytes,
                "linked_tokens_approx": linked_bytes // 4,
                "linked_missing": linked_missing,
                "budget_bytes": TASK_BUDGET,
                "over": minimal_bytes > TASK_BUDGET,
                "over_by": max(0, minimal_bytes - TASK_BUDGET),
            }
        )
    return rows


def _red_gates(root: Path) -> dict[str, int]:
    """Exit codes of the doc gates that exist under `root`; absent gates are not tested."""
    found: dict[str, int] = {}
    for name, script, extra in RED_GATES:
        target = root / script
        if not target.is_file():
            continue
        done = proc.run([sys.executable, str(target), *extra], cwd=root, timeout=120)
        found[name] = done.code
    return found


def _over_budget_facts(doc: dict[str, Any]) -> list[dict[str, Any]]:
    """Every over-budget fact with a stable identity and the number the floor pins."""
    found: list[dict[str, Any]] = []
    layers = doc["layers"]
    for layer_id in ("L0", "L1"):
        row = layers[layer_id]
        if row["over"]:
            found.append(
                {
                    "id": layer_id,
                    "number": row["measured_bytes"],
                    "measure": "measured_bytes",
                    "identity": f"{layer_id} {row['name']} {row['target']} bytes",
                    "line": (
                        f"{layer_id} {row['name']} {row['target']} is "
                        f"{row['measured_bytes']} B, over the {row['budget_bytes']} B budget "
                        f"by {row['over_by']} B"
                    ),
                }
            )
    row = layers["L2"]
    if row["over"]:
        worst = max(row["files"], key=lambda item: item["bytes"])
        found.append(
            {
                "id": "L2",
                "number": worst["bytes"],
                "measure": "bytes",
                "identity": f"L2 {worst['path']} bytes",
                "line": (
                    f"L2 {worst['path']} is {worst['bytes']} B, over the "
                    f"{row['budget_bytes']} B budget by "
                    f"{worst['bytes'] - row['budget_bytes']} B"
                ),
            }
        )
    row = layers["L3"]
    if row["over"]:
        found.append(
            {
                "id": "L3",
                "number": row["without_tldr"],
                "measure": "without_tldr",
                "identity": (
                    f"L3 pages over {READ_CUT} B with no TL;DR in the first {TLDR_LINES} lines"
                ),
                "line": (
                    f"L3 {row['without_tldr']} of {row['pages']} L3 page(s) are over "
                    f"{READ_CUT} B with no TL;DR in the first {TLDR_LINES} lines "
                    f"(e.g. {', '.join(row['offender_paths'][:3])})"
                ),
            }
        )
    stack = doc["always_read"]
    if stack["over"]:
        found.append(
            {
                "id": "always_read",
                "number": stack["bytes"],
                "measure": "bytes",
                "identity": "always-read stack bytes",
                "line": (
                    f"always-read stack is {stack['bytes']} B, over the "
                    f"{stack['budget_bytes']} B budget by {stack['over_by']} B"
                ),
            }
        )
    for task in doc["tasks"]:
        if task["over"]:
            found.append(
                {
                    "id": task["id"],
                    "number": task["minimal_bytes"],
                    "measure": "minimal_bytes",
                    "identity": f"{task['id']} minimal routed set bytes",
                    "line": (
                        f"{task['id']} {task['name']} minimal routed set is "
                        f"{task['minimal_bytes']} B, over the {task['budget_bytes']} B first "
                        f"ratchet by {task['over_by']} B"
                    ),
                }
            )
    return found


def violations(doc: dict[str, Any]) -> list[str]:
    """Every over-budget fact, one line each; empty means the measured tree fits the data."""
    return [row["line"] for row in _over_budget_facts(doc)]


def load_baseline(path: Path) -> dict[str, dict[str, Any]]:
    """The recorded floor's rows; an absent file is an empty floor (every violation is new)."""
    if not path.is_file():
        return {}
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
        rows = document["violations"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise Unmeasurable(f"unreadable baseline {path}: {exc}") from exc
    if not isinstance(rows, dict):
        raise Unmeasurable(f"baseline {path} has no violations map")
    floor: dict[str, dict[str, Any]] = {}
    for key, entry in rows.items():
        if not isinstance(entry, dict) or not isinstance(entry.get("number"), int):
            raise Unmeasurable(f"baseline {path} entry {key!r} has no integer number")
        floor[str(key)] = {**entry, "number": int(entry["number"])}
    return floor


def compare_floor(
    doc: dict[str, Any], floor: dict[str, dict[str, Any]]
) -> tuple[list[str], dict[str, Any]]:
    """Compare today's violations with the recorded floor; a subset or lower number is green."""
    rows = _over_budget_facts(doc)
    current = {row["id"]: row for row in rows}
    findings: list[str] = []
    new = sorted(set(current) - set(floor))
    for key in new:
        findings.append(f"new violation not in the recorded floor: {current[key]['line']}")
    grew = sorted(
        key
        for key in set(current) & set(floor)
        if current[key]["number"] > floor[key]["number"]
    )
    for key in grew:
        findings.append(
            f"recorded floor entry grew: {key} {floor[key]['number']} -> "
            f"{current[key]['number']} — {current[key]['line']} (a floor may only lower)"
        )
    accepted = sorted(
        key
        for key in set(current) & set(floor)
        if current[key]["number"] <= floor[key]["number"]
    )
    info = {
        "pinned": len(floor),
        "current": len(current),
        "accepted": accepted,
        "new": new,
        "grew": grew,
        "settled": sorted(set(floor) - set(current)),
    }
    return findings, info


def _baseline_document(entries: dict[str, dict[str, Any]]) -> dict[str, Any]:
    return {
        "schema": 1,
        "gate": "scripts/context_budget.py",
        "note": BASELINE_NOTE,
        "pinned": len(entries),
        "violations": {key: entries[key] for key in sorted(entries)},
    }


def write_baseline(
    root: Path, target: Path, tracked: Sequence[str] | None = None
) -> int:
    """Record today's violations; refuse to add a row or raise a recorded number."""
    document = measure(root, tracked)
    current = {row["id"]: row for row in _over_budget_facts(document)}
    prior = load_baseline(target)
    if target.is_file():
        added = sorted(set(current) - set(prior))
        grown = sorted(
            key
            for key in set(current) & set(prior)
            if current[key]["number"] > prior[key]["number"]
        )
        if added or grown:
            for key in added:
                print(
                    f"context-budget baseline: refuses to add {key} "
                    f"({current[key]['number']} {current[key]['measure']}) — fix the violation "
                    "or record it only with review"
                )
            for key in grown:
                print(
                    f"context-budget baseline: refuses to raise {key} "
                    f"({prior[key]['number']} -> {current[key]['number']}) — a recorded floor "
                    "may only lower"
                )
            return 1
    entries: dict[str, dict[str, Any]] = {}
    for key in sorted(current):
        row = current[key]
        old = prior.get(key, {})
        entries[key] = {
            "identity": old.get("identity", row["identity"]),
            "measure": old.get("measure", row["measure"]),
            "number": row["number"],
            "reason": old.get("reason", FLOOR_DEFAULTS["reason"]),
            "owner": old.get("owner", FLOOR_DEFAULTS["owner"]),
            "reversal": old.get("reversal", FLOOR_DEFAULTS["reversal"]),
        }
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(_baseline_document(entries), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"context-budget baseline: pinned {len(entries)} violation(s) -> {target.name}")
    return 0


def measure(root: Path, tracked: Sequence[str] | None = None) -> dict[str, Any]:
    """Measure every budget and compose the scoreboard; `Unmeasurable` when nothing can be read."""
    try:
        docs = list(tracked) if tracked is not None else check_read_cut.tracked_md(root)
    except check_read_cut.Unmeasurable as exc:
        raise Unmeasurable(str(exc)) from exc
    if "AGENTS.md" not in docs or not (root / "AGENTS.md").is_file():
        raise Unmeasurable(f"root AGENTS.md is missing under {root} — L0 is not measurable")
    if "docs/README.md" not in docs or not (root / "docs/README.md").is_file():
        raise Unmeasurable(f"docs/README.md is missing under {root} — L1 is not measurable")
    try:
        all_tracked = context_map.tracked_all(root)
    except context_map.Unmeasurable as exc:
        raise Unmeasurable(str(exc)) from exc
    layers = _layer_rows(root, docs, all_tracked)
    stack = _always_read(root)
    tasks = _tasks(root)
    verified, unverified = _verified_counts(root, docs)
    duplicate = docs_dupes.rule_report(root, docs)
    graph = context_map.index(root)["link_graph"]
    cut = check_read_cut.scan(root, docs)
    present_docs = [rel for rel in docs if (root / rel).is_file()]
    scoreboard = {
        "tracked_doc_files": len(docs),
        "tracked_doc_bytes": sum(_size(root, rel) for rel in docs),
        "always_read_bytes": stack["bytes"],
        "always_read_budget": ALWAYS_READ_BUDGET,
        "always_read_over_by": stack["over_by"],
        "task_minimal_bytes": {task["id"]: task["minimal_bytes"] for task in tasks},
        "task_linked_bytes": {task["id"]: task["linked_bytes"] for task in tasks},
        "verified_pages": verified,
        "unverified_pages": unverified,
        "duplicate_rules": {
            "rules": duplicate["rules"],
            "in_scope_docs": duplicate["in_scope_docs"],
            "restatements": duplicate["restatements"],
            "avg": duplicate["avg"],
            "per_rule": duplicate["per_rule"],
        },
        "orphans": {
            "documents": graph["documents"],
            "orphan_docs": graph["orphan_docs"],
            "orphan_bytes": graph["orphan_bytes"],
            "adr_total": graph["adr_total"],
            "adr_orphans": graph["adr_orphans"],
            "adr_readme_links": graph["adr_readme_links"],
            "reachable_from_entries": graph["reachable_from_entries"],
        },
        "read_cut": {
            "scope_pages": cut["scope_pages"],
            "over_cut": cut["over_cut"],
            "with_tldr": cut["with_tldr"],
            "offenders": len(cut["offenders"]),
        },
        "red_gates": _red_gates(root),
    }
    document: dict[str, Any] = {
        "schema": 1,
        "token_note": APPROXIMATION_NOTE,
        "tracked_docs": {
            "files": len(docs),
            "present_files": len(present_docs),
            "bytes": scoreboard["tracked_doc_bytes"],
            "lines": sum(
                len((root / rel).read_text(encoding="utf-8", errors="replace").splitlines())
                for rel in present_docs
            ),
        },
        "layers": layers,
        "always_read": stack,
        "tasks": tasks,
        "scoreboard": scoreboard,
    }
    document["violations"] = violations(document)
    return document


def _serialized(document: dict[str, Any]) -> str:
    return json.dumps(document, indent=2, sort_keys=True) + "\n"


def _human(document: dict[str, Any], floor: dict[str, Any] | None = None) -> str:
    lines: list[str] = []
    for layer_id in ("L0", "L1", "L2", "L3", "L4", "L5"):
        row = document["layers"][layer_id]
        if layer_id in ("L0", "L1"):
            state = f"{row['measured_bytes']} / {row['budget_bytes']} B"
            verdict = "OVER" if row["over"] else "ok"
        elif layer_id == "L2":
            state = (
                f"{len(row['files'])} file(s), max {row['measured_bytes']} / "
                f"{row['budget_bytes']} B"
            )
            verdict = "OVER" if row["over"] else "ok"
        elif layer_id == "L3":
            state = f"{row['pages']} page(s), {row['without_tldr']} over cut without TL;DR"
            verdict = "OVER" if row["over"] else "ok"
        else:
            state = f"{row['files']} file(s), not read before a task"
            verdict = "not read"
        lines.append(f"{layer_id} {row['name']}: {state} ({verdict})")
    stack = document["always_read"]
    lines.append(
        f"always-read stack: {stack['bytes']} B (~{stack['tokens_approx']} tok, "
        f"{stack['ratio']}x the {stack['budget_bytes']} B line) — "
        f"{'OVER' if stack['over'] else 'ok'}"
    )
    for task in document["tasks"]:
        lines.append(
            f"{task['id']} {task['name']}: minimal {task['minimal_bytes']} B "
            f"(~{task['minimal_tokens_approx']} tok), linked {task['linked_bytes']} B — "
            f"{'OVER' if task['over'] else 'ok'}"
        )
    board = document["scoreboard"]
    lines.append(
        f"scoreboard: docs {board['tracked_doc_files']} files / {board['tracked_doc_bytes']} B · "
        f"verified {board['verified_pages']} / unverified {board['unverified_pages']} · "
        f"rule restatements avg {board['duplicate_rules']['avg']} "
        f"({board['duplicate_rules']['rules']} rules) · "
        f"orphans {board['orphans']['orphan_docs']} of {board['orphans']['documents']} · "
        f"read-cut offenders {board['read_cut']['offenders']} of {board['read_cut']['over_cut']} · "
        f"red doc gates {sum(1 for code in board['red_gates'].values() if code != 0)}"
    )
    if floor is not None:
        lines.append(
            f"recorded floor: {len(floor['accepted'])} accepted of {floor['pinned']} pinned "
            f"violation(s); {len(floor['new'])} new, {len(floor['grew'])} grown, "
            f"{len(floor['settled'])} settled"
        )
        for row in _over_budget_facts(document):
            state = "accepted" if row["id"] in floor["accepted"] else "open"
            lines.append(f"  {state}: {row['line']}")
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Layer budgets, read stacks and the docs scoreboard."
    )
    parser.add_argument(
        "--root", default=str(ROOT), help="repository root (default: this checkout)"
    )
    parser.add_argument("--json", action="store_true", help="print the measured document as JSON")
    parser.add_argument(
        "--check", action="store_true", help="0 at floor · 1 new/grown · 2 not measured"
    )
    parser.add_argument("--write", action="store_true", help="write the scoreboard JSON")
    parser.add_argument("--out", default=DEFAULT_EVIDENCE, help="scoreboard JSON path")
    parser.add_argument(
        "--baseline", default=DEFAULT_BASELINE, help="recorded-floor baseline JSON path"
    )
    parser.add_argument(
        "--write-baseline",
        action="store_true",
        help="lower the recorded floor to today's violations (refuses raises)",
    )
    parser.add_argument(
        "--check-evidence", action="store_true", help="red when the stored scoreboard is stale"
    )
    args = parser.parse_args(argv)
    root = Path(args.root)
    try:
        if args.check_evidence:
            target = _resolve(root, args.out)
            if not target.is_file():
                raise Unmeasurable(f"no scoreboard at {target} — run --write once")
            if target.read_text(encoding="utf-8") != _serialized(measure(root)):
                print(f"context-budget: STALE — {target} differs from this tree; run --write")
                return 1
            print(f"context-budget: green — {target.name} matches this tree")
            return 0
        if args.write_baseline:
            return write_baseline(root, _resolve(root, args.baseline))
        document = measure(root)
        if args.write:
            target = _resolve(root, args.out)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(_serialized(document), encoding="utf-8")
            print(
                f"context-budget: wrote {target.name} — always-read "
                f"{document['always_read']['bytes']} B, "
                f"{len(document['violations'])} budget violation(s)"
            )
            return 0
        if args.json:
            print(_serialized(document), end="")
            return 0
        baseline = load_baseline(_resolve(root, args.baseline))
        findings, info = compare_floor(document, baseline)
        if args.check:
            if findings:
                for line in findings:
                    print(f"context-budget: {line}")
                print(
                    f"context-budget: check red — {len(findings)} violation(s) outside the "
                    f"recorded floor; {len(info['accepted'])} accepted of {info['pinned']} "
                    f"pinned; always-read {document['always_read']['bytes']} B"
                )
                return 1
            settled = (
                f", {len(info['settled'])} settled — run --write-baseline to lower"
                if info["settled"]
                else ""
            )
            if not info["current"]:
                suffix = (
                    f" · recorded floor {info['pinned']} pinned{settled}"
                    if info["pinned"]
                    else ""
                )
                print(
                    f"context-budget: check green — within budget{suffix} · "
                    f"always-read {document['always_read']['bytes']} B"
                )
            else:
                print(
                    f"context-budget: check green — at the recorded floor: "
                    f"{len(info['accepted'])} accepted violation(s) of {info['pinned']} pinned"
                    f"{settled} · always-read {document['always_read']['bytes']} B"
                )
            return 0
        print(_human(document, info), end="")
        return 0
    except Unmeasurable as exc:
        print(f"context-budget: NOT MEASURED — {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
