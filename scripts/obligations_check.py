"""The agent-facing gate: frozen plain-English obligations, each with a checker and a witness.

The English is the title, the checker is the law. `harness/obligations.toml` names existing owned
commands (never a second copy of a rule) and the planted violation that makes each one fail — a
`sabotage:<row-id>` in `scripts/sabotage_catalogue*.py` or a `fixture:<path>` on the tree. A rule
without a witness is refused: a rule nobody can prove can lose is prose.

**Frozen, versioned.** `[frozen]` holds `version` and `sha256` over the canonical file text (the
`sha256` value itself blanked, so a digest cannot cover itself). A hand edit moves the digest and
the next run refuses with exit 2 — "the rule set moved under the run". The one writer is
`--freeze --version N`, and N must be strictly greater than the recorded version: a digest is
recomputed only together with a version bump (the owner's action), and a bump without a new
version refuses.

**Three states, never two.** Each selected rule is `pass` (checker exit 0), `VIOLATED` (checker
exited non-zero, naming the rule id), or `NOT MEASURED` (the checker is missing, unavailable,
timed out, or itself exited 2). A missing checker is never `pass`. Exit codes: 0 accept · 1 reject
(a rule is VIOLATED) · 2 NOT MEASURED or refused (bad file, digest mismatch, bad witness, no rule
matched the diff). When a rule is VIOLATED and another NOT MEASURED, reject (1) names the broken
rule and counts the unmeasured ones.

**Scoping.** With `--base <ref>` the runner reads `git diff --name-only <ref>` plus untracked files
and runs only the obligations whose `applies_to` globs match a changed path (skipped rules are
printed as skipped and not counted). With no `--base` (or `--all`) every rule runs — `make
obligations` on a clean tree names every rule's state and cost.

**What this cannot see:** a checker that exits 0 without measuring what its rule says (the witness
is the claim that it can fail, and `--verify-witnesses` only checks the witness exists in the
catalogue or on the tree — it never applies the mutation); whether a rule applies to a file whose
glob it misses; and a violation on a branch when the rule was skipped by a wrong `applies_to`
plurality. This is a declared non-gate spike (`make obligations`), not wired into verify-static:
the gate decision follows review.

    make obligations                                  # every rule, accept/reject, state + cost
    make obligations ARGS="--base <sha>"              # only rules whose applies_to matches the diff
    make obligations ARGS=--verify-witnesses          # every witness exists
    make obligations ARGS="--freeze --version 2"      # owner: bump version + recompute digest
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import re
import shlex
import sys
import time
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

RULES = "harness/obligations.toml"
CATALOGUES = ("scripts/sabotage_catalogue.py", "scripts/sabotage_catalogue_gates.py")
DEFAULT_TIMEOUT_S = 180.0

PASSED = "pass"
VIOLATED = "VIOLATED"
NOT_MEASURED = "NOT MEASURED"
SKIPPED = "skipped"
STATES = (PASSED, VIOLATED, NOT_MEASURED)

SHA_LINE = re.compile(r'(?m)^(sha256\s*=\s*)"([0-9a-f]*)"([ \t]*)$')
VERSION_LINE = re.compile(r"(?m)^version\s*=\s*(\d+)([ \t]*)$")
FROZEN_HEADER = re.compile(r"(?m)^\[frozen\][ \t]*$")
SECTION_HEADER = re.compile(r"(?m)^\[")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
RULE_ID = re.compile(r"^[a-z][a-z0-9-]*$")
SEVERITIES = frozenset({"blocker", "advisory"})


class Refused(Exception):
    """The rule set or a request cannot be trusted: exit 2, never a verdict on a rule."""


@dataclass(frozen=True)
class Obligation:
    id: str
    rule: str
    applies_to: tuple[str, ...]
    severity: str
    checker: str
    owner: str
    witness: str


@dataclass(frozen=True)
class Outcome:
    obligation: Obligation
    state: str
    seconds: float
    detail: str = ""


def canonical(text: str) -> str:
    """The frozen text: the `sha256` value blanked so the digest cannot cover itself."""
    found = SHA_LINE.findall(text)
    if len(found) != 1:
        raise Refused(f"expected exactly one [frozen] sha256 line, found {len(found)}")
    return SHA_LINE.sub(lambda m: f'{m.group(1)}""{m.group(3)}', text, count=1)


def digest(text: str) -> str:
    """sha256 over a rules file's canonical text (the value of its own sha256 line ignored)."""
    return hashlib.sha256(canonical(text).encode("utf-8")).hexdigest()


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise Refused(f"cannot read {path}: {exc}") from exc


