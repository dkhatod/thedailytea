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

**What it cannot see.** A rename is not inferred: a renamed file's old path is gone at HEAD, so a
test renamed in the same commit as the deletion names nothing surviving and stays on the fallback,
where it is unknowable rather than guessed. A changed layout only widens the candidates.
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
from tdt_test_visibility.selector_closure import (  # noqa: E402
    ModuleGraph,
    imports_from_text,
    module_file_candidates,
)


def deletions(root: Path, base: str) -> list[str]:
    """The `.py` files this tree deleted against `base`: a removal changes who is reachable."""
    argv = ("git", "diff", "--name-status", "--diff-filter=D", base, "--", "*.py")
    done = proc.run(argv, cwd=root)
    status = done.stdout if done.code == 0 else ""
    return sorted(line.split("\t", 1)[1] for line in status.splitlines() if "\t" in line)


def _git_bytes(root: Path, *args: str, input: bytes | None = None) -> bytes:
    """One git command's stdout bytes, or `b""` -- a tree with no git has no base to read."""
    try:
        done = proc.run(("git", *args), cwd=root, input=input, text=False)
    except OSError:
        return b""
    return done.stdout if done.code == 0 else b""


def _base_path_roots(root: Path, base: str) -> tuple[str, ...]:
    """`[visibility] path_roots` as of `base`, the roots a base import name resolved against."""
    raw = _git_bytes(root, "show", f"{base}:harness/harness.toml")
    if not raw:
        return ()
    try:
        table = tomllib.loads(raw.decode("utf-8")).get("visibility", {})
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
