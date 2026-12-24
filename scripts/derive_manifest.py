"""One ownership manifest for derived artifacts: classes, writers, check and atomic commit modes.

Every generated path carries one class (tree, line, codegen, commit, section, hand), owner/writer:

* tree -- derived from working-tree content/source hashes; refreshed by its writer.
* line -- mixed hand test content plus integration-owned pinned lines (line_patterns).
* codegen -- OpenAPI spec and TS client, written by `make docs-openapi`; check `make docs-drift`.
* commit -- report page and wall certificates naming a clean commit.
* section -- a generated block between markers inside a hand document; prose stays source-owned.
* hand -- source-owned path with no auto writer (conflicts route to the owner, never `--ours`).

--manifest prints writers plus ownership, --ownership prints the ownership JSON callers consume,
--check names drift without writing, and --commit runs the canonical writer order and commits only
manifest-owned paths: one tree-derived commit, then a clean-tree commit for report/wall stamps.
Coverage is fail-closed: an owned path missing a writer/check, an unowned artifact path, a missing
section marker or a documented generated path absent from the manifest refuses with exit 2.
"""

from __future__ import annotations

import json
import re
import sys
import tempfile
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
SCHEMA_DOC = "docs/schema.md"
SCHEMA_BEGIN = "<!-- GENERATED-DDL: begin (scripts/gen_schema_doc.py) -->"
SCHEMA_END = "<!-- GENERATED-DDL: end -->"
OPENAPI_JSON = "openapi.json"
API_CLIENT = "frontend/src/lib/api/generated/client.ts"
SIZE_PINS_TEST = rederive_docs.SIZE_PINS_TEST
CLI_IMPORTS_TEST = rederive.CLI_IMPORTS
VIEW_SCRIPT = "scripts/view.py"
VULTURE_BASELINE = "backend/vulture_baseline.txt"
WORKTREE, COMMIT, HAND, DATABASE = "worktree", "commit", "hand", "database"
TREE, LINE, CODEGEN, COMMIT_CLASS, SECTION, HAND_CLASS = (
    "tree",
    "line",
    "codegen",
    "commit",
    "section",
    "hand",
)
STYLE_ROWS = rederive_docs.STYLE_ROWS
CURATED_FONTS = rederive_docs.CURATED_FONTS
CLASSES = (TREE, LINE, CODEGEN, COMMIT_CLASS, SECTION, HAND_CLASS)
DERIVED_CLASSES = frozenset({TREE, LINE, CODEGEN, COMMIT_CLASS})
WHOLE_DERIVED_CLASSES = frozenset({TREE, CODEGEN, COMMIT_CLASS})
LINE_PIN_PATTERNS: dict[str, tuple[str, ...]] = {
    SIZE_PINS_TEST: (
        r'^PINNED_ROWS_50 = "[0-9a-f]{64}"$',
        r'^PINNED_WRITTEN_50 = "[0-9a-f]{64}"$',
    ),
    CLI_IMPORTS_TEST: (r"^EXPECTED = \d+$",),
}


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


