#!/usr/bin/env python3
"""`make verify-static-changed`'s import-contract row: does this diff break a contract, and whose?

The scoped static stage ran ruff, format, pyrefly and the size gate, and never asked import-linter.
Measured 16 Dec at `8c4d8e04f`: the tree's contracts were red (`app.curated.flow.pages.page_air ->
app.curated.styles`, l.72) and `make verify-changed BASE=<sha>` was **green** on it, because only
CI's backend job and `make verify-fast`'s `imports` stage ran the contracts. A change that broke one
rode the composed lane gate to a green. This script is that row of the stage.

**Selection, because the contracts are a fact about the tree and the gate is scoped.** A contract
cannot be scoped by a file list, so what is scoped is the question *can this diff break one*: a
changed `.py` in a top-level package that holds a module a contract names in `pyproject.toml`
`[tool.importlinter]` (any file under `backend/app/` here — a chain through a non-contracted module
like `app/config.py` still breaks a contract from `app.curated`), or `pyproject.toml` itself, which
holds the contract block. Nothing here restates the contract — the module names come from that
block and are resolved to paths through `harness/harness.toml` `[visibility] path_roots`, the same
owner the import graph uses. A docs-only diff (or a lane that touched only scripts) skips the row
and prints that it skipped; `skipped` is a measurement, never a pass. A module a contract names
that is not in this tree widens the selection instead of narrowing it: an unread contract is not a
clean one.
**Attribution, because a red that predates the lane must not blind the gate.** The contracts at
this base are red for a reason no lane introduced, and a gate that is red for everything is a gate
no lane reads. So this row asks the question `scripts/static_delta.py` asks of ruff and pyrefly:
the contracts run here and in a throwaway worktree of the base — each tree in the environment that
belongs to it (`static_delta_env` owns that choice: a base checkout measured in *this* venv
resolves `app` under two names) — and only a break the base does not already have is fatal. The
ones it has are printed as pre-existing, by name. A signature is
`<contract>|<forbidden module from the full chain>`: the contract's own name and the final module
the printed chain reaches, without `(l.N)`, which moves with every edit and without the
representative chain lint-imports picks (it reports the same pre-existing break as
`flow.book` vs `flow.fill_ladder` across runs). What this cannot see: a new chain to an
already-broken forbidden target under the same contract keeps the same signature.
**The command is CI's**: `uv run lint-imports`, through the one table below. `--no-logo` is the
only addition: the banner is 10 lines of art between a reader and the verdict lines.

Exit: 0 green or skipped (printed), 1 this diff breaks a contract the base keeps, 2 not measured —
the base cannot be diffed against, the base side could not run, or the tool exited red with no
contract verdict this reader can parse.
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
import tempfile
import tomllib
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
_TOOL_DIR = ROOT / "harness" / "bin"
if str(_TOOL_DIR) not in sys.path:
    # Appended, never inserted at 0: `harness/bin/harness.py` would shadow the `harness` package —
    # the same two lines `scripts/static_delta.py` opens with, for the same reason.
    sys.path.append(str(_TOOL_DIR))

from harness.core import proc  # noqa: E402 - after ROOT
from static_delta_env import tool_env, uv_prefix  # noqa: E402  # pyrefly: ignore[missing-import]
from tdt_test_visibility.selector_closure import module_file_candidates  # noqa: E402

#: `uv run lint-imports`, as CI's backend job spells it; the one place this file names it.
LINT = ("lint-imports", "--no-logo")
TIMEOUT_S = 120.0
GREEN, RED, NOT_MEASURED = 0, 1, 2

#: `Plugins import only the plugin SDK KEPT` — a contract's name and its verdict, one per line.
#: Floor contracts use `ignore_imports`, so a verdict can carry ` (N ignored imports)` (singular
#: for one); the suffix is not part of the contract's name.
VERDICT = re.compile(r"^(?P<name>\S.*?) (?P<verdict>KEPT|BROKEN)(?: \(\d+ ignored imports?\))?$")
#: The underline that turns a name into a section header in the broken-contracts detail.
UNDERLINE = re.compile(r"^-{3,}$")
#: `-   app.curated.flow.pages.page_air -> app.curated.styles (l.72)` — the edge that broke it.
BULLET = re.compile(r"^-\s+(?P<chain>.+)$")
#: Line references move with every edit above them and wrap across lines, so they are not part
#: of the signature (`(l.36)`, or `(l.8, l.11, l.14, ` + `l.17, l.20)` on a narrow terminal).
LINE_REF = re.compile(r"\s*\(l\..*$")
#: Rich keeps bolding headings under `NO_COLOR=1` and a forced tty (the review ran the command
#: in a terminal and saw `\x1b[1m<contract>\x1b[0m`), so strip every escape before parsing.
#: The old parser lost both the heading and its underline and collapsed every broken contract to
#: `<contract>|`, which made a new edge under an already-broken contract read as pre-existing.
ANSI_ESCAPE = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)|[@-Z\\-_])")


def _target_module(chain: list[str]) -> str:
    """The final module on a printed chain: every hop joined, `(l.N)` stripped, last hop's right."""
    hops: list[str] = []
    for line in chain:
        cleaned = LINE_REF.sub("", line.strip())
        hops.extend(part.strip() for part in cleaned.split("->") if part.strip())
    return hops[-1] if hops else ""


