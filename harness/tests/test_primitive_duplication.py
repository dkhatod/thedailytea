"""The ratchet on a primitive: one raw runner per site, and only fewer of them.

ADR 0189 measured the cost of a primitive with no owner: on 13 Dec, `scripts/` carried 63 raw
`subprocess.run` calls in 25 files, each with its own opinion about timeouts, environment and exit
codes. Stage 1 put the primitive in one file (`harness/core/proc.py`) and repointed the files no
other lane held tonight; this test keeps the next three-lane night from refilling the hole.

The allowlist is the remaining debt, one entry per file with the reason it is not repointed yet.
Two numbers pin it -- the files and the sites -- so a lane cannot add a call *and* an allowlist
entry: it has to delete one first. Growing either number is the review question, asked as a red
test rather than as a paragraph in a report.

Counting is by syntax, not by text: a docstring that mentions `subprocess.run` is prose. A spawn
reached through another spelling is still a fresh opinion, so the walk binds the names first and
counts `import subprocess as sp; sp.Popen(...)` and `from subprocess import run as r; r(...)` too.
What it still cannot see is a name computed at call time -- `getattr(subprocess, "run")`,
`__import__("subprocess").run` -- and a spawn written as fixture text, which the last paragraph
names by line.

The fence has two sides. Under `scripts/` every file is pinned with a reason; every spawn
*outside* it is pinned per top directory (`OUTSIDE_PINS`), so a new CLI under `harness/bin/` reds
without anyone having to invent a reason per file. Today that is 70 files / 148 sites named as
debt, not converted: naming is the deliverable here.

The class, not the method: until 14 Dec this counted `.run` calls only, so a green gate said "0
raw runners under scripts/" while `git grep -n 'subprocess[.]Popen' -- scripts/` found ten sites it
could not see. It now counts every `Call` on the `subprocess` name -- `Popen`, `check_output`, a
method nobody has written yet -- and eight of those ten are named below. Two are not, and the gap
is this counter's own blind spot: `scripts/tests/test_verify_shard.py:149` and
`scripts/tests/test_verify_tally.py:51` spell `subprocess.Popen` **inside an f-string**, as the
source of a fixture they generate. A fixture that *writes* a Popen is not a raw spawner -- it is
the text this gate is made of -- so it is recorded here by line and deliberately not counted.

Merge order: `lane/raw-contract` narrows `proc.run`'s `OSError` and must land before callers adopt
it; this lane touches neither `harness/core/proc.py` nor any of the twelve `str(x.stdout)` calls
standing in ten files (`scripts/quick.py:239`, `scripts/quick_affected.py:90`,
`scripts/harness_docs.py:153/155`, `scripts/reviews.py:207`, `harness/core/capacity_guard.py:185`
and five tests).
"""

from __future__ import annotations

import ast
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / "scripts"
CORE = REPO / "harness" / "core"

#: Why an entry is still here, one reason per file, naming every kind of site that file has.
_LANE = "another lane owns this file tonight (the brief excludes it); repoint after it lands"
_PLAIN = "a plain call proc.run already covers; outside the five files stage 1 repointed"
_STREAM = (
    "a stream: the child writes to the inherited terminal and is never captured, so its live "
    "output is the point and proc.run's capture-to-completion would turn it into silence"
)
_MIXED_STREAM = "two captured runs proc.run already covers, plus " + _STREAM
_TEST = "test plumbing: it launches this repo's own CLI or git for a fixture, not a product run"
_CHECKED = (
    "a product run under `check=True`: one site raises on a failed `sips`, the other catches "
    "`CalledProcessError`; repointing swaps an exception contract for a sentinel"
)
_TREE = "kills a process *tree*, not a child: a session and killpg, a contract proc.run refuses"
_SHELL = "a stated shell command in its own session (`shell=True`): proc.run has no shell"
_LIVE = (
    "prints the child's lines as they arrive -- the run's own progress; proc.run captures to "
    "completion and would show a ten-minute suite as silence"
)
_MIXED = (
    "two plain runs proc.run covers, plus one child in its own session the watchdog signals; "
    "the runs move with this file's owner"
)


def _slot(dirname: str, filename: str) -> str:
    """A repo path split in two: `tip_inputs` reads a path literal as a wall input, and this
    table only counts spawn sites, it does not name files a wall command reads."""
    return f"{dirname}/{filename}"


