"""`scripts_inventory.py`: the scripts/ register — registration, the count ratchet, the census.

Two facts about the top level of `scripts/`, each with one owner:

* **`harness/scripts.toml`** is the register: one row per top-level `scripts/*.py` stating its
  `role` (from `docs/harness/MAP.md`: gate · view · probe · library · registry · generated) and
  `owner` (the subsystem that answers when it reds), plus `ceiling` and dated `[[raise]]` rows.
* **`scripts/scripts_inventory.json`** is the derived census this script writes: role, owner, make
  verb/targets, selftest rows, callers (Makefile/scripts/tests/docs/CI), test, reachability, date.

**Registration (the gate is `scripts/tests/test_scripts_inventory.py`).** A top-level script is
registered when a real root `Makefile` recipe line runs it (`harness.core.registry.script_commands`
owns that scan) **or** `harness/scripts.toml` has a row with a role in `ROLES` and an `owner` in
`OWNERS`; anything else is unregistered: exit 1 naming the script and the two ways out.

**The ratchet.** `ceiling` caps the number of top-level `scripts/*.py` files (the package marker
counted). A merge that adds one retires one, or records a `[[raise]]` row (`date` + `why`) and
raises `ceiling`: `ceiling <= base_ceiling + len(raises)`, and `base_ceiling` may not exceed the
pinned `OPENING_CEILING` — a re-based cap is red like a silent bump. Every granted slot carries a
reason a reviewer can argue with. `--write` never touches the ceiling.

Exit: 0 measured and passing · 1 a red (unregistered, bad row, ratchet, stale inventory) ·
2 NOT MEASURED (no `scripts/` directory).

    uv run python scripts/scripts_inventory.py             # the inventory, one row per script
    uv run python scripts/scripts_inventory.py --json      # the inventory, as data
    uv run python scripts/scripts_inventory.py --check     # is the committed census this tree?
    uv run python scripts/scripts_inventory.py --gate      # register + ratchet + drift (the gate)
    uv run python scripts/scripts_inventory.py --write     # regenerate the inventory JSON

**What this cannot see.** Whether a row's role or owner is the right one (a review decision, not a
measurement); whether a make verb is a good verb (`scripts/explain_targets.py` owns that); whether
anything invokes a script (`scripts/reachable.py` owns the edges); an unparsable `selftest.toml`.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.registry import script_commands  # noqa: E402  # pyrefly: ignore[missing-import]

REGISTRY = "harness/scripts.toml"
INVENTORY = "scripts/scripts_inventory.json"
#: `base_ceiling` at the register's opening; a granted slot is a dated `[[raise]]` row above it.
OPENING_CEILING = 186
#: `docs/harness/MAP.md`'s role set. A row outside it is not a decision anyone agreed to.
ROLES = ("gate", "view", "probe", "library", "registry", "generated")
#: The subsystems that answer for a script; each is named with its governing doc in the register.
OWNERS = ("harness", "docs", "sizes", "landing", "lake", "composition", "corpus", "product")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
#: Carried in the JSON: a reader who finds the file alone is told what owns it and how to refresh.
NOTE = (
    "Derived census of every top-level `scripts/*.py`, written by "
    "`uv run python scripts/scripts_inventory.py --write` (also `scripts/rederive.py`). The "
    "register `harness/scripts.toml` owns role, owner and the count ceiling; this file is the "
    "reading, never the rule. Do not edit by hand."
)
RETIRE = (
    'retire one (docs/harness/MAP.md "Graduation": delete the file, its row and its test) or buy a '
    "slot with a dated [[raise]] row (date + why) and raise `ceiling` by one"
)


def top_level(root: Path = ROOT) -> tuple[str, ...]:
    """Every top-level `scripts/*.py` as a stem, sorted — the package marker `__init__` included."""
    return tuple(sorted(path.stem for path in (root / "scripts").glob("*.py")))


def load_register(root: Path = ROOT) -> dict[str, Any]:
    """`harness/scripts.toml` as data; a missing file is an empty register (nothing registered)."""
    path = root / REGISTRY
    if not path.is_file():
        return {}
    parsed = tomllib.loads(path.read_text(encoding="utf-8"))
    return parsed if isinstance(parsed, dict) else {}


def rows(root: Path = ROOT) -> dict[str, Any]:
    """The `[scripts]` table of the register, keyed by script stem."""
    table = load_register(root).get("scripts", {})
    return table if isinstance(table, dict) else {}


def make_verbs(root: Path = ROOT) -> set[str]:
    """Top-level script stems a real root-Makefile recipe line runs — `script_commands`'s scan."""
    return {
        Path(path).stem for path in script_commands(root) if Path(path).parent == Path("scripts")
    }