def signatures(output: str) -> set[str]:
    """`<contract>|<forbidden module from the full chain>` for every broken contract printed.
    The verdict lines name what broke and the bullet chains name the forbidden target that broke
    it. The signature stops at the target module rather than the representative chain: lint-imports
    picks different chains for the same pre-existing break across runs (`flow.book` vs
    `flow.fill_ladder`), so a chain-level signature is flaky while the target is stable. A
    contract that reads BROKEN with no bullet printed keeps a row of its own (`<contract>|`), so a
    contract type this reader has not met is a red rather than an empty set that reads as
    `0 introduced`. Colour and cursor escapes are stripped first: real output on a tty bolds the
    headings even with `NO_COLOR=1`, and a parser that kept them saw no section behind BROKEN.
    """
    lines = [ANSI_ESCAPE.sub("", line).rstrip() for line in output.splitlines()]
    broken = {
        match["name"]
        for line in lines
        if (match := VERDICT.match(line.strip())) and match["verdict"] == "BROKEN"
    }
    found: set[str] = set()
    current: str | None = None
    chain: list[str] = []

    def flush() -> None:
        nonlocal chain
        if current is not None and chain:
            target = _target_module(chain)
            if target:
                found.add(f"{current}|{target}")
        chain = []

    for index, line in enumerate(lines):
        stripped = line.strip()
        after = lines[index + 1].strip() if index + 1 < len(lines) else ""
        if stripped in broken and UNDERLINE.match(after):
            flush()
            current = stripped
            continue
        bullet = BULLET.match(stripped) if current is not None else None
        if bullet:
            flush()
            chain.append(bullet["chain"])
            continue
        if current is not None and chain and "->" in stripped and not stripped.endswith(":"):
            chain.append(stripped)
            continue
        flush()
    flush()
    for name in broken:
        if not any(one.startswith(f"{name}|") for one in found):
            found.add(f"{name}|")
    return found


def contracted_modules(root: Path = ROOT) -> tuple[list[str], bool]:
    """Every module a contract names as a source, and whether the whole block was readable.
    `pyproject.toml`'s `[tool.importlinter]` owns the contract set and this reads it rather than
    restating it. A contract whose shape names no module this reader knows is `unreadable`, and a
    caller that cannot narrow the selection runs the check instead of skipping it.
    """
    raw = (root / "pyproject.toml").read_text(encoding="utf-8")
    config = tomllib.loads(raw).get("tool", {}).get("importlinter", {})
    modules: list[str] = []
    readable = True
    for contract in config.get("contracts", []):
        named = [*contract.get("source_modules", ()), *contract.get("modules", ())]
        for layer in contract.get("layers", ()):
            named.extend([layer] if isinstance(layer, str) else list(layer))
        if not named:
            readable = False
        modules.extend(named)
    return list(dict.fromkeys(modules)), readable


