"""The ratchet on a primitive: one raw runner per site, and only fewer of them.

ADR 0189 measured the cost of a primitive with no owner: on 13 Dec, `scripts/` carried 63 raw
`subprocess.run` calls in 25 files, each with its own opinion about timeouts, environment and exit
codes. Stage 1 put the primitive in one file (`harness/core/proc.py`) and repointed the files no
other lane held tonight; this test keeps the next three-lane night from refilling the hole.

The allowlist is the remaining debt, one entry per file with the reason it is not repointed yet.
Two numbers pin it -- the files and the sites -- so a lane cannot add a call *and* an allowlist
entry: it has to delete one first. Growing either number is the review question, asked as a red
test rather than as a paragraph in a report.

Counting is by syntax, not by text: a docstring that mentions `subprocess.run` is prose, and a
future `subprocess.run` reached through a different spelling (`from subprocess import run`) is a
fresh opinion this gate cannot see -- said here rather than implied.

The class, not the method: until 14 Dec this counted `.run` calls only, so a green gate said "0
raw runners under scripts/" while `git grep -n 'subprocess[.]Popen' -- scripts/` found ten sites it
could not see. It now counts every `Call` on the `subprocess` name -- `Popen`, `check_output`, a
method nobody has written yet -- and eight of those ten are named below. Two are not, and the gap
is this counter's own blind spot: `scripts/tests/test_verify_shard.py:149` and
`scripts/tests/test_verify_tally.py:51` spell `subprocess.Popen` **inside an f-string**, as the
source of a fixture they generate. A fixture that *writes* a Popen is not a raw spawner -- it is
the text this gate is made of -- so it is recorded here by line and deliberately not counted.
"""

from __future__ import annotations

import ast
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / "scripts"
CORE = REPO / "harness" / "core"

#: Why an entry is still here, one reason per file, each true of every site in that file.
_LANE = "another lane owns this file tonight (the brief excludes it); repoint after it lands"
_PLAIN = "a plain call proc.run already covers; outside the five files stage 1 repointed"
_STREAM = "streams the child with check=True and no capture; proc.run captures and never raises"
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
_UNMERGED = "converted on lane/raw-runner, unmerged here -- delete this entry when that lands"

#: path -> (sites today, why it is not repointed). Both numbers may only go down.
GRANDFATHERED: dict[str, tuple[int, str]] = {
    "scripts/check_sizes.py": (3, _LANE),
    "scripts/claim_kit.py": (1, _UNMERGED),
    "scripts/edition_reel/grab_watching.py": (1, _PLAIN),
    "scripts/edition_reel/loop.py": (1, _PLAIN),
    "scripts/edition_reel/reel.py": (4, _STREAM),
    "scripts/edition_reel/tests/test_page_shots.py": (2, _TREE),
    "scripts/edition_reel/verdict_draft.py": (1, _PLAIN),
    "scripts/evidence.py": (1, _UNMERGED),
    "scripts/morning_review/build.py": (2, _CHECKED),
    "scripts/mutation_check.py": (6, "owns its apply/restore/hash trio; moves with core/restore"),
    "scripts/nightly_export.py": (2, _PLAIN),
    "scripts/ops.py": (1, _TREE),
    "scripts/page_png.py": (2, _PLAIN),
    "scripts/run_drills.py": (3, _MIXED),
    "scripts/sabotage.py": (1, _SHELL),
    "scripts/seam_impact.py": (1, _PLAIN),
    "scripts/setup.py": (3, _STREAM),
    "scripts/showcase_png.py": (1, _PLAIN),
    "scripts/static_delta.py": (3, _LANE),
    "scripts/tests/test_check_sizes.py": (1, _TEST),
    "scripts/tests/test_flake_hunt.py": (1, _TEST),
    "scripts/tests/test_page_pictures.py": (1, _TEST),
    "scripts/tests/test_reap.py": (1, _TEST),
    "scripts/tests/test_reel_warm.py": (1, _TEST),
    "scripts/tests/test_sabotage.py": (1, _TEST),
    "scripts/tests_cmd.py": (1, _LIVE),
    "scripts/verify_shard.py": (1, _TREE),
    "scripts/verify_tally.py": (1, _TREE),
}


