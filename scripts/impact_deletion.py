"""Base-tree namers of a deleted path: who named it at `base` and still exists at HEAD.

`ModuleGraph.importers_naming` reads the import statements still in the tree, so a commit that
deletes a module **and** its importers in the same change -- the natural cleanup -- leaves no
statement naming it and `scripts/impact.py::select` fell back to the whole suite. The files the
removal broke are visible in the base tree: a test edited to drop the import still exists at HEAD
and still named the module at `base`.

**The mechanism and its cost.** One `git show <base>:harness/harness.toml` reads the `[visibility]
path_roots` a name resolved against there, then one `git cat-file --batch` reads the base text of
the files that could have dropped the name. With the layout unchanged that candidate set is
`touched` plus the head-tree namers: a surviving file whose bytes did not change still holds its
statements, which `importers_naming` already found, so only an edited or added file can be a namer
the head tree no longer sees. When the layout itself changed the roots differ for every file, so
every graph file is a candidate. Each text is parsed by `selector_closure.imports_from_text` and
matched with the same `module_file_candidates` rule `importers_naming` uses -- the same question
asked of yesterday's bytes. A tree with no deleted python file pays nothing: no git runs.

**What it cannot see.** A move is mapped, not guessed: `renames()` reads git's own rename
detection (`-M`) so a moved path's old name is still searched for stale importers while the new
path is in `changed()`. A renamed *test* whose old path nothing names survives only through the new
path's closure; a true non-test removal with no namer still stays on the fallback, while a
deleted test file is a leaf no import needs to name. A changed layout only widens the candidates.
"""

from __future__ import annotations

import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "harness" / "bin"
for entry in (str(BIN), str(ROOT)):
    if entry in sys.path:
        sys.path.remove(entry)
    sys.path.insert(0, entry)

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import] - after ROOT
from tools.test_visibility import removed_paths, replacements  # noqa: E402
from tools.test_visibility.selector_closure import (  # noqa: E402
    ModuleGraph,
    imports_from_text,
    module_file_candidates,
)

from scripts import base_refusal  # noqa: E402  # pyrefly: ignore[missing-import]


def deletions(root: Path, base: str) -> list[str]:
    """The `.py` files this tree deleted against `base`: a removal changes who is reachable.

    `-M` makes rename detection explicit rather than a git-config default: a moved path is `R`
    (see `renames()`) and never a `D`, so the two rungs cannot both answer for one file.
    """
    ref = base_refusal.diff_ref(root, base)
    argv = ("git", "diff", "-M", "--name-status", "--diff-filter=D", ref, "--", "*.py")
    done = proc.run(argv, cwd=root)
    status = done.stdout if done.code == 0 else ""
    return sorted(line.split("\t", 1)[1] for line in status.splitlines() if "\t" in line)


def renames(root: Path, base: str) -> list[tuple[str, str]]:
    """The `.py` files this tree moved against `base` as `(old, new)`, git's rename detection.

    A move is invisible to the deletion rung: git classifies it `R`, so `--diff-filter=D` returns
    nothing and a surviving file that still imports the old path is never searched. The map keeps
    both names: the new path is in `changed()` (ACMR) and selects its own importers, and the old
    path's namers are seeded beside it. A true removal has no entry here and keeps its fallback.
    """
    ref = base_refusal.diff_ref(root, base)
    argv = ("git", "diff", "-M", "--name-status", "--diff-filter=R", ref, "--", "*.py")
    done = proc.run(argv, cwd=root)
    status = done.stdout if done.code == 0 else ""
    found: list[tuple[str, str]] = []
    for line in status.splitlines():
        parts = line.split("\t")
        if len(parts) >= 3 and parts[0].startswith("R"):
            found.append((parts[1], parts[2]))
    return sorted(found)


def gone(root: Path, base: str) -> tuple[list[str], list[tuple[str, str]]]:
    """The `.py` paths lost vs `base`: true deletions and moves old -> new (git + declared)."""
    return replacements.reconcile(root, deletions(root, base), renames(root, base))