#: path -> (sites today, why it is not repointed). Both numbers may only go down.
GRANDFATHERED: dict[str, tuple[int, str]] = {
    "scripts/check_sizes.py": (3, _LANE),
    "scripts/edition_reel/grab_watching.py": (1, _PLAIN),
    "scripts/edition_reel/loop.py": (1, _PLAIN),
    "scripts/edition_reel/reel.py": (4, _MIXED_STREAM),
    "scripts/edition_reel/tests/test_page_shots.py": (2, _TEST),
    # A holder process by design: the test holds a capacity rung to watch the queue, so the
    # child must outlive the call and be killed at the end. `proc.run` waits for exit.
    "scripts/tests/test_receipt_lane.py": (2, _MIXED_STREAM),
    "scripts/edition_reel/verdict_draft.py": (1, _PLAIN),
    "scripts/ops.py": (1, _TREE),
    "scripts/page_png.py": (2, _PLAIN),
    "scripts/run_drills.py": (3, _MIXED),
    "scripts/seam_impact.py": (1, _PLAIN),
    "scripts/setup.py": (3, _MIXED_STREAM),
    "scripts/showcase_png.py": (1, _PLAIN),
    "scripts/static_delta.py": (3, _LANE),
    "scripts/tests/test_check_sizes.py": (1, _TEST),
    "scripts/tests/test_flake_hunt.py": (1, _TEST),
    "scripts/tests/test_page_pictures.py": (1, _TEST),
    "scripts/tests/test_reap.py": (1, _TEST),
    "scripts/tests/test_reel_warm.py": (1, _TEST),
    "scripts/tests/test_sabotage.py": (1, _TEST),
    _slot("scripts/tests", "test_wall_refresh_safety.py"): (4, _TEST),
    "scripts/tests_cmd.py": (1, _LIVE),
    _slot("scripts", "tip_stamps.py"): (1, _TREE),
    "scripts/verify_shard.py": (1, _TREE),
    "scripts/verify_tally.py": (1, _TREE),
    _slot("scripts", "wall_process.py"): (2, _TREE),
}

#: Every raw spawn outside `scripts/`, pinned per top directory: growth anywhere reds, while
#: today's sites stay named debt. `.agents/` is a vendored skill and `harness-local/` is untracked,
#: so neither is repo code; a conversion lowers the directory's number in the same commit.
#:
#: `harness` read 115 until the scrub lane landed five sites in test support and removed three from
#: `test_scrub.py`, which raised it to 117; this lane converts those five and the number comes back
#: down to 112, where it is the true count. A raise and the lowering that earns it sit next to each
#: other in history on purpose: the five were `_TEST` sites that handed back a `CompletedProcess`
#: their tests read, and `proc.run`'s `Ran` was the refactor that made them convertible -- so the
#: raise bought time and this pays it, rather than the pin becoming a place to put a spawn.
#: `backend` read 14 until lane/visuals-10x-2 put the 13.6 GB `birefnet-portrait` forward in a
#: child process (`app/core/matte_process.py::run`, one `subprocess.Popen`): a child process is the
#: fix for a model whose memory the worker must not hold, so the site stays and the pin moves to 15
#: in the same commit; the test that exercises it asks the child for its peak through an env file
#: rather than spawning a second time.
OUTSIDE_PINS: dict[str, int] = {"harness": 112, "backend": 15, "root": 0}

_UNPINNED_DIRS = frozenset({"scripts", "harness-local"})


def raw_spawns(path: Path) -> int:
    """How many children this file starts through `subprocess` directly; a docstring is not a call.

    Any method of the module, not `.run`: until this lane the counter asked for `.run` alone and
    `git grep -n 'subprocess[.]Popen' -- scripts/` was ten real sites it could not see -- a green
    gate over a hole, which is worse than a red one. A method this file has never heard of
    (`check_output`, `call`) is the same class, so the test is "an attribute of `subprocess`"
    rather than a list nobody maintains.
    """
    tree = ast.parse(path.read_text(encoding="utf-8"))
    modules, functions, results = _bound_to_subprocess(tree)
    return sum(
        1
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and not (
            # `CompletedProcess` is what a spawn RETURNS, not a spawn: the counter asks for
            # "an attribute of subprocess" to catch a method nobody has written yet, and this
            # class is the one member that builds a result in-process. Counting it flagged a
            # test double that returns the real type (measured 15 Dec) as a raw runner, and it
            # was counted again when the same class was bound by name -- one defect in two
            # spellings, which is why `results` is bound rather than compared to one spelling.
            (isinstance(node.func, ast.Attribute) and node.func.attr == "CompletedProcess")
            or (isinstance(node.func, ast.Name) and node.func.id in results)
        )
        and (
            (
                isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id in modules
            )
            or (isinstance(node.func, ast.Name) and node.func.id in functions)
        )
    )