def _parse(text: str, path: Path) -> dict[str, Any]:
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise Refused(f"{path}: invalid TOML: {exc}") from exc
    if not isinstance(data, dict):
        raise Refused(f"{path}: top level is not a table")
    return data


def _frozen(data: dict[str, Any], text: str) -> tuple[int, str]:
    """Read `[frozen]` and verify the file's digest equals its recorded sha256."""
    frozen = data.get("frozen")
    if not isinstance(frozen, dict):
        raise Refused("no [frozen] block: the rule set is not frozen")
    version = frozen.get("version")
    stored = frozen.get("sha256")
    if isinstance(version, bool) or not isinstance(version, int) or version < 1:
        raise Refused(f"[frozen].version must be a positive integer, got {version!r}")
    if not isinstance(stored, str) or not HEX64.match(stored):
        raise Refused(f"[frozen].sha256 must be 64 lowercase hex chars, got {stored!r}")
    got = digest(text)
    if got != stored:
        raise Refused(
            "the rule set moved under the run: "
            f"digest {got} != frozen {stored}; the owner re-freezes with "
            "`--freeze --version <N>` after bumping the version"
        )
    return version, stored


def _obligations(data: dict[str, Any]) -> list[Obligation]:
    """Validate and return every `[[obligation]]` row; a missing witness refuses the whole file."""
    rows = data.get("obligation")
    if not isinstance(rows, list) or not rows:
        raise Refused("no [[obligation]] rows: an empty rule set measures nothing")
    seen: set[str] = set()
    rules: list[Obligation] = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise Refused(f"obligation[{index}] is not a table")
        ident = row.get("id")
        if not isinstance(ident, str) or not RULE_ID.match(ident):
            raise Refused(f"obligation[{index}].id is not a kebab-case id: {ident!r}")
        if ident in seen:
            raise Refused(f"duplicate obligation id {ident!r}")
        seen.add(ident)
        rule = row.get("rule")
        if not isinstance(rule, str) or not rule.strip():
            raise Refused(f"obligation {ident}: `rule` must be a plain-English sentence")
        applies = row.get("applies_to")
        if (
            not isinstance(applies, list)
            or not applies
            or not all(isinstance(glob, str) and glob.strip() for glob in applies)
        ):
            raise Refused(f"obligation {ident}: `applies_to` must be a non-empty list of globs")
        severity = row.get("severity")
        if severity not in SEVERITIES:
            raise Refused(
                f"obligation {ident}: `severity` must be one of {sorted(SEVERITIES)}, "
                f"got {severity!r}"
            )
        checker = row.get("checker", "")
        if not isinstance(checker, str):
            raise Refused(f"obligation {ident}: `checker` must be a command string")
        owner = row.get("owner", "")
        if not isinstance(owner, str) or not owner.strip():
            raise Refused(f"obligation {ident}: `owner` must name the file or gate that owns it")
        checker_digest = row.get("checker_digest")
        if checker_digest is not None and (
            not isinstance(checker_digest, str) or not HEX64.match(checker_digest)
        ):
            raise Refused(f"obligation {ident}: `checker_digest` must be 64 lowercase hex chars")
        witness = row.get("witness")
        if not isinstance(witness, str) or not witness.strip():
            raise Refused(f"obligation {ident}: no witness — a rule without a witness is refused")
        rules.append(
            Obligation(
                id=ident,
                rule=rule.strip(),
                applies_to=tuple(applies),
                severity=severity,
                checker=checker.strip(),
                owner=owner.strip(),
                witness=witness.strip(),
            )
        )
    return rules


