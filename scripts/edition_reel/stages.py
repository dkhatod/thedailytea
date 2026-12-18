"""Which files can change which stage of one edition: the compose cache's invalidation graph.

The engine cache used to hash **every** file under `app/curated`, so editing a paragraph breaker in
`flow/` also threw away the facts build and the editor's plans and variants — the whole cold compose,
for a change that could only affect the composition. Measured 30 Nov: 102 s of a cold pass is the
plan layer alone, and a lane that edits the engine pays it on every edit.

A stage is a *set of files computed from the import graph*, never a hand-written list: an entry
module's transitive intra-package imports, plus the data files beside them. A new module joins its
stage by being imported, and a module that imports a second stage's module pulls that stage into its
own closure, so the graph cannot be forgotten.

`key(stage)` hashes the files of one stage. Style *data* is not here: it is the explicit style key
(`compose_days.style_sha256`, `probes.real_cache.style_hash`), which both caches already carry, so a
tokens edit still busts what a tokens edit must.
"""

from __future__ import annotations

import ast
import hashlib
from collections.abc import Iterable
from functools import cache
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CURATED = REPO / "backend" / "app" / "curated"

#: The stages a cached compose passes through. `plan` includes `facts`: a plan is built from facts,
#: so a facts edit must rebill the plan.
STAGES: tuple[str, ...] = ("facts", "plan", "compose")

#: The package each stage is entered through, relative to `CURATED`. `contracts` is stated in every
#: stage because every stage validates against it: a validator is an input, and one of its modules
#: (`contracts.rules`) reaches the process through a loader the source graph cannot see.
ENTRIES: dict[str, tuple[str, ...]] = {
    "facts": ("contracts", "facts"),
    "plan": ("contracts", "facts", "editor"),
    "compose": ("contracts", "flow", "critic", "typeset", "styles"),
}

#: The station and its fixtures: a *consumer* of the engine, never an input to a compose, so it is
#: the one package a stage does not bind.
NON_STAGE_PACKAGES: tuple[str, ...] = ("app.curated.probes",)

#: Data sits beside the code that reads it, except the style (its content is the explicit style
#: key) and `dev/` (the station, not the engine).
_NOT_DATA = ("styles", "dev")


def _module_files(directory: Path) -> list[Path]:
    """Every Python file in a package directory, recursively, without caches."""
    return [one for one in sorted(directory.rglob("*.py")) if "__pycache__" not in one.parts]


def _dotted(path: Path) -> str:
    """`app.curated.flow.book`, the form `sys.modules` uses."""
    parts = list(path.relative_to(REPO).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    if "app" not in parts:  # pragma: no cover - every curated module lives under `app`
        raise ValueError(f"{path} is not under an `app` package")
    return ".".join(parts[parts.index("app") :])


def _resolve(module: str) -> Path | None:
    relative = module.removeprefix("app.curated.").replace(".", "/")
    for candidate in (CURATED / f"{relative}.py", CURATED / relative / "__init__.py"):
        if candidate.is_file():
            return candidate
    return None


def _imports(path: Path) -> set[Path]:
    """The files one module imports from its own package: absolute and relative, statically."""
    package = _dotted(path.parent / "__init__.py")
    found: set[Path] = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith("app.curated") and (one := _resolve(alias.name)):
                    found.add(one)
            continue
        if not isinstance(node, ast.ImportFrom):
            continue
        if node.level:
            parts = package.split(".")
            base = ".".join(parts[: len(parts) - (node.level - 1)])
            if node.module:
                base = f"{base}.{node.module}"
        elif node.module and node.module.startswith("app.curated"):
            base = node.module
        else:
            continue
        if (itself := _resolve(base)) is not None:
            found.add(itself)
        for alias in node.names:
            if alias.name != "*" and (one := _resolve(f"{base}.{alias.name}")) is not None:
                found.add(one)
    found.discard(path)
    return found


@cache
def files(name: str) -> tuple[Path, ...]:
    """Every file that can change one stage: the closure of its entries, in path order."""
    if name not in ENTRIES:
        raise KeyError(f"no stage `{name}`; the stages are {', '.join(STAGES)}")
    seen: set[Path] = set()
    pending: list[Path] = []
    for entry in ENTRIES[name]:
        root = CURATED / entry
        pending.extend(_module_files(root) if root.is_dir() else [root.with_suffix(".py")])
    while pending:
        path = pending.pop()
        if path in seen:
            continue
        seen.add(path)
        pending.extend(_imports(path))
    data: list[Path] = []
    for directory in {one.parent for one in seen}:
        if any(part in _NOT_DATA for part in directory.relative_to(CURATED).parts):
            continue
        data.extend(
            one
            for one in sorted(directory.iterdir())
            if one.is_file() and one.suffix in {".json", ".yaml"}
        )
    return tuple(sorted({*seen, *data}))


@cache
def key(name: str) -> str:
    """The content hash of one stage: every file it reads, and no file it does not."""
    digest = hashlib.sha256()
    for path in files(name):
        digest.update(path.relative_to(REPO).as_posix().encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def bundle_key() -> str:
    """What one composed bundle depends on: the plan it composes, and the composer."""
    return f"{key('plan')}:{key('compose')}"


def bound_modules(only: tuple[str, ...] | None = None) -> set[str]:
    """Every module name a stage binds, with its packages: the set a real run must not exceed."""
    named = {
        _dotted(one) for name in (only or STAGES) for one in files(name) if one.suffix == ".py"
    }
    packages = {
        one.rsplit(".", depth)[0] for one in named for depth in range(1, one.count(".") + 1)
    }
    return named | packages


def uncovered(loaded: Iterable[str], only: tuple[str, ...] | None = None) -> set[str]:
    """Loaded `app.curated` modules the named stages do not bind: a dynamic import the graph misses."""
    bound = bound_modules(only)
    return {
        one
        for one in loaded
        if one.startswith("app.curated")
        and one not in bound
        and not one.startswith(NON_STAGE_PACKAGES)
    }


def summarise() -> dict[str, int]:
    """One row per stage: how many files it binds. The evidence and the test read this."""
    return {one: len(files(one)) for one in STAGES}


def _report() -> str:
    """`--key-only`: the digests and file counts, with no build behind them.

    A key change is otherwise paid in cold builds (measured: 133 s to prove a 1.72 s win), so the
    loop for designing one must not compose anything.
    """
    rows = [
        f"{name:8s} {len(files(name)):4d} files  {key(name)[:16]}  "
        f"{sorted({one.relative_to(CURATED).parts[0] for one in files(name)})}"
        for name in STAGES
    ]
    return "\n".join([*rows, f"{'bundle':8s} {bundle_key()[:33]}"])


if __name__ == "__main__":  # python stages.py [--key-only]
    print(_report())
