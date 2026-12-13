"""Seam impact receipt: what a change touches, and which tests to run first.

The db-redesign slices changed seams (editor kwargs, providers shape, starter
gallery, fetch trigger) without updating the tests that consume them, and the
19 failures surfaced weeks later in CI. This receipt makes the blast radius
visible at slice time instead:

    uv run python scripts/seam_impact.py [--base <git-ref>] [--root <path>]

It lists the changed files (committed since the base, plus uncommitted work,
via the harness's own `gitutil.paths_since`), the touched seams per
`harness/harness.toml` (warn paths, domains, doc tiers, configured seam
checks -- parsed by `harness/bin/seams.py` + `env.py`, never re-parsed here),
and candidate affected tests: test files that reference a changed seam file
by repo path, by dotted module, by package import, or -- for `backend/app`
modules -- by a top-level name defined in the changed file appearing on an
import line.

Honest limits, printed on every receipt: candidates are grep references, not
test runs and not verdicts. Tests were not run, so nothing here is proved red
or green, at the base or at HEAD. Indirect consumers (barrels re-exporting a
name, dynamically built strings, frontend callers of a changed API) can be
missed; a candidate match can also be a coincidence a human must judge.

Exit codes: 0 = receipt printed (always; the receipt is advisory and CI
wiring decides what, if anything, is enforced). 2 = usage error (bad or
unresolvable base, missing harness config, not a git checkout).

Default base: the merge-base with `origin/main` when it resolves, else
`HEAD~1`.
"""

from __future__ import annotations

import argparse
import ast
import subprocess
import sys
from pathlib import Path

MAX_MATCHES_PER_TEST = 3
FRONTEND_SUFFIXES = {".ts", ".tsx", ".js", ".svelte"}