def catalogue_rows(root: Path) -> set[str]:
    """Row ids declared by `Entry(name=...)` in the sabotage catalogues, read with `ast` only.

    No import of the engine: the catalogs are data, and a broken sibling module must not stop the
    witness check from naming a missing row. What it cannot see: a row built by a name that is not
    the literal `Entry(name="...")` form; such a row is refused as missing rather than passed.
    """
    found: set[str] = set()
    for rel in CATALOGUES:
        path = root / rel
        if not path.is_file():
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            name = func.id if isinstance(func, ast.Name) else None
            if name != "Entry":
                continue
            for keyword in node.keywords:
                if (
                    keyword.arg == "name"
                    and isinstance(keyword.value, ast.Constant)
                    and isinstance(keyword.value.value, str)
                ):
                    found.add(keyword.value.value)
    return found


def witness_problems(rules: list[Obligation], root: Path) -> list[str]:
    """Every witness must resolve: a catalogue row id or a tracked fixture path under `root`."""
    catalogue = catalogue_rows(root)
    problems: list[str] = []
    for obligation in rules:
        kind, sep, value = obligation.witness.partition(":")
        if not sep or not value.strip():
            problems.append(
                f"{obligation.id}: witness {obligation.witness!r} is not "
                "`sabotage:<row-id>` or `fixture:<path>`"
            )
        elif kind == "sabotage":
            if value not in catalogue:
                problems.append(
                    f"{obligation.id}: witness sabotage:{value} is not a row in the catalogue"
                )
        elif kind == "fixture":
            rel = Path(value)
            if rel.is_absolute() or ".." in rel.parts:
                problems.append(f"{obligation.id}: fixture witness escapes the tree: {value}")
            elif not (root / rel).exists():
                problems.append(f"{obligation.id}: fixture witness {value} does not exist")
        else:
            problems.append(
                f"{obligation.id}: unknown witness kind {kind!r} in {obligation.witness!r}"
            )
    return problems


def _load(root: Path, rules_path: Path) -> tuple[int, list[Obligation], str]:
    """Read, digest-check and validate the rules file; return (version, rules, text)."""
    text = _read(rules_path)
    data = _parse(text, rules_path)
    version, _stored = _frozen(data, text)
    rules = _obligations(data)
    problems = witness_problems(rules, root)
    if problems:
        raise Refused("; ".join(problems))
    return version, rules, text


def _rewrite_version(text: str, new_version: int) -> str:
    r"""Bump `[frozen].version`, leaving every other byte of the file alone.

    The table header must be a line of its own (`^\[frozen\]\s*$`): the file's header comment
    names `[frozen]` in prose, and `str.find` matched that comment instead of the table.
    """
    header = FROZEN_HEADER.search(text)
    if header is None:
        raise Refused("no [frozen] block to rewrite")
    start = header.start()
    following = SECTION_HEADER.search(text, header.end())
    section = text[start:] if following is None else text[start : following.start()]
    matches = VERSION_LINE.findall(section)
    if len(matches) != 1:
        raise Refused(f"[frozen] must hold exactly one version line, found {len(matches)}")
    section = VERSION_LINE.sub(lambda m: f"version = {new_version}{m.group(2)}", section, count=1)
    return text[:start] + section + ("" if following is None else text[following.start() :])


