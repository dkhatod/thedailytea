"""Source-side derived gate: source PRs validate truth without committing integration-owned derived.

Integration and waves own generated artifacts and regenerate them once at the shared tip. A source
PR runs these checks instead: it may not edit manifest-owned derived paths, source-owned size and
wall obligations stay red when broken, and exact artifact freshness is deferred to integration.
An integration-owned derived-only change set (every changed path moves manifest integration-owned
derived content, or the size-pins reason ledger, with at least one manifest derived path) is not a
source PR: pull_request CI runs the exact integration floor for it. A wave-materialized PR -- a
linear chain from base of exact `wave source-only: PR #N @ <sha>` commits carrying no
integration-owned derived change, followed by canonical `chore(derived): refresh ...` commits
changing only integration-owned derived content -- is also not a source PR and runs the exact
integration floor; any other source, hand, mixed, unmarked, non-linear, unknown or unreadable
change set stays source mode.
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

REFUSED, DEFECT = 2, 1
MODE_ENV = "DERIVED_GATE_MODE"
BASE_ENV = "DERIVED_GATE_BASE"
SOURCE_ONLY_ENV = "DERIVED_SOURCE_ONLY"

# why: source mode defers exact certificates instead of claiming certificate truth · derive_gate
CERTIFICATE_DEFERRAL = (
    "wall certificates deferred to integration/wave — DEFERRED/UNKNOWN: integration/land/wave "
    "must run `make walls-refresh` and `make tip-audit ARGS=--require-tip` after refresh"
)

WAVE_SOURCE_SUBJECT = re.compile(r"^wave source-only: PR #\d+ @ [0-9a-f]{7,40}$")
WAVE_DERIVED_PREFIX = "chore(derived): refresh "


def source_only() -> bool:
    """Whether source-only ownership is on; DERIVED_SOURCE_ONLY=0 is the rollback toggle."""
    return os.environ.get(SOURCE_ONLY_ENV, "1") != "0"


def requested_mode() -> str:
    """The mode a gate run asks for: explicit env wins, else the source-only toggle."""
    explicit = os.environ.get(MODE_ENV)
    if explicit in ("source", "integration"):
        return explicit
    return "source" if source_only() else "integration"


def integration_mode() -> bool:
    """Whether this process runs integration exactness; direct tools/tests default integration."""
    return os.environ.get(MODE_ENV, "integration") != "source"


def child_env(base: str = "") -> dict[str, str]:
    """The env a source or integration gate hands to its children."""
    if requested_mode() == "integration":
        return {MODE_ENV: "integration"}
    if (
        base
        and os.environ.get("GITHUB_EVENT_NAME") == "pull_request"
        and not pull_request_source(base)
    ):
        return {MODE_ENV: "integration"}
    env = {MODE_ENV: "source"}
    if base:
        env[BASE_ENV] = base
    return env


def env_runner(run: Callable[..., Any], env: dict[str, str]) -> Callable[..., Any]:
    def wrapped(argv: object, **kwargs: object) -> Any:
        current = kwargs.get("env")
        merged = {**os.environ, **env, **(current if isinstance(current, dict) else {})}
        return run(argv, **{**kwargs, "env": merged})

    return wrapped


def _git(root: Path, *args: str) -> list[str]:
    from harness.core import proc

    done = proc.run(("git", *args), cwd=root, timeout=120)
    if done.code != 0:
        raise SystemExit(f"derived-source: git {' '.join(args)} failed: {done.stderr.strip()}")
    return str(done.stdout).split("\0") if "-z" in args else str(done.stdout).splitlines()


def _show(root: Path, commit: str, path: str) -> str | None:
    from harness.core import proc

    done = proc.run(("git", "show", f"{commit}:{path}"), cwd=root, timeout=60)
    return str(done.stdout) if done.code == 0 else None


def _changed_paths(root: Path, base: str) -> set[str]:
    import base_refusal  # pyrefly: ignore[missing-import]

    ref = base_refusal.diff_ref(root, base)
    paths = {
        one
        for one in _git(
            root, "diff", "--name-only", "-z", "--diff-filter=ACMRD", "--no-renames", ref
        )
        if one
    }
    paths.update(
        one for one in _git(root, "ls-files", "--others", "--exclude-standard", "-z") if one
    )
    return paths


def _pinned_lines(path: str, text: str) -> list[str]:
    import derive_manifest  # pyrefly: ignore[missing-import]

    patterns = derive_manifest.line_patterns(path)
    return [
        line.rstrip("\r\n")
        for line in text.splitlines()
        if any(pattern.match(line.rstrip("\r\n")) for pattern in patterns)
    ]


def _non_pinned_lines(path: str, text: str) -> list[str]:
    import derive_manifest  # pyrefly: ignore[missing-import]

    patterns = derive_manifest.line_patterns(path)
    return [
        line.rstrip("\r\n")
        for line in text.splitlines()
        if not any(pattern.match(line.rstrip("\r\n")) for pattern in patterns)
    ]


def _section_parts(path: str, text: str) -> tuple[str, str, str] | None:
    import derive_manifest  # pyrefly: ignore[missing-import]

    markers = derive_manifest.SECTION_MARKERS.get(path)
    if not markers or len(markers) != 2:
        return None
    begin, end = markers
    if begin not in text or end not in text:
        return None
    if text.count(begin) != 1 or text.count(end) != 1:
        return None
    head, rest = text.split(begin, 1)
    if end not in rest:
        return None
    body, tail = rest.split(end, 1)
    return head, body, tail


def derived_path_problems(root: Path, base: str) -> list[str]:
    """Derived-path changes a source PR made, with the integration owner to route them to."""
    import derive_manifest  # pyrefly: ignore[missing-import]

    problems: list[str] = []
    for path in sorted(_changed_paths(root, base)):
        owner = derive_manifest.owner_for(path)
        if owner is None or owner.ownership_class in (
            derive_manifest.HAND_CLASS,
            derive_manifest.UNION,
        ):
            continue
        current_path = root / path
        current = current_path.read_text(encoding="utf-8") if current_path.is_file() else None
        before = _show(root, base, path)
        violated = False
        if owner.ownership_class in derive_manifest.WHOLE_DERIVED_CLASSES:
            violated = before != current
        elif owner.ownership_class == derive_manifest.LINE:
            if before is None or current is None:
                violated = before != current
            else:
                violated = _pinned_lines(path, before) != _pinned_lines(path, current)
        elif owner.ownership_class == derive_manifest.SECTION:
            if before is None or current is None:
                violated = before != current
            else:
                violated = derive_manifest.section_generated_changed(path, before, current)
        if violated:
            problems.append(
                f"{path}: integration-owned {owner.ownership_class} path changed by a source PR "
                f"(owner {owner.owner}, writer {owner.writer}); revert it and let "
                "integration/wave regenerate"
            )
    return problems


def _integration_ledger_paths() -> frozenset[str]:
    """The integration size-pins writer's reason ledger, which source PRs may also annotate."""
    import size_pins  # pyrefly: ignore[missing-import]

    return frozenset({size_pins.REASONS})