class Owner(NamedTuple):
    path: str
    artifact: str
    ownership_class: str
    owner: str
    writer: str
    pr_may_edit: bool
    mode: str
    check: str
    refresh: str
    line_patterns: tuple[str, ...] = ()
    markers: tuple[str, str] = ()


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
            "openapi codegen",
            "make docs-openapi",
            (OPENAPI_JSON, API_CLIENT),
            WORKTREE,
            300.0,
            "make docs-drift",
            "make docs-openapi",
        ),
        Artifact(
            "schema doc",
            "scripts/gen_schema_doc.py",
            (SCHEMA_DOC,),
            DATABASE,
            120.0,
            "python scripts/gen_schema_doc.py --check",
            "python scripts/gen_schema_doc.py",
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


def _owners() -> tuple[Owner, ...]:
    rows = {row.name: row for row in _base_rows()}

    def derived(
        path: str,
        artifact: str,
        ownership_class: str,
        pr_may_edit: bool = False,
        patterns: tuple[str, ...] = (),
    ) -> Owner:
        row = rows[artifact]
        return Owner(
            path,
            artifact,
            ownership_class,
            "integration/wave",
            row.writer,
            pr_may_edit,
            row.mode,
            row.check,
            row.refresh,
            patterns,
        )

    return (
        derived("docs/concepts.md", "concepts", TREE),
        derived("scripts/concepts.json", "concepts", TREE),
        derived("scripts/size_budgets.json", "size pins", TREE),
        derived(SIZE_PINS_TEST, "size pins", LINE, True, LINE_PIN_PATTERNS[SIZE_PINS_TEST]),
        derived("scripts/scripts_inventory.json", "scripts inventory", TREE),
        derived(CLI_IMPORTS_TEST, "script count", LINE, True, LINE_PIN_PATTERNS[CLI_IMPORTS_TEST]),
        derived(rederive.PINS, "reachable", TREE),
        derived(STYLE_ROWS, "style rows", TREE),
        derived(CURATED_FONTS, "face css", TREE),
        derived(OPENAPI_JSON, "openapi codegen", CODEGEN),
        derived(API_CLIENT, "openapi codegen", CODEGEN),
        Owner(
            SCHEMA_DOC,
            "schema doc",
            SECTION,
            "integration/wave",
            "scripts/gen_schema_doc.py",
            True,
            DATABASE,
            "python scripts/gen_schema_doc.py --check",
            "python scripts/gen_schema_doc.py",
            (),
            (SCHEMA_BEGIN, SCHEMA_END),
        ),
        derived(REPORT_MD, "report page", COMMIT_CLASS),
        derived(REPORT_HTML, "report page", COMMIT_CLASS),
        derived(STAMP_FILE, "wall stamps", COMMIT_CLASS),
        Owner(VIEW_SCRIPT, "hand view", HAND_CLASS, "source/scripts", "source", True, HAND, "", ""),
        Owner(
            VULTURE_BASELINE,
            "hand vulture baseline",
            HAND_CLASS,
            "source/backend-tooling",
            "source",
            True,
            HAND,
            "",
            "",
        ),
    )


OWNERSHIP = _owners()
DERIVED_PATHS = frozenset(row.path for row in OWNERSHIP if row.ownership_class in DERIVED_CLASSES)
WHOLE_DERIVED_PATHS = frozenset(
    row.path for row in OWNERSHIP if row.ownership_class in WHOLE_DERIVED_CLASSES
)
HAND_PATHS = frozenset(row.path for row in OWNERSHIP if row.ownership_class == HAND_CLASS)
SECTION_PATHS = frozenset(row.path for row in OWNERSHIP if row.ownership_class == SECTION)
SECTION_MARKERS: dict[str, tuple[str, str]] = {
    row.path: row.markers for row in OWNERSHIP if row.ownership_class == SECTION
}
LINE_PATTERNS: dict[str, tuple[str, ...]] = {
    row.path: row.line_patterns for row in OWNERSHIP if row.ownership_class == LINE
}


def owner_for(path: str) -> Owner | None:
    return next((row for row in OWNERSHIP if row.path == path), None)


def ownership_class(path: str) -> str | None:
    found = owner_for(path)
    return found.ownership_class if found else None


def is_derived_path(path: str) -> bool:
    return path in DERIVED_PATHS


def is_whole_derived(path: str) -> bool:
    return path in WHOLE_DERIVED_PATHS


def line_patterns(path: str) -> tuple[re.Pattern[str], ...]:
    return tuple(re.compile(pattern) for pattern in LINE_PATTERNS.get(path, ()))


def line_is_pinned(path: str, line: str) -> bool:
    return any(pattern.match(line) for pattern in line_patterns(path))


def changed_lines_are_pinned(path: str, lines: list[str] | tuple[str, ...]) -> bool:
    patterns = line_patterns(path)
    changed = [line for line in lines if line.strip()]
    return (
        bool(patterns)
        and bool(changed)
        and all(any(pattern.match(line) for pattern in patterns) for line in changed)
    )


def conflict_text_is_pinned(path: str, text: str) -> bool:
    """True only when every non-empty line inside every conflict block is a pinned line."""
    patterns = line_patterns(path)
    if not patterns:
        return False
    inside, saw = False, False
    for line in text.splitlines():
        if line.startswith("<<<<<<<"):
            if inside:
                return False
            inside, saw = True, True
        elif line.startswith(">>>>>>>"):
            if not inside:
                return False
            inside = False
        elif line.startswith(("|||||||", "=======")):
            if not inside:
                return False
        elif inside and line.strip() and not any(pattern.match(line) for pattern in patterns):
            return False
    return saw and not inside


def section_hand_text(path: str, text: str) -> str | None:
    from derive_coverage import section_hand_text as _hand

    return _hand(path, text)


def section_generated_changed(path: str, before: str, after: str) -> bool:
    from derive_coverage import section_generated_changed as _changed

    return _changed(path, before, after)


def line_conflict_pinned_git(root: Path, ours: str, theirs: str, path: str) -> bool:
    """True only when the git 3-way conflict text for a line path contains pinned lines alone."""
    base_done = proc.run(("git", "merge-base", ours, theirs), cwd=root, timeout=60)
    if base_done.code != 0 or not str(base_done.stdout).strip():
        return False
    shas = {
        "ours": ours,
        "base": str(base_done.stdout).splitlines()[0].strip(),
        "theirs": theirs,
    }
    texts: dict[str, str] = {}
    for label, sha in shas.items():
        shown = proc.run(("git", "show", f"{sha}:{path}"), cwd=root, timeout=60)
        if shown.code != 0:
            return False
        texts[label] = str(shown.stdout)
    with tempfile.TemporaryDirectory() as tmp:
        files = {}
        for label, text in texts.items():
            target = Path(tmp) / label
            target.write_text(text, encoding="utf-8")
            files[label] = str(target)
        merged = proc.run(
            ("git", "merge-file", "-p", "--diff3", files["ours"], files["base"], files["theirs"]),
            cwd=root,
            timeout=60,
        )
    return merged.code == 1 and conflict_text_is_pinned(path, str(merged.stdout))


def ownership_view() -> dict[str, Any]:
    return {
        "classes": list(CLASSES),
        "paths": [
            {
                "path": row.path,
                "artifact": row.artifact,
                "class": row.ownership_class,
                "owner": row.owner,
                "writer": row.writer,
                "pr_may_edit": row.pr_may_edit,
                "mode": row.mode,
                "check": row.check,
                "refresh": row.refresh,
                "line_patterns": list(row.line_patterns),
            }
            for row in OWNERSHIP
        ],
        "derived_paths": sorted(DERIVED_PATHS),
        "whole_derived_paths": sorted(WHOLE_DERIVED_PATHS),
        "hand_paths": sorted(HAND_PATHS),
        "section_paths": sorted(SECTION_PATHS),
        "section_markers": {path: list(markers) for path, markers in SECTION_MARKERS.items()},
        "line_patterns": {path: list(patterns) for path, patterns in LINE_PATTERNS.items()},
    }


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
        ],
        "ownership": ownership_view(),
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


def _manifest_gate(root: Path) -> int:
    problems = manifest_problems(root)
    for problem in problems:
        rederive._say("manifest", problem)
    return rederive.REFUSED if problems else 0


def check(root: Path = ROOT) -> int:
    gate = _manifest_gate(root)
    if gate:
        return gate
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
    gate = _manifest_gate(root)
    if gate:
        return gate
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


def documented_generated_paths(root: Path = ROOT) -> set[str]:
    from derive_coverage import documented_generated_paths as _documented

    return _documented(root)


def manifest_problems(root: Path = ROOT) -> list[str]:
    from derive_coverage import manifest_problems as _problems

    return _problems(root)


def _report_problems(problems: list[str]) -> int:
    for problem in problems:
        print(f"rederive: manifest — {problem}", file=sys.stderr)
    return rederive.REFUSED if problems else 0


def dispatch(mode: str, root: Path = ROOT) -> int:
    problems = manifest_problems(root)
    if mode == "--manifest":
        print(json.dumps(as_dict(), indent=2, sort_keys=True))
        return _report_problems(problems)
    if mode == "--ownership":
        print(json.dumps(ownership_view(), indent=2, sort_keys=True))
        return _report_problems(problems)
    if mode == "--check":
        return check(root)
    return commit(root)