def freeze(root: Path, rules_path: Path, new_version: int | None) -> None:
    """Owner action: recompute the digest only together with a version bump."""
    text = _read(rules_path)
    data = _parse(text, rules_path)
    if new_version is None:
        raise Refused(
            "--freeze needs --version <N>: a digest is never recomputed without a version bump"
        )
    frozen = data.get("frozen")
    if not isinstance(frozen, dict):
        raise Refused("no [frozen] block to freeze")
    current = frozen.get("version")
    if isinstance(current, bool) or not isinstance(current, int):
        raise Refused(f"[frozen].version is not an integer: {current!r}")
    if new_version <= current:
        raise Refused(
            f"--freeze needs a version bump: current version is {current}, asked for {new_version}"
        )
    rules = _obligations(data)
    problems = witness_problems(rules, root)
    if problems:
        raise Refused("; ".join(problems))
    bumped = _rewrite_version(text, new_version)
    if not SHA_LINE.search(bumped):
        raise Refused("no [frozen] sha256 line to rewrite")
    new_digest = digest(bumped)
    rewritten = SHA_LINE.sub(lambda m: f'{m.group(1)}"{new_digest}"{m.group(3)}', bumped, count=1)
    _parse(rewritten, rules_path)
    rules_path.write_text(rewritten, encoding="utf-8")


def changed_files(root: Path, base: str) -> list[str]:
    """Tracked and untracked paths changed against `base`, or a refusal naming the failure."""
    diff = proc.run(("git", "diff", "--name-only", base), cwd=root, timeout=60)
    if diff.code != 0:
        raise Refused(
            f"cannot read the diff against {base!r}: {(diff.stderr or diff.stdout).strip()[:200]}"
        )
    others = proc.run(("git", "ls-files", "--others", "--exclude-standard"), cwd=root, timeout=60)
    if others.code != 0:
        raise Refused(f"cannot read untracked files: {others.stderr.strip()[:200]}")
    names = {line.strip() for line in diff.stdout.splitlines() if line.strip()}
    names |= {line.strip() for line in others.stdout.splitlines() if line.strip()}
    return sorted(names)


def matches(obligation: Obligation, paths: list[str]) -> bool:
    """Does any changed path match any `applies_to` glob (`Path.full_match` semantics)?"""
    return any(Path(path).full_match(glob) for path in paths for glob in obligation.applies_to)


def check_one(obligation: Obligation, root: Path, timeout: float) -> Outcome:
    """Run one checker and read its exit as pass / VIOLATED / NOT MEASURED."""
    command = obligation.checker
    if not command:
        return Outcome(obligation, NOT_MEASURED, 0.0, "no checker command")
    try:
        argv = shlex.split(command)
    except ValueError as exc:
        return Outcome(obligation, NOT_MEASURED, 0.0, f"unparseable checker: {exc}")
    if not argv:
        return Outcome(obligation, NOT_MEASURED, 0.0, "no checker command")
    started = time.monotonic()
    ran = proc.run(argv, cwd=root, timeout=timeout)
    seconds = time.monotonic() - started
    if ran.unavailable:
        detail = str(ran.stderr).strip().splitlines()[-1] if str(ran.stderr).strip() else command
        return Outcome(obligation, NOT_MEASURED, seconds, f"missing checker: {detail}")
    if ran.timed_out:
        return Outcome(obligation, NOT_MEASURED, seconds, f"checker timed out after {timeout:g}s")
    if ran.code == 0:
        return Outcome(obligation, PASSED, seconds)
    if ran.code == 2:
        return Outcome(obligation, NOT_MEASURED, seconds, "checker reported NOT MEASURED (exit 2)")
    return Outcome(obligation, VIOLATED, seconds, f"exit {ran.code}")


def _line(outcome: Outcome) -> str:
    checker = outcome.obligation.checker or "(no checker)"
    detail = f"  — {outcome.detail}" if outcome.detail else ""
    return (
        f"  {outcome.state:<13} {outcome.obligation.id:<31} "
        f"{outcome.seconds:7.2f} s  {checker}{detail}"
    )