def _git(root: Path, *args: str) -> str | None:
    try:
        r = subprocess.run(  # noqa: S603 - fixed git argv, no shell
            ["git", *args],  # noqa: S607 - resolved via PATH like every git call here
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return None
    if r.returncode != 0:
        return None
    return r.stdout.strip() or None


def _default_base(root: Path) -> str:
    merged = _git(root, "merge-base", "origin/main", "HEAD")
    return merged or "HEAD~1"


def _defined_names(path: Path) -> list[str]:
    """Top-level defs/classes in a module: the names an importer can name."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
    except (OSError, SyntaxError, ValueError):
        return []
    names: list[str] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.append(node.name)
    return names


def _dotted_for(rel: str) -> str | None:
    """Dotted module for a backend Python path (`__init__` -> its package)."""
    if not rel.endswith(".py"):
        return None
    stem = rel[len("backend/") :] if rel.startswith("backend/") else rel
    dotted = stem[: -len(".py")].replace("/", ".")
    if dotted.endswith(".__init__"):
        dotted = dotted[: -len(".__init__")]
    return dotted or None


def _imports_of(tree: ast.Module) -> list[tuple[str, str, str, int]]:
    """(from-module, imported name, full dotted path, lineno) per import alias."""
    records: list[tuple[str, str, str, int]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            module = node.module or ""
            for alias in node.names:
                full = f"{module}.{alias.name}" if module else alias.name
                records.append((module, alias.name, full, node.lineno))
        elif isinstance(node, ast.Import):
            for alias in node.names:
                records.append(("", alias.name, alias.name, node.lineno))
    return records


def _matches_imports(
    records: list[tuple[str, str, str, int]],
    lines: list[str],
    dotted: str,
    defined: set[str],
) -> list[tuple[str, int, str]]:
    """(needle, lineno, snippet) for imports reaching `dotted`/its names."""
    matches = []
    for module, imported, full, lineno in records:
        if full == dotted or full.startswith(dotted + "."):
            needle = dotted
        elif module == dotted and imported in defined:
            needle = imported
        else:
            continue
        snippet = lines[lineno - 1].strip()[:140] if 1 <= lineno <= len(lines) else ""
        matches.append((needle, lineno, snippet))
    return matches


def _test_files(root: Path) -> list[Path]:
    files: list[Path] = []
    backend_tests = root / "backend" / "tests"
    if backend_tests.is_dir():
        files.extend(sorted(backend_tests.rglob("*.py")))
    for base in (root / "frontend" / "src", root / "frontend" / "tests"):
        if base.is_dir():
            files.extend(p for p in sorted(base.rglob("*")) if p.suffix in FRONTEND_SUFFIXES)
    return files


def _add_match(
    matches: list[tuple[str, int, str]],
    seen: set[tuple[str, int]],
    needle: str,
    lineno: int,
    snippet: str,
) -> None:
    key = (needle, lineno)
    if key not in seen:
        seen.add(key)
        matches.append((needle, lineno, snippet))


def _candidate_tests(root: Path, seam_paths: list[str]) -> dict[str, list[tuple[str, int, str]]]:
    """Test rel path -> [(needle, lineno, snippet)], capped per file on print.

    Python tests: repo-path and dotted-module strings anywhere, plus AST
    import matches (module reached, or a defined name imported from it).
    Bare defined names count only for `backend/app` modules -- `upgrade` in
    a migration would otherwise match half the migration tests -- and only
    via a real import of that name from that module. Frontend tests: the
    repo-path string only (a seam path an issue or fixture names verbatim).
    """
    seam_info: dict[str, tuple[str | None, set[str]]] = {}
    for rel in seam_paths:
        defined = set(_defined_names(root / rel)) if rel.startswith("backend/app/") else set()
        seam_info[rel] = (_dotted_for(rel), defined)
    found: dict[str, list[tuple[str, int, str]]] = {}
    for test_path in _test_files(root):
        rel_test = str(test_path.relative_to(root))
        is_frontend = rel_test.startswith("frontend/")
        try:
            text = test_path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        lines = text.splitlines()
        matches: list[tuple[str, int, str]] = []
        seen: set[tuple[str, int]] = set()

        records: list[tuple[str, str, str, int]] = []
        if not is_frontend:
            try:
                records = _imports_of(ast.parse(text))
            except SyntaxError:
                records = []
        for rel in seam_paths:
            dotted, defined = seam_info[rel]
            # Whole-text pre-check: most seams are absent from most files, and
            # a C substring scan beats a Python line loop over every pair.
            if rel in text:
                for lineno, line in enumerate(lines, 1):
                    if rel in line:
                        _add_match(matches, seen, rel, lineno, line.strip()[:140])
            if dotted is not None and not is_frontend and dotted in text:
                for lineno, line in enumerate(lines, 1):
                    if dotted in line:
                        _add_match(matches, seen, dotted, lineno, line.strip()[:140])
            if dotted is not None:
                for needle, lineno, snippet in _matches_imports(records, lines, dotted, defined):
                    _add_match(matches, seen, needle, lineno, snippet)
        if matches:
            found[rel_test] = matches
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--base",
        metavar="GIT-REF",
        help=(
            "compare against this Git revision (default: merge-base with origin/main, else HEAD~1)"
        ),
    )
    parser.add_argument(
        "--root", metavar="PATH", help="checkout to inspect (default: this script's repository)"
    )
    args = parser.parse_args(argv)

    root = Path(args.root).resolve() if args.root else Path(__file__).resolve().parents[1]
    harness_bin = root / "harness" / "bin"
    if (
        not (root / "harness" / "harness.toml").is_file()
        or not (harness_bin / "seams.py").is_file()
    ):
        print(
            f"[error] seam impact: {root} has no harness/harness.toml or harness/bin/seams.py",
            file=sys.stderr,
        )
        return 2
    sys.path.insert(0, str(harness_bin))
    import env  # harness/bin/env.py: the one config loader
    import seams  # harness/bin/seams.py: domain + seam-check lookups
    from gitutil import paths_since  # harness/bin/gitutil.py: changed paths

    env.configure(root)
    base = args.base.strip() if args.base else _default_base(root)
    if args.base is not None and not base:
        print("[error] seam impact: --base must name a Git revision", file=sys.stderr)
        return 2
    try:
        changed = paths_since(base)
    except ValueError as err:
        print(f"[error] seam impact: {err} (pass --base <git-ref>)", file=sys.stderr)
        return 2
    resolved = _git(root, "rev-parse", "--verify", f"{base}^{{commit}}") or base

    warn = env.CFG.get("seam_warn", {})
    warn_enabled = warn.get("enabled") is True
    warn_paths = warn.get("warn_paths", []) if warn_enabled else []
    rules = env.CFG.get("doc_triggers", {}).get("rule", [])

    touched: list[tuple[str, str | None, list[str], bool, list[str]]] = []
    for path in changed:
        tiers = sorted(
            {
                str(rule["tier"])
                for rule in rules
                if any(path.startswith(p) for p in rule.get("paths", []))
            }
        )
        warn_hit = any(path.startswith(w) for w in warn_paths)
        if warn_hit or tiers:
            touched.append(
                (path, seams.domain_for_path(path), tiers, warn_hit, seams.seam_checks_for(path))
            )

    print("# Seam impact receipt")
    print()
    print(f"Base: `{base}` (resolved `{resolved}`)")
    print(f"Changed files: {len(changed)}")
    print()
    print("## Touched seams")
    print()
    if not touched:
        print("- no touched seams")
    for path, domain, tiers, warn_hit, checks in touched:
        tier_text = ", ".join(tiers) if tiers else "none in doc_triggers"
        print(
            f"- `{path}` — domain: {domain or 'unmapped'}; "
            f"doc tier: {tier_text}; seam_warn: {'yes' if warn_hit else 'no'}"
        )
        if checks:
            for command in checks:
                print(f"  - seam check: `{command}`")
        elif warn_hit:
            print("  - seam check: none configured in [seam_checks]")
    print()
    print("## Changed files")
    print()
    if changed:
        for path in changed:
            print(f"- `{path}`")
    else:
        print("- none")
    print()
    print("## Candidate affected tests")
    print()
    candidates = _candidate_tests(root, [t[0] for t in touched])
    if not candidates:
        print("- none found by reference grep")
    for rel_test in sorted(candidates):
        print(f"- `{rel_test}`")
        matches = candidates[rel_test]
        for needle, lineno, snippet in matches[:MAX_MATCHES_PER_TEST]:
            print(f"  - `{needle}` ({rel_test}:{lineno}): {snippet}")
        if len(matches) > MAX_MATCHES_PER_TEST:
            print(f"  - …and {len(matches) - MAX_MATCHES_PER_TEST} more matches")
    print()
    print("## Limits")
    print()
    print(
        "- Candidates are reference matches (repo path, dotted module, "
        "package import, or a defined name imported from the changed "
        "module), not verdicts: tests were not run, so nothing here is "
        "proved red or green at the base or at HEAD."
    )
    print(
        "- A candidate is a prompt to run that test first. Indirect "
        "consumers can be missed, and a match can be a coincidence."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