def _change_kind(root: Path, base: str, path: str, current: str | None) -> str:
    """Classify one changed path pair as derived, ledger or source for the derived-only gate."""
    import derive_manifest  # pyrefly: ignore[missing-import]

    if path in _integration_ledger_paths():
        return "ledger"
    owner = derive_manifest.owner_for(path)
    if owner is None:
        return "source"
    cls = owner.ownership_class
    if cls == derive_manifest.HAND_CLASS or owner.owner != "integration/wave":
        return "source"
    if cls in derive_manifest.WHOLE_DERIVED_CLASSES:
        return "derived"
    if cls not in (derive_manifest.LINE, derive_manifest.SECTION):
        return "source"
    before = _show(root, base, path)
    if before is None or current is None:
        return "source"
    if cls == derive_manifest.LINE:
        moved = _pinned_lines(path, before) != _pinned_lines(path, current)
        hand_same = _non_pinned_lines(path, before) == _non_pinned_lines(path, current)
        return "derived" if moved and hand_same else "source"
    before_parts, current_parts = _section_parts(path, before), _section_parts(path, current)
    if before_parts is None or current_parts is None:
        return "source"
    moved = (
        before_parts[1] != current_parts[1]
        and before_parts[0] == current_parts[0]
        and before_parts[2] == current_parts[2]
    )
    return "derived" if moved else "source"