def path_roots(root: Path = ROOT) -> tuple[str, ...]:
    """Where python lives in this checkout: `harness/harness.toml` `[visibility] path_roots`."""
    raw = (root / "harness" / "harness.toml").read_text(encoding="utf-8")
    return tuple(tomllib.loads(raw)["visibility"]["path_roots"])


def contracted_paths(root: Path = ROOT) -> tuple[tuple[str, ...], bool]:
    """Repo-relative paths whose edit can break a contract, and whether all of them resolved.
    A package module (`app.curated.flow`) is its directory; a single-module one (`app.main`) is
    its file. `resolved` is False when a module a contract names is nowhere in this tree.
    """
    modules, readable = contracted_modules(root)
    roots = path_roots(root)
    prefixes: list[str] = []
    resolved = readable
    for module in modules:
        here = [rel for rel in module_file_candidates(module, roots) if (root / rel).exists()]
        if not here:
            resolved = False
            continue
        for rel in here:
            if rel.endswith("/__init__.py"):
                prefixes.append(f"{rel.removesuffix('/__init__.py')}/")
            else:
                prefixes.append(rel)
    return tuple(sorted(set(prefixes))), resolved


def contracted_packages(root: Path = ROOT) -> tuple[tuple[str, ...], bool]:
    """Directories of the top-level packages holding the modules a contract names.

    A contract forbids an import chain, not one file: `app.curated.probes.outcomes -> app.config ->
    app.composition` broke the curated-composers contract when only `backend/app/config.py`
    changed, and the file-scoped prefixes above could not see it. Every module the chain can pass
    through lives under the contracted module's top-level package (`backend/app/` here), so a
    change anywhere in that package can turn a kept chain broken. `resolved` is False when a
    named module is not in the tree, the same widening rule as `contracted_paths`.
    """
    modules, readable = contracted_modules(root)
    roots = path_roots(root)
    directories: list[str] = []
    resolved = readable
    for module in modules:
        parts = module.split(".")
        if len(parts) < 2:
            continue
        found = [
            f"{prefix}{parts[0]}/" for prefix in roots if (root / f"{prefix}{parts[0]}").is_dir()
        ]
        if not found:
            resolved = False
        directories.extend(found)
    return tuple(sorted(set(directories))), resolved


def selected(changed: Sequence[str], root: Path = ROOT) -> tuple[bool, str]:
    """Whether this diff can break a contract, with the sentence the row prints either way."""
    if "pyproject.toml" in changed:
        return True, "pyproject.toml changed — the contract set lives in it"
    prefixes, resolved = contracted_paths(root)
    packages, packages_resolved = contracted_packages(root)
    if not resolved or not packages_resolved:
        return (
            True,
            "a module a contract names is not in this tree — the selection cannot be narrowed, so"
            " the contracts run",
        )
    hit = sorted(
        {rel for rel in changed if any(rel == one or rel.startswith(one) for one in prefixes)}
    )
    if hit:
        listed = ", ".join(hit[:2]) + ("…" if len(hit) > 2 else "")
        return True, f"{len(hit)} changed file(s) under a contracted module: {listed}"
    near = sorted({rel for rel in changed if any(rel.startswith(one) for one in packages)})
    if near:
        listed = ", ".join(near[:2]) + ("…" if len(near) > 2 else "")
        return (
            True,
            f"{len(near)} changed file(s) in a package holding contracted modules: {listed}",
        )
    return False, (
        f"no contracted module and no pyproject.toml changed ({len(changed)} file(s) changed)"
    )


def changed(base: str, root: Path = ROOT) -> list[str]:
    """The paths this lane touched, from the one owner of "what changed" (`quick_affected`).
    `.toml` rides along because `pyproject.toml` holds the contract set and no `.py` filter sees it.
    """
    import quick_affected  # pyrefly: ignore[missing-import] - a sibling script

    return quick_affected.changed_files(root, base, suffixes=(".py", ".toml"))


def lint_command(cwd: Path, root: Path = ROOT) -> list[str]:
    """`uv run lint-imports` in the environment that belongs to the tree being measured."""
    return [*uv_prefix(cwd, root), *LINT]