def run(
    root: Path,
    rules_path: Path,
    *,
    base: str | None = None,
    run_all: bool = False,
    timeout: float = DEFAULT_TIMEOUT_S,
) -> int:
    """Load, scope, run and print; return the exit code (0 accept, 1 reject, 2 NOT MEASURED)."""
    version, rules, _text = _load(root, rules_path)
    skipped: list[Obligation] = []
    selected = rules
    if base and not run_all:
        paths = changed_files(root, base)
        selected = [rule for rule in rules if matches(rule, paths)]
        skipped = [rule for rule in rules if rule not in selected]
    if not selected:
        print(
            f"obligations: v{version} · 0 of {len(rules)} rule(s) match the diff against {base!r} "
            "— NOT MEASURED"
        )
        return 2
    outcomes = [check_one(rule, root, timeout) for rule in selected]
    broken = [out for out in outcomes if out.state == VIOLATED]
    unmeasured = [out for out in outcomes if out.state == NOT_MEASURED]
    passed = [out for out in outcomes if out.state == PASSED]
    total = sum(out.seconds for out in outcomes)
    print(
        f"obligations: v{version} · {len(rules)} rule(s) · {len(selected)} measured · "
        f"{len(passed)} pass · {len(broken)} VIOLATED · {len(unmeasured)} NOT MEASURED · "
        f"{total:.2f} s"
    )
    for outcome in outcomes:
        print(_line(outcome))
    if skipped:
        print(f"  {SKIPPED:<13} {len(skipped)} rule(s) not matching the diff (not counted)")
    if broken:
        names = ", ".join(f"{out.obligation.id} ({out.detail})" for out in broken)
        print(f"obligations: reject — broken rule(s): {names}")
        if unmeasured:
            names = ", ".join(f"{out.obligation.id} ({out.detail})" for out in unmeasured)
            print(f"obligations: NOT MEASURED — also unmeasured: {names}")
        return 1
    if unmeasured:
        names = ", ".join(f"{out.obligation.id} ({out.detail})" for out in unmeasured)
        print(f"obligations: NOT MEASURED — unmeasured rule(s): {names}")
        return 2
    print(f"obligations: accept — {len(passed)} rule(s) passed, 0 VIOLATED, 0 NOT MEASURED")
    return 0


def verify_witnesses(root: Path, rules_path: Path) -> int:
    """Check every witness exists and print one line per rule; exit 0 only when all resolve."""
    _version, rules, _text = _load(root, rules_path)
    for obligation in rules:
        print(f"  witness ok  {obligation.id:<31} {obligation.witness}")
    print(f"obligations: witnesses {len(rules)}/{len(rules)} ok")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="obligations_check.py",
        description="Run the frozen obligations whose applies_to matches the diff (or all).",
    )
    parser.add_argument("--root", type=Path, default=ROOT, help="checkout to check (default: repo)")
    parser.add_argument(
        "--obligations",
        default=None,
        help=f"rules file, relative to --root (default: {RULES})",
    )
    parser.add_argument("--base", default=None, help="only rules whose applies_to matches git diff")
    parser.add_argument("--all", action="store_true", help="run every rule regardless of --base")
    parser.add_argument(
        "--verify-witnesses", action="store_true", help="check every witness exists, run nothing"
    )
    parser.add_argument("--freeze", action="store_true", help="owner action: rewrite the digest")
    parser.add_argument(
        "--version", type=int, default=None, help="new [frozen].version for --freeze"
    )
    parser.add_argument(
        "--timeout", type=float, default=DEFAULT_TIMEOUT_S, help="seconds one checker may take"
    )
    args = parser.parse_args(argv)
    root = args.root.resolve()
    rules_path = Path(args.obligations) if args.obligations else Path(RULES)
    if not rules_path.is_absolute():
        rules_path = root / rules_path
    try:
        if args.freeze:
            freeze(root, rules_path, args.version)
            print(f"obligations: froze {rules_path} at version {args.version}")
            return 0
        if args.version is not None:
            raise Refused("--version is only meaningful with --freeze")
        if args.verify_witnesses:
            return verify_witnesses(root, rules_path)
        return run(root, rules_path, base=args.base, run_all=args.all, timeout=args.timeout)
    except Refused as exc:
        print(f"obligations: refused — {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