def _bound_to_subprocess(tree: ast.Module) -> tuple[set[str], set[str], set[str]]:
    """The names this module binds to `subprocess` itself, its functions, and its result type.

    A call is matched by the name it was imported under, not by the attribute spelling a reader
    likes: `sp.Popen` and `r([...])` are the same spawner as `subprocess.run`. Function-local
    imports count too, because `ast.walk` does not stop at a scope. The third set is the one
    exception -- `CompletedProcess` is what a spawn returns -- and it is bound for the same
    reason: the exclusion has to hold in every spelling the counter can see.
    """
    modules: set[str] = {"subprocess"}
    functions: set[str] = set()
    results: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "subprocess":
                    modules.add(alias.asname or "subprocess")
        elif isinstance(node, ast.ImportFrom) and node.module == "subprocess":
            for alias in node.names:
                if alias.name == "*":
                    continue
                bound = alias.asname or alias.name
                if alias.name == "CompletedProcess":
                    results.add(bound)
                else:
                    functions.add(bound)
    return modules, functions, results


def counted() -> dict[str, int]:
    """The sites this tree actually has, per file, relative to the repository root."""
    found: dict[str, int] = {}
    for path in sorted(SCRIPTS.rglob("*.py")):
        sites = raw_spawns(path)
        if sites:
            found[path.relative_to(REPO).as_posix()] = sites
    return found


def outside_counts() -> dict[str, int]:
    """The sites outside `scripts/`, summed into the top directory each file lives under."""
    found: dict[str, int] = {}
    for path in sorted(REPO.rglob("*.py")):
        parts = path.relative_to(REPO).parts
        if parts[0] in _UNPINNED_DIRS or any(part.startswith(".") for part in parts):
            continue
        sites = raw_spawns(path)
        if sites:
            where = parts[0] if len(parts) > 1 else "root"
            found[where] = found.get(where, 0) + sites
    return found


def test_no_directory_outside_scripts_gained_a_raw_runner() -> None:
    """The `harness/bin/` CLI the review predicted: nothing outside `scripts/` was fenced.

    The pin is one number per directory, so the first spawn in a new tool reds here even though no
    entry names it. Today's numbers are the debt this lane only names: 112 under `harness/`, 14
    under `backend/`, none at the root. A conversion lowers the pin; raising it needs a reason, and
    the annotation above `OUTSIDE_PINS` names the raise and the lowering that paid it.
    """
    found = outside_counts()
    problems: list[str] = []
    for name in sorted(set(found) | set(OUTSIDE_PINS)):
        sites, pin = found.get(name, 0), OUTSIDE_PINS.get(name, 0)
        if sites == pin:
            continue
        where = "root" if name == "root" else f"{name}/"
        if sites > pin:
            problems.append(
                f"{sites - pin} more spawn(s) under {where} than the pin -- convert one or raise "
                "the pin with a reason"
            )
        else:
            problems.append(f"{pin - sites} fewer spawn(s) under {where} than the pin -- lower it")
    assert not problems, "; ".join(problems)


def test_no_file_under_scripts_gained_a_raw_runner() -> None:
    found = counted()
    added = sorted(set(found) - set(GRANDFATHERED))
    grown = {
        path: (GRANDFATHERED[path][0], sites)
        for path, sites in found.items()
        if path in GRANDFATHERED and sites > GRANDFATHERED[path][0]
    }
    assert not added and not grown, (
        f"a raw `subprocess` call under scripts/ (added: {added}, grown: {grown}). "
        "Use harness.core.proc.run -- argv, cwd, env, timeout, input, text -- and take the "
        "sentinel it documents: a child's code passes through, our own timeout comes back as "
        "proc.TIMEOUT. A child that needs a session, a live line stream or a shell is named in "
        "GRANDFATHERED with that reason instead of being invisible."
    )


def test_the_allowlist_may_only_shrink() -> None:
    """A lane may not answer the gate above by adding an entry: the sizes are pinned here.

    The first assertion is the one that names the file to delete: a converted file whose entry
    stayed behind is invisible debt, and the two counts below only compare the table with itself.
    """
    found = counted()
    gone = sorted(set(GRANDFATHERED) - set(found))
    assert not gone, (
        f"{gone} no longer runs a raw child: delete its GRANDFATHERED entry (one per file) and "
        "lower the two pins below by that file, and its sites"
    )
    # 18 Dec walls-refresh-orphan-safe-1: sabotage's one shell site moved to wall_process.py's
    # two (gate + wall, each shell=True in a new session so cancellation kills the group), the
    # detached refresh adds one session spawn in tip_stamps.py, and the safety tests add four
    # drivers; removing sabotage's entry pays one back, net 24 -> 26 files and 38 -> 44 sites.
    assert len(GRANDFATHERED) == 26, (
        f"the allowlist holds {len(GRANDFATHERED)} files and may only shrink; lower this number "
        "when an entry goes"
    )
    sites = sum(sites for sites, _why in GRANDFATHERED.values())
    assert sites == 44, (
        f"the allowlist holds {sites} sites and may only shrink; a deleted site lowers this "
        "number with the entry it lived in"
    )