def row_problem(name: str, row: Any) -> str | None:
    """Why one register row is not a registration, or None when it states role + owner."""
    if not isinstance(row, dict):
        return f"`{name}` in {REGISTRY}: row is not a table with `role` and `owner`"
    role, owner = row.get("role"), row.get("owner")
    if role not in ROLES:
        return (
            f"`{name}` in {REGISTRY}: role {role!r} is not one of {', '.join(ROLES)}"
            " (docs/harness/MAP.md)"
        )
    if not isinstance(owner, str) or owner not in OWNERS:
        return f"`{name}` in {REGISTRY}: owner {owner!r} is not one of {', '.join(OWNERS)}"
    return None


def unregistered(root: Path = ROOT) -> tuple[str, ...]:
    """Top-level scripts with no make verb and no valid register row — the gate's question."""
    verbs = make_verbs(root)
    table = rows(root)
    return tuple(
        name
        for name in top_level(root)
        if name not in verbs and row_problem(name, table.get(name)) is not None
    )


def registry_problems(root: Path = ROOT) -> tuple[str, ...]:
    """The register against the tree: a missing or unparseable file, phantom rows, bad rows."""
    path = root / REGISTRY
    if not path.is_file():
        return (f"{REGISTRY} is missing — the register is the authority; restore it",)
    try:
        register = load_register(root)
    except tomllib.TOMLDecodeError as exc:
        return (f"{REGISTRY} does not parse: {exc}",)
    table = rows(root)
    present = set(top_level(root))
    problems: list[str] = []
    for name, row in sorted(table.items()):
        if name not in present:
            problems.append(
                f"{REGISTRY} has a row for `{name}` and scripts/{name}.py is not on this tree —"
                " delete the row (retirement is file + row + test)"
            )
            continue
        if (problem := row_problem(name, row)) is not None:
            problems.append(problem)
    for key in ("ceiling", "base_ceiling"):
        if not isinstance(register.get(key), int):
            problems.append(f"{REGISTRY}: `{key}` must be an integer (the count ratchet reads it)")
    if "raise" in register and not isinstance(register["raise"], list):
        problems.append(f"{REGISTRY}: `[[raise]]` must be an array of tables")
    return tuple(problems)


def ratchet_problems(root: Path = ROOT) -> tuple[str, ...]:
    """The ceiling against the tree's population, and every granted slot against its reason."""
    register = load_register(root)
    count = len(top_level(root))
    ceiling, base = register.get("ceiling"), register.get("base_ceiling")
    raises = register.get("raise", [])
    problems: list[str] = []
    if not isinstance(ceiling, int) or not isinstance(base, int):
        return (f"{REGISTRY}: `ceiling` and `base_ceiling` must be integers",)
    if not isinstance(raises, list):
        return (f"{REGISTRY}: `[[raise]]` must be an array of tables",)
    if count > ceiling:
        problems.append(f"{count} top-level scripts/*.py exceed the ceiling of {ceiling}: {RETIRE}")
    for index, row in enumerate(raises, 1):
        if not isinstance(row, dict) or not str(row.get("why", "")).strip():
            problems.append(f"{REGISTRY}: [[raise]] #{index} needs a non-empty `why`")
        elif not DATE.match(str(row.get("date", ""))):
            problems.append(f'{REGISTRY}: [[raise]] #{index} needs `date = "YYYY-MM-DD"`')
    if base > OPENING_CEILING:
        problems.append(f"{REGISTRY}: base_ceiling {base} exceeds pinned cap {OPENING_CEILING}")
    if ceiling > base + len(raises):
        problems.append(
            f"{REGISTRY}: ceiling {ceiling} exceeds base_ceiling {base} + {len(raises)} named"
            " raise(s) — a raise is a [[raise]] row with a date and a why, never a silent edit"
        )
    return tuple(problems)


