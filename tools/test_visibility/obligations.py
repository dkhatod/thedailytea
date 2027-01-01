"""Changed-path obligations manifest: match a diff to required lanes, witnesses and checks.

`[tool.tdt.obligations]` in `pyproject.toml` is the data. Each entry names a lane, the path
globs it answers for, and at least one witness (exact test files) or check (an existing owner
command, reported but not re-run here). The evaluator is data-only and needs no lake or cache, so
a cold first run gets the same selection as a warm one.

Test witnesses are merged into the existing impact selection as a set union: existing tests are
never removed, duplicates are dropped, and a broad config or conftest change does not add another
sweep. A manifest row may only name an explicit existing test file; globs, directories and
non-test files are refused.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import config, proc

LANES = ("fast", "db", "browser", "print-a11y", "docs-static", "seam", "derived")
SEVERITIES = ("hard", "advisory")
APPROVALS = ("computed", "owner")
_FRONTEND_TEST_SUFFIXES = (".test.ts", ".test.js", ".spec.ts", ".spec.js", ".e2e.ts")
_GLOB_CHARS = set("*?")
_CASE_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(?:::?[A-Za-z_][A-Za-z0-9_]*)?(?:\[[^\]]+\])?$")
MAX_LIST = 40


@dataclass(frozen=True)
class Entry:
    id: str
    lane: str
    claim: str
    applies_to: tuple[str, ...]
    tests: tuple[str, ...]
    checks: tuple[str, ...]
    owner: str
    why: str
    required_cases: tuple[str, ...] = ()
    severity: str = "hard"
    approval: str = "computed"
    enforced: tuple[str, ...] = ()


@dataclass(frozen=True)
class Manifest:
    entries: tuple[Entry, ...]
    source: Path | None = None


@dataclass(frozen=True)
class Match:
    entry: Entry
    state: str
    matched: tuple[str, ...] = ()
    detail: str = ""


@dataclass(frozen=True)
class Evaluation:
    matches: tuple[Match, ...] = ()

    @property
    def selected(self) -> tuple[Match, ...]:
        return tuple(match for match in self.matches if match.state == "selected")

    @property
    def skipped(self) -> tuple[Match, ...]:
        return tuple(match for match in self.matches if match.state == "skipped")

    def tests_for(self, runner: str) -> tuple[str, ...]:
        return tuple(
            sorted(
                {
                    test
                    for match in self.selected
                    for test in match.entry.tests
                    if runner_of(test) == runner
                }
            )
        )

    def ids_for(self, test: str) -> tuple[str, ...]:
        return tuple(match.entry.id for match in self.selected if test in match.entry.tests)

    def checks_for(self) -> tuple[str, ...]:
        return tuple(
            dict.fromkeys(command for match in self.selected for command in match.entry.checks)
        )

    def enforced_for(self) -> tuple[str, ...]:
        return tuple(
            dict.fromkeys(command for match in self.selected for command in match.entry.enforced)
        )


def _show(items: Any, limit: int = MAX_LIST) -> str:
    values = list(items)
    shown = ", ".join(values[:limit]) or "-"
    more = f" (+{len(values) - limit} more)" if len(values) > limit else ""
    return f"{shown}{more}"


def runner_of(path: str) -> str:
    """The runner that owns a witness path, or a refusal for a non-test path."""
    if _GLOB_CHARS & set(path) or path.startswith("/") or ".." in Path(path).parts:
        raise config.ConfigError(f"witness {path!r} must be an exact repo-relative test file")
    if path.startswith("frontend/") and path.endswith(_FRONTEND_TEST_SUFFIXES):
        return "frontend"
    name = Path(path).name
    if path.endswith(".py") and name.startswith("test_") and name != "conftest.py":
        return "pytest"
    raise config.ConfigError(
        f"witness {path!r} is not a test file (test_*.py or frontend *.test/.spec/.e2e.ts)"
    )


def _strings(value: Any, label: str, *, allow_empty: bool = False) -> tuple[str, ...]:
    if not isinstance(value, list) or any(
        not isinstance(item, str) or not item.strip() for item in value
    ):
        raise config.ConfigError(f"{label} must be a list of non-empty strings")
    cleaned = tuple(item.strip() for item in value)
    if not allow_empty and not cleaned:
        raise config.ConfigError(f"{label} must not be empty")
    return cleaned


def _entry(index: int, row: Any, root: Path, seen: set[str]) -> Entry:
    if not isinstance(row, dict):
        raise config.ConfigError(f"obligation entry {index} is not a table")
    ident = row.get("id")
    if not isinstance(ident, str) or not ident.strip():
        raise config.ConfigError(f"obligation entry {index} has no id")
    ident = ident.strip()
    if any(ch not in "abcdefghijklmnopqrstuvwxyz0123456789-" for ch in ident) or ident.startswith(
        "-"
    ):
        raise config.ConfigError(f"obligation entry id {ident!r} is not kebab-case")
    if ident in seen:
        raise config.ConfigError(f"duplicate obligation id {ident!r}")
    seen.add(ident)
    lane = row.get("lane")
    if lane not in LANES:
        raise config.ConfigError(
            f"obligation {ident}: lane {lane!r} is not one of {', '.join(LANES)}"
        )
    claim = row.get("claim")
    if not isinstance(claim, str) or not claim.strip():
        raise config.ConfigError(f"obligation {ident}: claim must be a non-empty sentence")
    applies_to = _strings(row.get("applies_to"), f"obligation {ident}: applies_to")
    tests = _strings(row.get("tests", []), f"obligation {ident}: tests", allow_empty=True)
    for test in tests:
        runner_of(test)
        target = root / test
        if not target.is_file():
            raise config.ConfigError(
                f"obligation {ident}: witness {test} is not a file on this tree"
            )
    checks = _strings(row.get("checks", []), f"obligation {ident}: checks", allow_empty=True)
    enforced = _strings(row.get("enforced", []), f"obligation {ident}: enforced", allow_empty=True)
    if not tests and not checks and not enforced:
        raise config.ConfigError(f"obligation {ident}: names neither tests nor checks nor enforced")
    required_cases = _strings(
        row.get("required_cases", []),
        f"obligation {ident}: required_cases",
        allow_empty=True,
    )
    for case in required_cases:
        file, sep, name = case.partition("::")
        if not sep or file not in tests or not _CASE_NAME.fullmatch(name):
            raise config.ConfigError(
                f"obligation {ident}: required case {case!r} must be a declared test file::case"
            )
        base = name.split("[", 1)[0].rsplit("::", 1)[-1]
        body = (root / file).read_text(encoding="utf-8")
        if not re.search(rf"(?:async\s+)?def\s+{re.escape(base)}\s*\(", body):
            raise config.ConfigError(
                f"obligation {ident}: required case {case!r} has no def {base} in {file}"
            )
    severity = row.get("severity", "hard")
    if severity not in SEVERITIES:
        raise config.ConfigError(
            f"obligation {ident}: severity {severity!r} is not one of {', '.join(SEVERITIES)}"
        )
    approval = row.get("approval", "computed")
    if approval not in APPROVALS:
        raise config.ConfigError(
            f"obligation {ident}: approval {approval!r} is not one of {', '.join(APPROVALS)}"
        )
    owner = row.get("owner")
    if not isinstance(owner, str) or not owner.strip():
        raise config.ConfigError(
            f"obligation {ident}: owner must name the file or gate that owns it"
        )
    why = row.get("why")
    if not isinstance(why, str) or not why.strip():
        raise config.ConfigError(f"obligation {ident}: why must say why the witness is required")
    return Entry(
        id=ident,
        lane=lane,
        claim=claim.strip(),
        applies_to=applies_to,
        tests=tests,
        checks=checks,
        owner=owner.strip(),
        why=why.strip(),
        required_cases=required_cases,
        severity=severity,
        approval=approval,
        enforced=enforced,
    )


def load(root: Path) -> Manifest:
    """Read and validate the obligation manifest; absent table is empty, malformed refuses."""
    path, table = config.obligation_table(root)
    if table is None:
        return Manifest((), path)
    version = table.get("version")
    if isinstance(version, bool) or not isinstance(version, int) or version < 1:
        raise config.ConfigError(
            f"{path}: [tool.tdt.obligations].version must be a positive integer"
        )
    rows = table.get("entry")
    if not isinstance(rows, list) or not rows:
        raise config.ConfigError(f"{path}: [tool.tdt.obligations] declares no [[entry]] rows")
    seen: set[str] = set()
    entries = tuple(_entry(index, row, root, seen) for index, row in enumerate(rows))
    return Manifest(entries, path)


def _diff_names(output: str) -> set[str]:
    """Parse `git diff --name-status -z` into paths, keeping both sides of renames."""
    tokens = [token for token in output.split("\0") if token]
    names: set[str] = set()
    index = 0
    while index < len(tokens):
        status = tokens[index]
        index += 1
        width = 2 if status[:1] in ("R", "C") else 1
        for path in tokens[index : index + width]:
            names.add(path.strip())
        index += width
    return names


def changed_paths(root: Path, base: str) -> tuple[str, ...]:
    """Every tracked or untracked path changed against base, deletions and both rename sides."""
    tracked = proc.run(
        ("git", "diff", "--name-status", "-z", "-M", "--diff-filter=ACMRD", base),
        cwd=root,
        timeout=30,
    )
    if not tracked.ok:
        detail = str(tracked.stderr or tracked.stdout).strip()[:200]
        raise config.ConfigError(f"cannot read the diff against {base!r}: {detail}")
    untracked = proc.run(
        ("git", "ls-files", "--others", "--exclude-standard"), cwd=root, timeout=30
    )
    if not untracked.ok:
        detail = str(untracked.stderr or untracked.stdout).strip()[:200]
        raise config.ConfigError(f"cannot read untracked files: {detail}")
    names = _diff_names(str(tracked.stdout))
    names |= {line.strip() for line in str(untracked.stdout).splitlines() if line.strip()}
    return tuple(sorted(names))


def evaluate(manifest: Manifest, changed: tuple[str, ...] | list[str]) -> Evaluation:
    """One selected or skipped match per manifest entry, in manifest order."""
    matches: list[Match] = []
    for entry in manifest.entries:
        matched = tuple(
            sorted(
                path
                for path in changed
                if any(Path(path).full_match(glob) for glob in entry.applies_to)
            )
        )
        if matched:
            matches.append(Match(entry, "selected", matched, f"matched {_show(matched)}"))
        else:
            matches.append(
                Match(
                    entry,
                    "skipped",
                    (),
                    f"no changed path matches {_show(entry.applies_to)}",
                )
            )
    return Evaluation(tuple(matches))


def evaluate_changed(manifest: Manifest, root: Path, base: str) -> Evaluation:
    if not manifest.entries:
        return Evaluation()
    return evaluate(manifest, changed_paths(root, base))


def is_doc_path(path: str) -> bool:
    """A doc path: anything under docs/, or any markdown page anywhere in the tree."""
    return path.startswith("docs/") or path.endswith(".md")


def doc_owner_tests(root: Path, base: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Changed doc paths and the owner tests their declared edges and obligations name.

    A doc edit has no import edge, so its owner doc-truth tests are selected from the same
    artifact graph verify-changed reads: data_edges rows matching the changed doc plus any
    obligations entry whose paths match. The pre-review capsule runs impact.py --doc-tests.
    """
    from .selector_closure import data_edges

    docs = tuple(path for path in changed_paths(root, base) if is_doc_path(path))
    if not docs:
        return (), ()
    edges = data_edges(root)
    tests = {
        test
        for edge in edges
        if edge.tests and any(Path(path).full_match(edge.glob) for path in docs)
        for test in edge.tests
    }
    evaluation = evaluate(load(root), docs)
    tests.update(evaluation.tests_for("pytest"))
    return docs, tuple(sorted(tests))