def raw_spawns(path: Path) -> int:
    """How many children this file starts through `subprocess` directly; a docstring is not a call.

    Any method of the module, not `.run`: until this lane the counter asked for `.run` alone and
    `git grep -n 'subprocess[.]Popen' -- scripts/` was ten real sites it could not see -- a green
    gate over a hole, which is worse than a red one. A method this file has never heard of
    (`check_output`, `call`) is the same class, so the test is "an attribute of `subprocess`"
    rather than a list nobody maintains.
    """
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return sum(
        1
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "subprocess"
    )


def counted() -> dict[str, int]:
    """The sites this tree actually has, per file, relative to the repository root."""
    found: dict[str, int] = {}
    for path in sorted(SCRIPTS.rglob("*.py")):
        sites = raw_spawns(path)
        if sites:
            found[path.relative_to(REPO).as_posix()] = sites
    return found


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
        f"{gone} no longer spawns a child: delete its GRANDFATHERED entry (one per file) and "
        "lower the two pins below by that file, and its sites"
    )
    assert len(GRANDFATHERED) == 28, (
        f"the allowlist holds {len(GRANDFATHERED)} files and may only shrink; lower this number "
        "when an entry goes"
    )
    sites = sum(sites for sites, _why in GRANDFATHERED.values())
    assert sites == 48, (
        f"the allowlist holds {sites} sites and may only shrink; a deleted site lowers this "
        "number with the entry it lived in"
    )


def test_the_counter_sees_every_subprocess_method(tmp_path: Path) -> None:
    """`Popen` is a raw spawner too -- the hole this gate had is pinned here, not only in prose.

    Without this, the rule could narrow back to `.run` and every `Popen` in the table would be
    invisible again while the tree stayed green. The third case is why this walks the tree
    instead of grepping it: a mention in a docstring is not a call.
    """
    sources = {
        "popen.py": "import subprocess\nsubprocess.Popen(['ls'])\n",
        "run.py": "import subprocess\nsubprocess.run(['ls'])\n",
        "prose.py": '\"\"\"We used subprocess.run(["ls"]) once.\"\"\"\n',
    }
    for name, source in sources.items():
        (tmp_path / name).write_text(source, encoding="utf-8")

    counts = {name: raw_spawns(tmp_path / name) for name in sources}

    assert counts == {"popen.py": 1, "run.py": 1, "prose.py": 0}


def _bound_twice(path: Path) -> dict[str, list[int]]:
    """Every name this module binds more than once at top level, with the lines that bind it.

    Top level only: a name bound in an `if`/`else` or `try`/`except` branch is a deliberate
    two-armed pattern, and this is about a block that was pasted twice, not control flow.
    """
    lines: dict[str, list[int]] = {}
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign):
            names = [target.id for target in node.targets if isinstance(target, ast.Name)]
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names = [node.target.id]
        else:
            continue
        for name in names:
            lines.setdefault(name, []).append(node.lineno)
    return {name: where for name, where in lines.items() if len(where) > 1}


def test_no_module_level_name_is_defined_twice_in_harness_core() -> None:
    """One fact, one definition: `ran.py` carried `TIMEOUT` and `MISSING` twice, docstrings too.

    Python allows it, the second silently wins, and nothing reds -- not ruff, not the type checker,
    not a reader skimming for the name. When it is a sentinel that a caller compares against, the
    two definitions are a promise with two owners and no way to tell which one is live.
    """
    twice = {p.name: dup for p in sorted(CORE.glob("*.py")) if (dup := _bound_twice(p))}

    assert not twice, f"a name is defined twice in harness/core/: {twice}"