def _targets(root: Path) -> dict[str, list[str]]:
    """Each target's recipe lines, from `reachable_graph.makefile_recipes` (the one parser)."""
    from reachable_graph import makefile_recipes  # pyrefly: ignore[missing-import]

    path = root / "Makefile"
    return makefile_recipes(path.read_text(encoding="utf-8")) if path.is_file() else {}


def _selftest_rows(root: Path) -> dict[str, list[str]]:
    """Which `harness/selftest.toml` rows name each script: instrument, registered, excluded."""
    from harness.core.selftest import load_manifest  # pyrefly: ignore[missing-import]

    path = root / "harness" / "selftest.toml"
    if not path.is_file():
        return {}
    manifest = load_manifest(path)
    found: dict[str, list[str]] = {}
    for row in manifest.rows:
        if row.entry.startswith("scripts/") and "/" not in row.entry[8:]:
            found.setdefault(Path(row.entry).stem, []).append("instrument")
    for named in manifest.registered:
        if named.entry.startswith("scripts/") and "/" not in named.entry[8:]:
            found.setdefault(Path(named.entry).stem, []).append("registered")
    for stem in top_level(root):
        rel = f"scripts/{stem}.py"
        for exclusion in manifest.excluded:
            if Path(rel).match(exclusion.glob):
                found.setdefault(stem, []).append(f"excluded:{exclusion.glob}")
    return found


def _callers(root: Path, targets: dict[str, list[str]]) -> dict[str, dict[str, list[str]]]:
    """Every caller of each top-level script by kind: make, scripts, tests, docs, ci.

    `docs` is documentation a reader opens (`docs/`, a `CONTEXT.md`, a `README.md`), never a
    receipt: `evidence/` holds worklogs and records and the root `STATE.md` is the next lane's
    page — each quotes a path without calling it, and a note must not bless a dead script.
    """
    from reachable_edges import code_edges  # pyrefly: ignore[missing-import]
    from reachable_graph import (  # pyrefly: ignore[missing-import]
        MODULE_PATH,
        SKIP_DIRS,
        Name,
        modules,
        path_roots,
        test_files,
    )

    found: dict[str, set[str]] = {}

    def add(kind: str, stem: str, where: str) -> None:
        found.setdefault(stem, set()).add(f"{kind}:{where}")

    for target, lines in targets.items():
        for line in lines:
            for hit in MODULE_PATH.findall(line):
                if hit.startswith("scripts/") and "/" not in hit[8:]:
                    add("make", Path(hit).stem, target)
    files, tests = modules(root), test_files(root)
    sources = {**files, **tests}
    names = Name(sources, path_roots(root))
    for rel, path in sorted(sources.items()):
        text = path.read_text(encoding="utf-8", errors="ignore")
        kind = "tests" if rel in tests else "scripts"
        for edge in code_edges(rel, text, names):
            if edge.dst.startswith("scripts/") and "/" not in edge.dst[8:]:
                add(kind, Path(edge.dst).stem, rel)
    for base, subdirs, names_ in os.walk(root):
        subdirs[:] = [d for d in subdirs if d not in SKIP_DIRS]
        for filename in names_:
            path = Path(base) / filename
            rel = path.relative_to(root).as_posix()
            if rel.startswith(".github/workflows/"):
                kind = "ci"
            elif filename.endswith(".md") and not rel.startswith(("evidence/", "STATE.md")):
                kind = "docs"
            else:
                continue
            for hit in MODULE_PATH.findall(path.read_text(encoding="utf-8", errors="ignore")):
                if hit.startswith("scripts/") and "/" not in hit[8:]:
                    add(kind, Path(hit).stem, rel)
    out: dict[str, dict[str, list[str]]] = {}
    for stem, entries in found.items():
        buckets: dict[str, list[str]] = {}
        for entry in entries:
            kind, _, where = entry.partition(":")
            buckets.setdefault(kind, []).append(where)
        out[stem] = {kind: sorted(values) for kind, values in buckets.items()}
    return out