def apply(selection: Any, evaluation: Evaluation, runner: str, *, merge: bool = True) -> Any:
    """Attach the evaluation to a Selection and, when asked, union its witnesses by runner."""
    from dataclasses import replace

    if not evaluation.matches:
        return selection
    if not merge:
        return replace(selection, obligation_eval=evaluation)
    tests = evaluation.tests_for(runner)
    if not tests:
        return replace(selection, obligation_eval=evaluation)
    existing = tuple(selection.tests)
    merged = tuple(sorted(set(existing) | set(tests)))
    added = len(set(tests) - set(existing))
    entries = sum(
        1
        for match in evaluation.selected
        if any(runner_of(test) == runner for test in match.entry.tests)
    )
    clause = (
        f"obligations ({len(tests)} witness file(s) from {entries} obligation(s), {added} added)"
    )
    rule = f"{selection.rule} + {clause}" if selection.rule else clause
    reasons = tuple(
        (test, f"{selection.rule or 'imports'}; obligation:{','.join(evaluation.ids_for(test))}")
        for test in tests
    )
    return replace(selection, tests=merged, rule=rule, reasons=reasons, obligation_eval=evaluation)


def explain_lines(evaluation: Evaluation) -> tuple[str, ...]:
    """Human-readable selected/skipped explanation, empty when no manifest is loaded."""
    if not evaluation.matches:
        return ()
    selected, skipped = evaluation.selected, evaluation.skipped
    lines = [
        f"obligations: {len(selected)} selected / {len(skipped)} skipped of"
        f" {len(evaluation.matches)} declared"
    ]
    for match in selected:
        entry = match.entry
        lines.append(
            f"  selected {entry.id} [{entry.lane}] <- {_show(match.matched)}"
            f" (tests {len(entry.tests)}, checks {len(entry.checks)},"
            f" enforced {len(entry.enforced)})"
        )
        if entry.enforced or entry.checks:
            parts: list[str] = []
            if entry.enforced:
                parts.append("enforced " + "; ".join(entry.enforced))
            if entry.checks:
                parts.append("deferred " + "; ".join(entry.checks))
            lines.append("    " + " · ".join(parts))
    if skipped:
        named = "; ".join(
            f"{match.entry.id} [{match.entry.lane}]: {match.detail}" for match in skipped[:MAX_LIST]
        )
        more = f"; (+{len(skipped) - MAX_LIST} more)" if len(skipped) > MAX_LIST else ""
        lines.append(f"  skipped {named}{more}")
    return tuple(lines)