def _integration_change(root: Path, base: str, path: str) -> str:
    """Classify one worktree changed path as derived, ledger or source."""
    current_path = root / path
    current = current_path.read_text(encoding="utf-8") if current_path.is_file() else None
    return _change_kind(root, base, path, current)


def integration_owned_derived_only(root: Path, base: str) -> bool:
    """Whether the change set vs base is integration-owned derived only (fail-closed).

    Every changed path must move integration-owned derived content (a manifest tree, line, codegen,
    commit or section path) or be the size-pins reason ledger, and at least one manifest derived
    path must move. Any source, hand, mixed or unknown path, an unreadable or missing base diff, or
    an empty change set is False so the gate stays in source mode.
    """
    if not base:
        return False
    try:
        changed = _changed_paths(root, base)
        kinds = {path: _integration_change(root, base, path) for path in changed}
    except (OSError, SystemExit, UnicodeDecodeError):
        return False
    if not kinds or any(kind == "source" for kind in kinds.values()):
        return False
    return any(kind == "derived" for kind in kinds.values())


def _linear_chain(root: Path, base: str) -> list[tuple[str, str, str]] | None:
    """Return base..HEAD linear commits as (commit, parent, subject); None when not linear."""
    lines = [
        line
        for line in _git(root, "rev-list", "--reverse", "--parents", f"{base}..HEAD")
        if line.strip()
    ]
    if not lines:
        return None
    prev = _git(root, "rev-parse", "--verify", f"{base}^{{commit}}")[0].strip()
    chain: list[tuple[str, str, str]] = []
    for line in lines:
        parts = line.split()
        if len(parts) != 2 or parts[1] != prev:
            return None
        sha, parent = parts
        subject = _git(root, "show", "-s", "--format=%s", sha)[0].strip()
        chain.append((sha, parent, subject))
        prev = sha
    return chain


def wave_materialized_derived_refresh(root: Path, base: str) -> bool:
    """Whether base..HEAD is a wave materializer chain with a canonical derived refresh.

    Fail-closed: a linear chain from base with one or more exact wave source-only commits (each
    changing no integration-owned derived content), followed by canonical chore(derived) commits
    changing only integration-owned derived content, with at least one derived path moved.
    """
    if not base:
        return False
    try:
        chain = _linear_chain(root, base)
        if chain is None:
            return False
        phase = "source"
        source_seen = derived_seen = False
        for commit, parent, subject in chain:
            paths = {
                one
                for one in _git(root, "diff", "--name-only", "-z", "--no-renames", parent, commit)
                if one
            }
            if not paths:
                return False
            kinds = {
                path: _change_kind(root, parent, path, _show(root, commit, path)) for path in paths
            }
            if phase == "source" and WAVE_SOURCE_SUBJECT.match(subject):
                if any(kind == "derived" for kind in kinds.values()):
                    return False
                source_seen = True
                continue
            phase = "derived"
            if not subject.startswith(WAVE_DERIVED_PREFIX):
                return False
            if any(kind == "source" for kind in kinds.values()):
                return False
            if not any(kind == "derived" for kind in kinds.values()):
                return False
            derived_seen = True
        return source_seen and derived_seen
    except (OSError, SystemExit, UnicodeDecodeError):
        return False


def pull_request_source(base: str | None = None, root: Path | None = None) -> bool:
    """Whether an implicit pull_request run must use source mode.

    The source-only toggle off means integration everywhere. A proven integration-owned
    derived-only change set or wave-materialized derived refresh runs the exact integration floor;
    a missing base or detection failure stays source mode (fail-closed).
    """
    if not source_only() or os.environ.get("GITHUB_EVENT_NAME") != "pull_request":
        return False
    # why: PR targeting main is final integration promotion, not a lane source PR · landing
    # why: main-target PR runs exact integration floor, never source deferral · landing
    # why: integration-owned derived pins verify against trusted base · landing
    if os.environ.get("GITHUB_BASE_REF") == "main":
        return False
    where = ROOT if root is None else root
    return not (
        base
        and (
            integration_owned_derived_only(where, base)
            or wave_materialized_derived_refresh(where, base)
        )
    )