def with_moved_naming(
    naming: tuple[str, ...], graph: ModuleGraph, renamed: list[tuple[str, str]]
) -> tuple[str, ...]:
    """The importers still naming a moved-away path, beside the deleted paths' own namers.

    Kept apart from `naming` until the deletion sentence is decided: a stale importer of a
    renamed module must not answer for a true removal that nothing names.
    """
    if not renamed:
        return naming
    moved = {hit for old, _new in renamed for hit in graph.importers_naming(old)}
    return tuple(sorted({*naming, *moved}))


def deletion_sentence(removed: list[str], limit: int) -> str:
    """The deletion fallback sentence; the caller's own namer condition decides if it applies."""
    return removed_paths.deletion_sentence(removed, limit)


def _git_bytes(root: Path, *args: str, input: bytes | None = None) -> bytes:
    """One git command's stdout bytes, or `b""` -- a tree with no git has no base to read."""
    try:
        done = proc.run(("git", *args), cwd=root, input=input, text=False)
    except OSError:
        return b""
    return done.stdout if done.code == 0 else b""


def _base_path_roots(root: Path, base: str) -> tuple[str, ...]:
    """`[tool.tdt.visibility] path_roots` as of `base`, the roots a base import name used."""
    raw = _git_bytes(root, "show", f"{base}:pyproject.toml")
    if not raw:
        return ()
    try:
        table = (
            tomllib.loads(raw.decode("utf-8")).get("tool", {}).get("tdt", {}).get("visibility", {})
        )
    except Exception:
        return ()
    roots = table.get("path_roots") if isinstance(table, dict) else None
    if not isinstance(roots, list):
        return ()
    return tuple(item for item in roots if isinstance(item, str))


def _base_texts(root: Path, base: str, paths: list[str]) -> dict[str, str]:
    """Each candidate's base text, from one `git cat-file --batch`; a missing path is skipped."""
    if not paths:
        return {}
    asked = "".join(f"{base}:{path}\n" for path in paths).encode("utf-8")
    data = _git_bytes(root, "cat-file", "--batch", input=asked)
    texts: dict[str, str] = {}
    pos = 0
    for path in paths:
        end = data.find(b"\n", pos)
        if end < 0:
            break
        header = data[pos:end].split()
        pos = end + 1
        if len(header) < 3 or header[1] != b"blob":
            continue  # `<name> missing`: a file the base tree did not have
        size = int(header[2])
        texts[path] = data[pos : pos + size].decode("utf-8", errors="ignore")
        pos += size + 1
    return texts


def base_importers(
    root: Path,
    base: str,
    removed: list[str] | tuple[str, ...],
    graph: ModuleGraph,
    head_naming: tuple[str, ...],
    touched: list[str] | tuple[str, ...],
) -> tuple[str, ...]:
    """Surviving base-tree namers of a removed path that `head_naming` does not already name.

    Only files that exist at HEAD and are in `graph` are returned: a deleted test cannot be
    selected, and a path outside the scan roots is no candidate. `head_naming` is subtracted
    because the deletion clause for the statements still in the tree already counts those files.
    """
    if not removed:
        return ()
    files = set(graph.files())
    roots = _base_path_roots(root, base)
    if roots == graph.layout.path_roots:
        candidates = sorted((set(touched) | set(head_naming)) & files)
    else:
        candidates = sorted(files)
    texts = _base_texts(root, base, candidates)
    named: list[str] = []
    for rel_file, text in sorted(texts.items()):
        here = Path(rel_file).parent.as_posix()
        local = roots + (("",) if here in ("", ".") else (f"{here}/",))
        imported = imports_from_text(text, rel_file)[0]
        if any(
            path in module_file_candidates(name, local) for name in imported for path in removed
        ):
            named.append(rel_file)
    already = set(head_naming)
    return tuple(path for path in named if path not in already)