def _reached(root: Path) -> dict[str, dict[str, str]]:
    """Each script's reachability verdict from `scripts/reachable.py`, the one owner of it."""
    import reachable  # pyrefly: ignore[missing-import]

    out: dict[str, dict[str, str]] = {}
    for verdict in reachable.inspect(root):
        if verdict.module.startswith("scripts/") and "/" not in verdict.module[8:]:
            out[Path(verdict.module).stem] = {"state": verdict.state, "via": verdict.reason}
    return out


def _last_change(root: Path) -> dict[str, str]:
    """Last commit date touching each top-level script, read in one `git log` pass."""
    done = proc.run(
        ("git", "log", "--format=@%cs", "--name-only", "--", "scripts/"),
        cwd=root,
        timeout=120,
    )
    if done.code != 0:
        return {}
    found: dict[str, str] = {}
    date = ""
    for line in str(done.stdout).splitlines():
        if line.startswith("@"):
            date = line[1:].strip()
        elif line.strip().startswith("scripts/") and "/" not in line.strip()[8:]:
            found.setdefault(Path(line.strip()).stem, date)
    return found


def build(root: Path = ROOT) -> dict[str, Any]:
    """The derived inventory of every top-level `scripts/*.py`, sorted by name."""
    table = rows(root)
    targets = _targets(root)
    selftest = _selftest_rows(root)
    callers = _callers(root, targets)
    reached = _reached(root)
    dates = _last_change(root)
    scripts: dict[str, Any] = {}
    for name in top_level(root):
        row = table.get(name)
        row = row if isinstance(row, dict) else {}
        bucket = callers.get(name, {})
        test_path = f"scripts/tests/test_{name}.py"
        path = root / "scripts" / f"{name}.py"
        scripts[name] = {
            "role": row.get("role") if isinstance(row.get("role"), str) else None,
            "owner": row.get("owner") if isinstance(row.get("owner"), str) else None,
            "lines": len(path.read_text(encoding="utf-8", errors="ignore").splitlines()),
            "callers": {
                kind: bucket.get(kind, []) for kind in ("make", "scripts", "tests", "docs", "ci")
            },
            "selftest": sorted(set(selftest.get(name, []))),
            "test": test_path if (root / test_path).is_file() else None,
            "reached": reached.get(name, {"state": "not in reachable's universe", "via": ""}),
            "last_change": dates.get(name),
        }
    return {"note": NOTE, "count": len(scripts), "scripts": scripts}