def _json_at(root: Path, rel: str) -> dict:
    path = root / rel
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def size_problems(root: Path, base: str | None = None, *, changed_only: bool = True) -> list[str]:
    """Source size obligations: ceilings, named debt and fresh reasons without budget edits."""
    import check_sizes  # pyrefly: ignore[missing-import]
    import check_sizes_base  # pyrefly: ignore[missing-import]
    import check_sizes_paths  # pyrefly: ignore[missing-import]

    scoped = dict(check_sizes_paths.scoped_paths(root))
    changed = (
        {rel for rel in _changed_paths(root, base) if (root / rel).exists()}
        if base and changed_only
        else set()
    )
    problems: list[str] = []
    if base and changed_only:
        for rel in sorted(changed - set(scoped)):
            if check_sizes.code_like(rel) and (root / rel).is_file():
                problems.append(f"{rel}: changed code file outside every size scope, not measured")
    selected = sorted(set(scoped) & changed) if base and changed_only else sorted(scoped)
    budgets = _json_at(root, "scripts/size_budgets.json")
    reasons = _json_at(root, "scripts/size_debt_reasons.json")
    base_budgets = check_sizes_base.budgets_at_ref(root, base) if base else {}
    base_reasons = check_sizes_base.reasons_at_ref(root, base) if base else {}
    small = check_sizes.SMALL_FILE_LINES
    for rel in selected:
        path = root / rel
        if not path.is_file():
            continue
        size = check_sizes.lines(path)
        if size < small:
            continue
        ceiling = scoped[rel]
        recorded = budgets.get(rel)
        base_recorded = base_budgets.get(rel)
        reason = reasons.get(rel)
        has_reason = isinstance(reason, str) and bool(reason.strip())
        fresh = has_reason and reason != base_reasons.get(rel)
        if size > ceiling:
            recorded_ok = isinstance(recorded, int) and recorded >= small
            base_ok = bool(base) and isinstance(base_recorded, int) and base_recorded >= small
            if not has_reason:
                problems.append(
                    f"{rel}: {size} lines, over budget and over ceiling {ceiling} with no "
                    "written reason in scripts/size_debt_reasons.json"
                )
            elif not recorded_ok and not base_ok:
                problems.append(
                    f"{rel}: {size} lines, over budget and over ceiling {ceiling} with no "
                    "recorded budget; split by responsibility"
                )
            elif recorded_ok and isinstance(recorded, int) and size > recorded:
                problems.append(
                    f"{rel}: {size} lines, over budget and over ceiling {ceiling}, grew past "
                    f"recorded {recorded}; split by responsibility"
                )
            elif base_ok and isinstance(base_recorded, int) and size > base_recorded:
                problems.append(
                    f"{rel}: {size} lines, over budget and over ceiling {ceiling}, grew past "
                    f"recorded {base_recorded}; split by responsibility"
                )
            continue
        if (
            base
            and fresh is False
            and isinstance(base_recorded, int)
            and base_recorded >= small
            and size > base_recorded
        ):
            over = recorded if isinstance(recorded, int) else base_recorded
            problems.append(
                f"{rel}: {size} lines, over budget {over}"
                " with no fresh written reason in scripts/size_debt_reasons.json"
            )
    return problems


def concepts_problems(root: Path) -> list[str]:
    import concepts  # pyrefly: ignore[missing-import]
    import tree_source  # pyrefly: ignore[missing-import]

    old_root = concepts.ROOT
    old_working = tree_source.WORKING_INDEX
    concepts.ROOT = root
    tree_source.WORKING_INDEX = True
    try:
        found = concepts.index()
        concepts.render_data(found)
        concepts.render_index(found)
    except Exception as exc:
        return [f"concept ledger cannot derive: {type(exc).__name__}: {exc}"]
    finally:
        concepts.ROOT = old_root
        tree_source.WORKING_INDEX = old_working
    return []