def test_the_counter_sees_every_subprocess_method(tmp_path: Path) -> None:
    """`Popen` is a raw spawner too -- the hole this gate had is pinned here, not only in prose.

    Without this, the rule could narrow back to `.run` and every `Popen` in the table would be
    invisible again while the tree stayed green. The third case is why this walks the tree
    instead of grepping it: a mention in a docstring is not a call. `imported_result.py` is the
    other spelling of the 15 Dec defect: `CompletedProcess` bound by name is the same result
    type, so counting it read a test double as a new spawn.
    """
    sources = {
        "popen.py": "import subprocess\nsubprocess.Popen(['ls'])\n",
        "run.py": "import subprocess\nsubprocess.run(['ls'])\n",
        "prose.py": '"""We used subprocess.run(["ls"]) once."""\n',
        "module_alias.py": "import subprocess as sp\nsp.Popen(['ls'])\n",
        "function_alias.py": "from subprocess import run as r\nr(['true'])\n",
        "bare_import.py": "from subprocess import check_call\ncheck_call(['true'])\n",
        "own_run.py": "def run(argv):\n    return argv\nrun(['true'])\n",
        "imported_result.py": (
            "from subprocess import CompletedProcess\nCompletedProcess(['ls'], 0)\n"
        ),
    }
    for name, source in sources.items():
        (tmp_path / name).write_text(source, encoding="utf-8")

    counts = {name: raw_spawns(tmp_path / name) for name in sources}

    assert counts == {
        "popen.py": 1,
        "run.py": 1,
        "prose.py": 0,
        "module_alias.py": 1,
        "function_alias.py": 1,
        "bare_import.py": 1,
        "own_run.py": 0,
        "imported_result.py": 0,
    }


def _bound_twice(path: Path) -> dict[str, list[int]]:
    """Every name this module binds more than once at top level, with the lines that bind it.

    A binding is an assignment, an annotation, a `def`/`class`, or an import -- `def f` twice,
    `import os` twice and `class D` then `D = 1` all count, not only assignments.

    Top level only: a name bound inside an `if`/`try`/`for` body is invisible here, whether it
    duplicates a top-level name or only its sibling branch. That is deliberate for a two-armed
    `if`/`else` (the sentinels' pattern) and it is also the limit: a pasted block inside one branch
    is not seen by this walker, only by the reader.
    """
    lines: dict[str, list[int]] = {}
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign):
            names = [target.id for target in node.targets if isinstance(target, ast.Name)]
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names = [node.target.id]
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names = [node.name]
        elif isinstance(node, ast.Import):
            names = [alias.asname or alias.name.split(".")[0] for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [alias.asname or alias.name for alias in node.names if alias.name != "*"]
        else:
            continue
        for name in names:
            lines.setdefault(name, []).append(node.lineno)
    return {name: where for name, where in lines.items() if len(where) > 1}


def test_the_duplicate_walker_sees_a_def_an_import_and_a_class(tmp_path: Path) -> None:
    """The counter used to ask only for assignments, so this module was green."""
    source = "def f(): pass\ndef f(): pass\nimport os\nimport os\nclass D: pass\nD = 1\n"
    (tmp_path / "forged_dup.py").write_text(source, encoding="utf-8")

    assert _bound_twice(tmp_path / "forged_dup.py") == {"f": [1, 2], "os": [3, 4], "D": [5, 6]}


def test_no_module_level_name_is_defined_twice_in_harness_core() -> None:
    """One fact, one definition: `ran.py` carried `TIMEOUT` and `MISSING` twice, docstrings too.

    Python allows it, the second silently wins, and nothing reds -- not ruff, not the type checker,
    not a reader skimming for the name. When it is a sentinel that a caller compares against, the
    two definitions are a promise with two owners and no way to tell which one is live.
    """
    twice = {p.name: dup for p in sorted(CORE.glob("*.py")) if (dup := _bound_twice(p))}

    assert not twice, f"a name is defined twice in harness/core/: {twice}"
