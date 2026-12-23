"""The one manifest for every generated derived artifact, plus check and atomic-commit modes.

Artifact rows name the writer, the outputs it owns, its mode, timeout, check and refresh verbs:

* worktree -- derived from working-tree content/source hashes; checkable on any tree, refreshed
  in place by its writer.
* commit -- the report page and wall certificates name a commit; checked and refreshed only on a
  clean tree, with wall input digests read from the tree's content.

--manifest prints this table, --check names drift without writing, and --commit runs the same
canonical order and commits only derived paths: one tree-derived commit, then a clean-tree commit
for report/wall certificates when they moved. A fresh tree is a no-op.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, NamedTuple

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import rederive  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script
import rederive_docs  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

REPORT_DIR = "harness/report"
REPORT_MD = f"{REPORT_DIR}/report.md"
REPORT_HTML = f"{REPORT_DIR}/report.html"
STAMP_FILE = "scripts/tip_stamps.json"
WORKTREE, COMMIT = "worktree", "commit"
DERIVED_PATHS = frozenset(
    {
        *rederive.DOC_PINS,
        rederive.CLI_IMPORTS,
        rederive.PINS,
        REPORT_MD,
        REPORT_HTML,
        STAMP_FILE,
    }
)


class WallRow(NamedTuple):
    name: str
    timeout: float
    refresh: str


class Artifact(NamedTuple):
    name: str
    writer: str
    paths: tuple[str, ...]
    mode: str
    timeout: float
    check: str
    refresh: str
    walls: tuple[WallRow, ...] = ()


def _base_rows() -> tuple[Artifact, ...]:
    docs = tuple(
        Artifact(
            name,
            script,
            paths,
            WORKTREE,
            300.0,
            " ".join(("python", script, "--check", *flags)),
            " ".join(("python", script, "--write", *flags)),
        )
        for name, script, paths, flags in rederive_docs.STEPS
    )
    return (
        *docs,
        Artifact(
            "script count",
            "scripts/rederive.py",
            (rederive.CLI_IMPORTS,),
            WORKTREE,
            30.0,
            "python scripts/rederive.py --check",
            "python scripts/rederive.py",
        ),
        Artifact(
            "reachable",
            "scripts/rederive.py",
            (rederive.PINS,),
            WORKTREE,
            120.0,
            "python scripts/rederive.py --check",
            "python scripts/rederive.py",
        ),
        Artifact(
            "report page",
            "scripts/report.py",
            (REPORT_MD, REPORT_HTML),
            COMMIT,
            180.0,
            "python scripts/report.py --check",
            "python scripts/report.py",
        ),
        Artifact(
            "wall stamps",
            "scripts/tip_stamps.py",
            (STAMP_FILE,),
            COMMIT,
            900.0,
            "python scripts/tip_stamps.py --signal",
            "python scripts/tip_stamps.py --refresh",
        ),
    )


def _wall_rows() -> tuple[WallRow, ...]:
    import tip_audit  # pyrefly: ignore[missing-import] - the wall table's owner
    import tip_stamps  # pyrefly: ignore[missing-import] - per-wall timeout owner

    return tuple(
        WallRow(
            wall.name,
            tip_stamps.wall_cap(wall.name),
            f"python scripts/tip_stamps.py --refresh --wall {wall.name}",
        )
        for wall in tip_audit.WALLS
    )


def manifest() -> tuple[Artifact, ...]:
    rows = _base_rows()
    return (*rows[:-1], rows[-1]._replace(walls=_wall_rows()))


def as_dict() -> dict[str, Any]:
    return {
        "artifacts": [
            {
                "name": row.name,
                "writer": row.writer,
                "paths": list(row.paths),
                "mode": row.mode,
                "timeout": row.timeout,
                "check": row.check,
                "refresh": row.refresh,
                "walls": [
                    {"name": wall.name, "timeout": wall.timeout, "refresh": wall.refresh}
                    for wall in row.walls
                ],
            }
            for row in manifest()
        ]
    }


def _detail(ran: Any) -> str:
    return (str(ran.stderr).strip() or str(ran.stdout).strip())[-400:]


def _docs_check(root: Path) -> int:
    import reachable  # pyrefly: ignore[missing-import]

    worst = 0
    for row, step in zip(_base_rows(), rederive_docs.STEPS, strict=False):
        if row.mode != WORKTREE or row.writer != step[1]:
            continue
        with reachable.pass_cache():
            ran = proc.run(
                [sys.executable, step[1], "--check", *step[3]],
                cwd=root,
                timeout=row.timeout,
            )
        if ran.code == 0:
            rederive._say(row.name, f"{', '.join(row.paths)} unchanged (--check green)")
        elif ran.code == 1:
            rederive._say(
                row.name,
                f"DRIFT {', '.join(row.paths)} -- {_detail(ran) or 'check exited 1'} "
                "(run `uv run python scripts/rederive.py`)",
            )
            worst = max(worst, 1)
        else:
            rederive._say(row.name, f"refused (--check exit {ran.code}): {_detail(ran)}")
            worst = rederive.REFUSED
    return worst


def _script_count_check(root: Path) -> int:
    scripts = sorted(path for path in (root / "scripts").glob("*.py") if path.name != "__init__.py")
    path = root / rederive.CLI_IMPORTS
    found = rederive.EXPECTED.search(path.read_text(encoding="utf-8"))
    if found is None:
        rederive._say(
            "scripts", f"writer failed: no `EXPECTED = <n>` line in {rederive.CLI_IMPORTS}"
        )
        return rederive.REFUSED
    old = int(found.group(0).split("=")[1])
    if old == len(scripts):
        rederive._say("scripts", f"EXPECTED {old} unchanged ({len(scripts)} scripts/*.py)")
        return 0
    rederive._say(
        "scripts",
        f"DRIFT EXPECTED {old} -> {len(scripts)} in {rederive.CLI_IMPORTS} "
        "(run `uv run python scripts/rederive.py`)",
    )
    return 1


def _reachable_check(root: Path) -> int:
    import reachable  # pyrefly: ignore[missing-import]

    verdicts, live = reachable.judged(root)
    table = reachable.counts(verdicts)
    path = root / rederive.PINS
    pins: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    old = dict(pins.get("pinned", {}))
    states = (reachable.LIVE, reachable.MANUAL, reachable.ONE_SHOT, reachable.ORPHAN)
    new = {state: table[state] for state in states}
    code = 0
    if old == new:
        rederive._say("reachable", f"pinned counts unchanged ({new})")
    else:
        moved = ", ".join(
            f"{key} {old.get(key)} -> {value}"
            for key, value in new.items()
            if old.get(key) != value
        )
        rederive._say("reachable", f"DRIFT pinned {moved} in {rederive.PINS} (run rederive.py)")
        code = 1
    checked = dict(pins)
    checked["pinned"] = new
    problems = reachable.check_lines(verdicts, checked, live)
    for line in problems:
        rederive._say("reachable", f"cannot derive: {line}")
    if problems:
        rederive._say(
            "reachable",
            "a manual/one-shot/orphan/declared row needs a hand `why` and `expires`",
        )
        code = max(code, rederive.UNDERIVED)
    return code


def _report_check(root: Path, clean: bool) -> int:
    if not clean:
        rederive._say(
            "report", "skipped on a dirty tree (the page names a commit) -- commit, then run again"
        )
        return 0
    ran = proc.run([sys.executable, "scripts/report.py", "--check"], cwd=root, timeout=180)
    if ran.code == 0:
        rederive._say("report", "report page unchanged (--check green)")
        return 0
    if ran.code == 1:
        rederive._say(
            "report",
            f"DRIFT {REPORT_MD}, {REPORT_HTML} -- {_detail(ran) or 'values moved'} "
            "(run rederive.py)",
        )
        return 1
    rederive._say("report", f"refused (--check exit {ran.code}): {_detail(ran)}")
    return rederive.REFUSED


def _stamps_check(root: Path, clean: bool) -> int:
    if not clean:
        rederive._say(
            "stamps", "skipped on a dirty tree (a stamp names a commit) -- commit, then run again"
        )
        return 0
    ran = proc.run([sys.executable, "scripts/tip_stamps.py", "--signal"], cwd=root, timeout=120)
    if ran.code == 0:
        rederive._say("stamps", "wall certificates unchanged (--signal green)")
        return 0
    if ran.code == 1:
        rederive._say(
            "stamps",
            f"DRIFT {STAMP_FILE} -- {_detail(ran) or 'HEAD certificate is stale'} "
            "(run rederive.py)",
        )
        return 1
    rederive._say("stamps", f"refused (--signal exit {ran.code}): {_detail(ran)}")
    return rederive.REFUSED


def check(root: Path = ROOT) -> int:
    worst = max([_docs_check(root), _script_count_check(root), _reachable_check(root)])
    clean = rederive._clean(root)
    worst = max([worst, _report_check(root, clean), _stamps_check(root, clean)])
    if worst == 0:
        rederive._say("check", "every derived artifact matches this tree -- nothing to refresh")
    elif worst == rederive.UNDERIVED:
        rederive._say("check", "drift or a hand decision named above -- nothing was written")
    else:
        rederive._say("check", "a writer refused -- see the lines above")
    return worst


def _status(root: Path) -> tuple[list[str] | None, str]:
    ran = proc.run(("git", "status", "--porcelain", "--untracked-files=all"), cwd=root, timeout=60)
    if ran.code != 0:
        return None, _detail(ran) or f"git status exited {ran.code}"
    paths: list[str] = []
    for line in str(ran.stdout).splitlines():
        if not line.strip():
            continue
        path = line[3:].strip()
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        paths.append(path.strip('"'))
    return paths, ""


def _commit_paths(root: Path, message: str, paths: list[str]) -> int:
    foreign = [path for path in paths if path not in DERIVED_PATHS]
    if foreign:
        rederive._say(
            "commit", f"refused: non-derived path(s) would be committed: {', '.join(foreign)}"
        )
        return rederive.REFUSED
    added = proc.run(("git", "add", "--", *paths), cwd=root, timeout=60)
    if added.code != 0:
        rederive._say("commit", f"git add failed: {_detail(added)}")
        return rederive.REFUSED
    ran = proc.run(("git", "commit", "-q", "-m", message, "--", *paths), cwd=root, timeout=120)
    if ran.code != 0:
        rederive._say("commit", f"git commit failed: {_detail(ran)}")
        return rederive.REFUSED
    sha = proc.run(("git", "rev-parse", "--short", "HEAD"), cwd=root, timeout=60)
    rederive._say(
        "commit",
        f"{(str(sha.stdout).strip() or 'HEAD')}: {message} ({len(paths)} derived file(s))",
    )
    return 0


def commit(root: Path = ROOT) -> int:
    dirty, why = _status(root)
    if dirty is None:
        rederive._say("commit", f"refused: cannot read git status: {why}")
        return rederive.REFUSED
    foreign = [path for path in dirty if path not in DERIVED_PATHS]
    if foreign:
        rederive._say(
            "commit",
            "refused: commit or stash non-derived changes first: " + ", ".join(foreign),
        )
        return rederive.REFUSED
    worst = max(
        [
            rederive._docs(root, rederive._say),
            rederive._script_count(root),
            rederive._reachable(root),
        ]
    )
    if worst != 0:
        rederive._say("commit", "tree-derived writers did not finish green -- nothing committed")
        return worst
    paths, why = _status(root)
    if paths is None:
        return rederive.REFUSED
    commits = 0
    if paths:
        code = _commit_paths(root, "chore(derived): refresh tree-derived artifacts", paths)
        if code != 0:
            return code
        commits += 1
    clean = rederive._clean(root)
    worst = max([rederive._report(root, clean), rederive._stamps(root, clean)])
    if worst != 0:
        rederive._say("commit", "commit-pinned writers did not finish green -- see above")
        return worst
    paths, why = _status(root)
    if paths is None:
        return rederive.REFUSED
    if paths:
        code = _commit_paths(root, "chore(derived): refresh report and wall certificates", paths)
        if code != 0:
            return code
        commits += 1
    if commits == 0:
        rederive._say("commit", "nothing to commit -- every derived artifact matches this tree")
    else:
        rederive._say("commit", f"committed {commits} derived refresh commit(s) in one run")
    return 0


def check_then_refresh(root: Path = ROOT, run: Any = proc.run) -> tuple[int, str]:
    checked = run((sys.executable, "scripts/rederive.py", "--check"), cwd=root, timeout=600)
    if checked.code == 0:
        return 0, "rederive --check green (nothing to refresh)"
    ran = run((sys.executable, "scripts/rederive.py"), cwd=root, timeout=600)
    tail = (str(ran.stdout) + "\n" + str(ran.stderr)).strip().splitlines()
    return ran.code, tail[-1][:160] if tail else f"rederive exited {ran.code}"


def dispatch(mode: str, root: Path = ROOT) -> int:
    if mode == "--manifest":
        print(json.dumps(as_dict(), indent=2, sort_keys=True))
        return 0
    if mode == "--check":
        return check(root)
    return commit(root)