def inventory_problems(root: Path) -> list[str]:
    import scripts_inventory as inv  # pyrefly: ignore[missing-import]

    try:
        found = [
            *inv.unregistered(root),
            *inv.registry_problems(root),
            *inv.ratchet_problems(root),
        ]
    except Exception as exc:
        return [f"inventory cannot read: {type(exc).__name__}: {exc}"]
    return found


def _export_problems(label: str, root: Path, module_name: str) -> list[str]:
    module = __import__(module_name)
    sys.path.insert(0, str(root / "backend"))
    from app.curated.styles import load_style  # pyrefly: ignore[missing-import]

    try:
        module.export(load_style())
    except Exception as exc:
        return [f"{label} cannot derive: {type(exc).__name__}: {exc}"]
    return []


def _reachable_entry_targets(root: Path) -> set[str] | None:
    if root.resolve() == ROOT:
        return None
    sys.path.insert(0, str(ROOT / "scripts"))
    import reachable_graph  # pyrefly: ignore[missing-import]
    from explain_queue import derived_invokers  # pyrefly: ignore[missing-import]

    return derived_invokers() | reachable_graph.gate_targets(ROOT) | {"selftest"}


def reachable_problems(root: Path) -> list[str]:
    import reachable  # pyrefly: ignore[missing-import]

    try:
        verdicts, live = reachable.judged(root, _reachable_entry_targets(root))
        pins = reachable.pins_of(root)
    except Exception as exc:
        return [f"reachability cannot read: {type(exc).__name__}: {exc}"]
    declared = set(pins.get("declared", {}))
    problems: list[str] = []
    for verdict in verdicts:
        if verdict.state == reachable.LIVE or verdict.module in declared:
            continue
        if not reachable.row_of(pins, verdict.module):
            problems.append(
                f"{verdict.module} is {verdict.state} with no pinned decision row: wire it to "
                "a gate, delete it, or record a hand decision"
            )
    problems.extend(reachable._expiry_problems(pins))
    problems.extend(reachable._declared_problems(set(live), pins))
    return problems


def wall_problems(root: Path) -> list[str]:
    import tip_audit  # pyrefly: ignore[missing-import]

    audit = tip_audit.Audit()
    for check in (tip_audit.anchors, tip_audit.census, tip_audit.agree, tip_audit.shared):
        check(audit, root)
    return [f"{one.subject}: {one.why}" for one in audit.failures]


def _checks(root: Path, base: str | None) -> dict[str, Callable[[], list[str]]]:
    return {
        "size pins": lambda: size_problems(root, base, changed_only=True),
        "concepts": lambda: concepts_problems(root),
        "scripts inventory": lambda: inventory_problems(root),
        "style rows": lambda: _export_problems("style rows", root, "export_style_rows"),
        "face css": lambda: _export_problems("face css", root, "export_faces"),
        "reachable": lambda: reachable_problems(root),
        "wall stamps": lambda: wall_problems(root),
    }


def source_checks(root: Path = ROOT, base: str | None = None) -> int:
    """Validate source-owned derived truth; never require committed integration-derived files."""
    import derive_manifest  # pyrefly: ignore[missing-import]

    worst = 0
    manifest_issues = derive_manifest.manifest_problems(root)
    for problem in manifest_issues:
        print(f"derived-source: manifest: {problem}")
    if manifest_issues:
        worst = REFUSED
    if base:
        for problem in derived_path_problems(root, base):
            print(f"derived-source: {problem}")
            worst = max(worst, DEFECT)
    handlers = _checks(root, base)
    deferred: list[str] = []
    for artifact in derive_manifest.manifest():
        handler = handlers.get(artifact.name)
        if handler is None:
            deferred.append(artifact.name)
            continue
        for problem in handler():
            print(f"derived-source: {artifact.name}: {problem}")
            worst = max(worst, DEFECT)
    if deferred:
        print("derived-source: deferred to integration/wave: " + ", ".join(deferred))
    print(f"derived-source: {CERTIFICATE_DEFERRAL}")
    if worst == 0:
        print("derived-source: source derived checks green")
    return worst