def drift(root: Path = ROOT) -> tuple[str, ...]:
    """Where `scripts/scripts_inventory.json` disagrees with the tree it claims to census."""
    path = root / INVENTORY
    refresh = "run `uv run python scripts/scripts_inventory.py --write`"
    if not path.is_file():
        return (f"{INVENTORY} is missing — {refresh}",)
    try:
        committed = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return (f"{INVENTORY} does not parse ({exc}) — {refresh}",)
    fresh = build(root)
    if committed == fresh:
        return ()
    problems: list[str] = []
    if committed.get("count") != fresh["count"]:
        problems.append(
            f"{INVENTORY}: count {committed.get('count')} != {fresh['count']} — {refresh}"
        )
    old, new = committed.get("scripts", {}), fresh["scripts"]
    for name in sorted(set(old) | set(new)):
        if name not in old:
            problems.append(f"{INVENTORY}: missing row for scripts/{name}.py — {refresh}")
        elif name not in new:
            problems.append(f"{INVENTORY}: stale row for scripts/{name}.py — {refresh}")
        elif old[name] != new[name]:
            fields = sorted(
                key
                for key in set(old[name]) | set(new[name])
                if old[name].get(key) != new[name].get(key)
            )
            problems.append(
                f"{INVENTORY}: scripts/{name}.py differs in {', '.join(fields)} — {refresh}"
            )
    if not problems:
        problems.append(f"{INVENTORY}: header differs from this tree — {refresh}")
    return tuple(problems)


def check(root: Path = ROOT) -> tuple[str, ...]:
    """Every red this register can carry: registration, register rows, ratchet, stale inventory."""
    out: list[str] = []
    missing = unregistered(root)
    if missing:
        out.append(
            f"{len(missing)} top-level script(s) unregistered — give each a make verb or a"
            f" {REGISTRY} row with `role` + `owner`: " + ", ".join(missing)
        )
    out.extend(registry_problems(root))
    out.extend(ratchet_problems(root))
    out.extend(drift(root))
    return tuple(out)


def dump(data: dict[str, Any], root: Path = ROOT) -> None:
    """Write the census JSON to `scripts/scripts_inventory.json`; never touches the register."""
    path = root / INVENTORY
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def write(root: Path = ROOT) -> int:
    """Regenerate `scripts/scripts_inventory.json` from the tree; the count of scripts it wrote."""
    data = build(root)
    dump(data, root)
    return int(data["count"])


def table(data: dict[str, Any]) -> str:
    """One line per top-level script: its role, owner, make verb and reachability."""
    entries = data["scripts"]
    width = max((len(name) for name in entries), default=0)
    lines = []
    for name, row in entries.items():
        verb = ",".join(row["callers"]["make"]) or "-"
        reached = row["reached"]
        role, owner = str(row["role"]), str(row["owner"])
        lines.append(
            f"{name:<{width}}  {role:<8}  {owner:<11}  {verb:<20}"
            f"  {reached['state']}: {reached['via']}"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    """CLI: print the census, write it, or run the gate's checks. Thin over `build`/`check`."""
    first = (__doc__ or "").splitlines()[0]
    parser = argparse.ArgumentParser(description=first)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--json", action="store_true", help="print the inventory as JSON")
    modes.add_argument("--check", action="store_true", help="is the committed census this tree?")
    modes.add_argument(
        "--gate", action="store_true", help="registration + register + ratchet + drift"
    )
    modes.add_argument("--write", action="store_true", help=f"regenerate {INVENTORY}")
    args = parser.parse_args(argv)
    if not (root / "scripts").is_dir():
        print(f"scripts_inventory: NOT MEASURED — no scripts/ directory in {root}", file=sys.stderr)
        return 2
    if args.write:
        count = write(root)
        print(f"scripts_inventory: wrote {INVENTORY} ({count} top-level scripts)")
        return 0
    if args.check:
        drift_problems = drift(root)
        for line in drift_problems:
            print(f"scripts_inventory: {line}", file=sys.stderr)
        if drift_problems:
            return 1
        print(f"scripts_inventory: {INVENTORY} matches this tree")
        return 0
    if args.gate:
        problems = check(root)
        for line in problems:
            print(f"scripts_inventory: {line}", file=sys.stderr)
        if problems:
            return 1
        count = len(top_level(root))
        print(
            f"scripts_inventory: {count} top-level scripts, all registered, ceiling holds,"
            " inventory current"
        )
        return 0
    data = build(root)
    print(json.dumps(data, indent=2) if args.json else table(data))
    return 0


if __name__ == "__main__":  # pragma: no cover - the shell's entry point
    raise SystemExit(main())