def measure(cwd: Path, root: Path = ROOT) -> tuple[set[str], int, str]:
    """The contracts in `cwd`'s own environment: (signatures, exit code, the tool's output)."""
    ran = proc.run(lint_command(cwd, root), cwd=cwd, env=tool_env(cwd, root), timeout=TIMEOUT_S)
    text = f"{ran.stdout}{ran.stderr}"
    return signatures(text), ran.code, text


def at_base(base: str, root: Path = ROOT) -> tuple[set[str], int] | None:
    """The same contracts in a throwaway worktree of `base`; `None` when that could not be measured.
    The worktree dance is `scripts/static_delta.py`'s, one tree measured in its own venv: `None`
    is a refusal the caller prints, never an empty set that reads as "the base is clean".
    """
    tree = Path(tempfile.mkdtemp(prefix="import-contracts-base-"))
    try:
        added = proc.run(
            ["git", "worktree", "add", "--detach", str(tree), base],
            cwd=root,
            timeout=TIMEOUT_S,
        )
        if added.code != 0:
            return None
        found, code, _out = measure(tree, root)
        if code not in (0, 1) or (code == 1 and not found):
            # `uv` refusing (exit 2) is an environment that never ran, and a red with no verdict
            # line is a config error rather than a contract break: neither is a base to attribute
            # against, and an empty set here would file every break the tree has as introduced.
            return None
        return found, code
    finally:
        proc.run(
            ["git", "worktree", "remove", "--force", str(tree)],
            cwd=root,
            timeout=TIMEOUT_S,
        )
        shutil.rmtree(tree, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--base",
        metavar="REF",
        help="the ref this lane is against; default: the claim this checkout recorded, else the "
        "merge base with main (scripts/verdict_base.py owns the choice and prints the reason)",
    )
    args = parser.parse_args(argv)
    import base_refusal  # pyrefly: ignore[missing-import] - a sibling script
    import static_changed  # pyrefly: ignore[missing-import] - a sibling script
    import verdict_base  # pyrefly: ignore[missing-import] - a sibling script

    ref, why, source = static_changed.base_for(args.base)
    chosen = verdict_base.Base(ref, why, source)
    try:
        touched = changed(ref)
    except SystemExit as refused:
        reason = str(refused.code).splitlines()[0] if refused.code else "no reason given"
        print(f"import-contracts: NOT MEASURED — the base cannot be diffed against: {reason}")
        return NOT_MEASURED
    if refusal := base_refusal.stale_guess(chosen, len(touched)):
        print(f"import-contracts: NOT MEASURED — {refusal}")
        return NOT_MEASURED
    runs, why_run = selected(touched, ROOT)
    if not runs:
        print(f"import-contracts: skipped, not passed — {why_run}")
        return GREEN
    print(f"import-contracts: {why_run}")
    here, code, out = measure(ROOT, ROOT)
    if code == 0:
        print("import-contracts: green — every contract in pyproject.toml is kept here")
        return GREEN
    if not here:
        said = next((line.strip() for line in out.splitlines() if line.strip()), "no output")
        print(
            f"import-contracts: RED — uv run lint-imports exited {code} and printed no contract"
            f" verdict this reader can name: {said[:200]}"
        )
        return RED
    base_side = at_base(ref, ROOT)
    if base_side is None:
        print(
            f"import-contracts: NOT MEASURED — the contracts at {ref} could not be measured in a"
            " worktree of it, so a break here cannot be told from one this line inherited"
        )
        return NOT_MEASURED
    theirs, base_code = base_side
    introduced, preexisting = sorted(here - theirs), sorted(here & theirs)
    print(
        f"import-contracts: {len(introduced)} introduced, {len(preexisting)} pre-existing,"
        f" {len(theirs - here)} fixed (uv run lint-imports exit {code}, base exit {base_code})"
    )
    for label, items in (("INTRODUCED", introduced), ("pre-existing", preexisting)):
        if items:
            print(f"  {label}:")
            print("\n".join(f"    {one}" for one in items))
    if introduced:
        print(
            f"import-contracts: FAIL — this diff breaks {len(introduced)} contract row(s) the base"
            f" at {ref} keeps"
        )
        return RED
    print(f"import-contracts: green — every broken contract predates {ref}")
    return GREEN


if __name__ == "__main__":
    sys.exit(main())