def legacy_checks(root: Path = ROOT) -> int:
    """Integration-mode exact check for the rollback toggle, same five owners as before."""
    from harness.core import proc

    commands = (
        ("scripts/size_pins.py", "--check"),
        ("scripts/concepts.py", "--check", "--worktree"),
        ("scripts/scripts_inventory.py", "--check"),
        ("scripts/tip_stamps.py", "--signal"),
        ("scripts/tip_audit.py", "--require-tip"),
    )
    worst = 0
    for argv in commands:
        done = proc.run((sys.executable, *argv), cwd=root, timeout=600)
        if done.code != 0:
            print(f"derived-source: exact check {' '.join(argv)} exited {done.code}")
            print((str(done.stderr).strip() or str(done.stdout).strip())[-600:])
        worst = max(worst, done.code)
    return worst


def source_dispatch(root: Path = ROOT) -> int:
    if os.environ.get(MODE_ENV) == "integration":
        return legacy_checks(root)
    return source_checks(root, os.environ.get(BASE_ENV) or None)


def stage_env(source: bool, base: str) -> dict[str, str]:
    return {MODE_ENV: "source", BASE_ENV: base} if source else {MODE_ENV: "integration"}


def wall_step(python: str, source: bool) -> tuple[str, ...]:
    return (
        (python, "scripts/derive_gate.py", "walls")
        if source
        else (python, "scripts/tip_stamps.py", "--signal")
    )


def static_delta_stage(python: str, base: str, source: bool) -> tuple[str, ...]:
    argv = (python, "scripts/static_delta.py", "--base", base)
    if not source:
        return argv
    return (*argv, "--only", "ruff", "--only", "format", "--only", "pyrefly")


def source_pins_run(root: Path, run: Callable[..., Any], base: str) -> tuple[int, str]:
    env = {**os.environ, **stage_env(True, base)}
    ran = run(
        (sys.executable, "scripts/rederive.py", "--source-check"),
        cwd=root,
        timeout=600,
        env=env,
    )
    code = int(ran.code)
    text = str(ran.stdout) + "\n" + str(ran.stderr)
    lines = [one.strip() for one in text.splitlines() if one.strip()]
    detail = lines[-1] if lines else f"rederive --source-check exited {code}"
    if code != 0:
        problems = [
            one
            for one in lines
            if one.startswith("derived-source: ")
            and "deferred to integration/wave" not in one
            and "wall certificates deferred" not in one
        ]
        detail = problems[0] if problems else detail
    return code, detail[:160]


def _print_problems(prefix: str, problems: list[str]) -> int:
    for problem in problems:
        print(f"{prefix}: {problem}")
    return DEFECT if problems else 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        return source_checks(ROOT, os.environ.get(BASE_ENV) or None)
    command, rest = args[0], args[1:]
    if command == "sizes":
        base = None
        if rest[:1] == ["--base"] and len(rest) == 2:
            base = rest[1]
        elif rest:
            print(f"derived-source: unexpected argument(s) {rest}", file=sys.stderr)
            return REFUSED
        problems = size_problems(ROOT, base, changed_only=bool(base))
        for problem in problems:
            print(f"size: {problem}")
        if problems:
            print(
                f"size: {len(problems)} file(s) over budget / over ceiling in source mode "
                "— integration records the merged budget"
            )
            return DEFECT
        print("size: green (source gate: ceilings, named debt and fresh reasons hold)")
        return 0
    if command == "reachable":
        problems = reachable_problems(ROOT)
        for problem in problems:
            print(f"reachable: {problem}")
        print(f"reachable-source: {len(problems)} red")
        return DEFECT if problems else 0
    if command == "walls":
        problems = wall_problems(ROOT) + reachable_problems(ROOT)
        for problem in problems:
            print(f"tip-audit source: {problem}")
        print(f"tip-audit source: {len(problems)} red")
        print(f"derived-source: {CERTIFICATE_DEFERRAL}")
        return DEFECT if problems else 0
    print(f"derived-source: unknown command {command!r}", file=sys.stderr)
    return REFUSED


if __name__ == "__main__":
    raise SystemExit(main())
