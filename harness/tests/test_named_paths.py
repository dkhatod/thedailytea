"""A path is not an import: `pyrefly` sees `import x`, and nothing saw `"scripts/x.py"`.

Split out of `test_selftest.py` when the scope statements took that file past its 700-line budget.
The two questions are different owners anyway: that file asks whether the *manifest* still matches
the tree, this one asks whether a **path a source file names** is a file on the tree. Nothing here
imports the gate — it reads the checkout and judges it, which is why it runs as its own red.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
#: An argv element naming a script on this tree. Anchored: a sentence that *mentions* a retired
#: script is a citation, and a citation of a deleted file is what the docs are supposed to keep.
ARGV_SCRIPT = re.compile(r"^scripts/[A-Za-z0-9_./-]+\.py$")

#: The four trees this repository runs, and the tracked evidence tree beside them. A path here is a
#: claim about this checkout. `evidence/` is in, and it is where this rule was learned: the deletion
#: that motivated the sweep left most of its stale instructions there (`PROPOSAL.md`,
#: `session/UTILIZATION.md`), not in `docs/`.
TREES = ("scripts", "harness", "backend", "plugins", "evidence")


def _dangling_argv_scripts(root: Path = ROOT) -> tuple[str, ...]:
    """Every `scripts/x.py` passed as an argv element in source, whose file is not on the tree.

    The review's proof (2026-12-15): `import fit_showcase` reds `pyrefly`, but
    `subprocess.run(["uv", "run", "python", "scripts/fit_showcase.py"])` was green in every gate.
    The subject is a list of string literals — how a child process is spelled (`subprocess.run`, an
    `ARGV`/`RUNNER` constant, a fixture) — because that is a claim the tree can execute. A path
    named inside one prose string is a citation of history, and a history that names what it
    deleted is correct (`scripts/explain_targets.py` says "the deleted scripts/gen_utilization.py").

    **This is the whole scope, and its size.** In scope today: **8 references in 5 files, 0
    dangling**, re-counted by `_argv_script_references`. The command, which prints that 8:

        python3 -c "import sys; sys.path.insert(0, 'harness/tests'); import
        test_named_paths as t; print(len(t._argv_script_references()))"

    The lane that added this gate claimed **19** and the review's brief repeated it; the number is
    not reproducible from the code. A count nobody can re-derive is the defect this sweep exists to
    name, so the docstring states the one the walk produces, with the command above to check it.

    **`tests/` is out of scope and it is load-bearing.** `scripts/tests/` and `harness/tests/` build
    throwaway trees under `tmp_path`, so their argv names files that are supposed never to exist
    here. Measured with the same walk and `tests` not filtered out: **64 references, 21 of them a
    path that is not on this tree** (36 occurrences, `scripts/a.py` alone six times) — all of them
    correct, all of them a fixture's input. The exclusion is the only reason this gate is green,
    not a hiding place.

    **`docs/` is out of scope, and it is not where the damage was.** The blind review of
    2026-12-15 argued for widening here because "eight of this deletion's ten stale references
    lived in `docs/`". Counted at the tip: **two of the ten deleted names appear anywhere under
    `docs/`, and neither is a reference to the deletion** (`overlays` in ADR-0027 and
    `mutation_check` in ADR-0189 are the English word and an unrelated ADR). The stale
    instructions lived in `evidence/` (`tier/PROPOSAL.md` six rows, `session/UTILIZATION.md`),
    `scripts/` and `frontend/src/lib/server/fixtures.ts` — which is why `evidence/` is in `TREES`
    above and why that count of eight was the wrong reason for the right suspicion.

    **`docs` is not simply missing from `TREES`; adding it would be a lie.** The walk parses
    `*.py`, so a `docs` entry would read as coverage and find nothing, which is worse than a stated
    gap. The same limit applies to the `evidence/` tree that *is* in `TREES`: this covers its
    Python, not `tier/PROPOSAL.md` or `session/UTILIZATION.md` — the two pages the last deletion
    actually rotted. A `.md` scanner is a different owner's build, not this list's next element.

    What is left in `docs/` is prose, and prose is not argv: a page that *retracts* a deleted
    script ("`scripts/gen_utilization.py` was deleted by `lane/inventory`") and a page that
    *instructs* one read identically to a scan, and 20 `scripts/*.py` paths named in `docs/` are
    not files today. The owner of that question is `scripts/check_doc_citations.py` (in `make
    verify-docs`), which checks a docs citation in the durable form `path.py::symbol` or
    `path.py:12`, and `Makefile::target` for a recipe — a bare path in prose is deliberately not
    a citation there either. So docs prose is judged by review, not by this test: say it out loud
    rather than let a reader infer it from an enumeration of runtime directories (`.venv`,
    `frontend/node_modules`, `harness-local/*/evidence`) that used to stand in for the scope.

    **One indirection further out is also out of scope.** A recipe runs `scripts/a.py`, which
    `subprocess`es `scripts/b.py` where `b` has no manifest row, is green in both directions of
    `_script_gaps` — a second-order join this gate does not make. It should not: the manifest's
    unit is *a command the tree offers*, and `b` is `a`'s private child, judged by `a`'s own tests.
    Measured today: one such pair on the whole tree (`scripts/tests_cmd.py` →
    `scripts/pytest_counts.py`), both real files, so the existence direction of that join is
    already covered here and the registry direction would be a row for a file no person types.
    """
    return tuple(
        f"{where}:{line} {value}"
        for where, line, value in _argv_script_references(root)
        if not (root / value).is_file()
    )


def _argv_script_references(root: Path = ROOT) -> tuple[tuple[str, int, str], ...]:
    """Every `scripts/x.py` in an all-literal argv list in scope, as `(file, line, path)`.

    The walk and the scope, one owner: `_dangling_argv_scripts` filters it, and a reader who wants
    to know how big the gate is asks this instead of trusting a sentence in a commit message.
    """
    found: list[tuple[str, int, str]] = []
    for tree_root in TREES:
        for path in sorted((root / tree_root).rglob("*.py")) if (root / tree_root).is_dir() else ():
            parts = path.relative_to(root).parts
            if "tests" in parts or "node_modules" in parts or "__pycache__" in parts:
                continue
            try:
                tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if not isinstance(node, ast.List | ast.Tuple) or not node.elts:
                    continue
                literals = [e.value for e in node.elts if isinstance(e, ast.Constant)]
                if len(literals) != len(node.elts):
                    continue
                for value, element in zip(literals, node.elts, strict=True):
                    if isinstance(value, str) and ARGV_SCRIPT.match(value):
                        found.append((path.relative_to(root).as_posix(), element.lineno, value))
    return tuple(found)


def test_every_script_a_source_file_runs_by_path_is_a_file_on_this_tree() -> None:
    """The direction `test_every_entry_point_...` cannot see: a named path, not an import."""
    dangling = _dangling_argv_scripts()
    assert dangling == (), (
        f"source names scripts as argv and no such file is here: {dangling} — an import reds"
        f" pyrefly, a path in a string was green in every gate"
    )


def test_a_forged_subprocess_naming_a_missing_script_is_named_by_file_and_line(
    tmp_path: Path,
) -> None:
    """The review's own probe, as a red: the file that would have lied, and the path it named."""
    root = tmp_path / "tree"
    (root / "scripts").mkdir(parents=True)
    (root / "scripts" / "_lie_probe.py").write_text(
        'import subprocess\n\nsubprocess.run(["uv", "run", "python", "scripts/fit_showcase.py"],'
        " check=True)\n",
        encoding="utf-8",
    )
    assert _dangling_argv_scripts(root) == ("scripts/_lie_probe.py:3 scripts/fit_showcase.py",)
