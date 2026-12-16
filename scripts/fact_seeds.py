"""The premises a brief is allowed to state, and where the tree keeps its answer.

This is the **data** half of `make facts`, split out for the same reason `scripts/explain_gates.py`
is split from `scripts/explain.py`: the seed table is the one part a person edits, and a mechanism
file that also carried 200 lines of provenance stopped fitting its budget. Nothing here measures
anything -- `scripts/facts.py` runs these probes, decides what is written, and owns the readers.

Three provenance rules, because a generated index is only as honest as its seeds:

- **`CITED` is the study's own column**, verbatim from `evidence/study/lanes.jsonl` classes
  `path_absent` and `already_exists`. That is why it reads like archaeology: these are the exact
  paths a brief named and a lane then had to discover were not there (22 of 44 mechanical
  premises).
- **a seed carries a belief, never a conclusion.** `expect` is what the seed thinks; the tree
  decides, and a contradicted seed is a finding printed by the caller rather than a row that flips
  quietly. A file added to `CITED` therefore cannot make a row that disagrees with the tree.
- **a count's number is never typed.** `probe` counts, the caller bakes the result into `verify`,
  and `--check` compares. A row whose number was written by hand is the `count_stale` class
  (13 of 44) wearing a green checkmark.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Seed:
    """One premise a brief is likely to state, and the tree's own answer to it.

    `expect` is what the seed *believes*; the tree decides. A path seed whose expectation the
    tree contradicts is a finding, never a silently-flipped row -- flipping it would make this
    file agree with itself and disagree with reality, which is the trade it exists to refuse.
    """

    id: str
    kind: str  # path | count | target | env
    source: str  # the owner of the fact: path:line
    #: path: "present"|"absent"; count: the integer the probe counted; target: same as path.
    expect: str
    #: The command that measures it, run at generation time with the repository as cwd.
    probe: str
    #: The sentence a brief may paste; `{n}` is filled from the measurement.
    claim: str
    verify: str  # the command `--check` re-runs; must encode the measured value


def _path_facts(expect: str) -> tuple[Seed, ...]:
    """The paths the study's 30 lanes actually cited, each answered by the tree.

    Taken verbatim from the `cited` column of the premise rows (`evidence/study/lanes.jsonl`,
    classes `path_absent` and `already_exists`), which is why the list looks like a lane's
    archaeology rather than a tidy inventory: these are the exact files a brief named and a lane
    then had to discover were not there.
    """
    return tuple(
        Seed(
            id="path-" + _slug(cited),
            kind="path",
            # The owner of an existence fact is the filesystem, so the row names the path itself;
            # `evidence/study/lanes.jsonl` is where the *premise* came from, a different question.
            source=cited,
            expect=expect,
            probe=f"test -e {cited}" if expect == "present" else f"test ! -e {cited}",
            claim=(
                f"`{cited}` exists on this tree"
                if expect == "present"
                else f"`{cited}` does not exist on this tree; do not name it in a brief"
            ),
            verify=f"test -e {cited}" if expect == "present" else f"test ! -e {cited}",
        )
        for cited in _cited(expect)
    )


def _slug(cited: str) -> str:
    """A path as an id fragment: `evidence/a,b` -> `evidence-ab`."""
    for mark in ("*", "{", "}", ","):
        cited = cited.replace(mark, "" if mark != "*" else "star")
    return cited.strip("/").replace("/", "-").replace(".", "")


def _cited(expect: str) -> tuple[str, ...]:
    """The cited paths, split by what the tree says about them *today*.

    One list, filtered by existence, so adding a cited path to `CITED` cannot make a row that
    contradicts the tree: it moves between the two halves or it fails loudly in `_finding`.
    """
    return tuple(p for p in CITED if (ROOT / p).exists() == (expect == "present"))


#: Every repo-relative path some lane's brief named and the study counted (`path_absent`,
#: `already_exists`). Directories are named as directories; the check uses `test -e` for both.
CITED: tuple[str, ...] = (
    "scripts/memguard.sh",
    "scripts/claim_kit.py",
    "scripts/lanes_ledger.py",
    "scripts/lanes.py",
    "harness/bin/tdt_test_visibility/lake.py",
    "harness/bin/tdt_test_visibility/home.py",
    "harness/bin/tdt_test_visibility/common.py",
    "harness/bin/tdt_test_visibility/lake_receipts.py",
    "harness/quarantine.toml",
    "harness/session",
    "harness/scorecard",
    "harness/tests/test_visibility_receipts.py",
    "claims.jsonl",
    "harness/reds",
    "harness/session-report",
    "backend/app/core/settings.py",
    "evidence/ci-coverage",
    "evidence/suite-stratum",
    "evidence/scorecard",
    "evidence/lane-identity",
    "evidence/worklogs/lanes",
    "evidence/worklogs/lanes/tables-shape-b.md",
    "backend/app/plugins/blocks.py",
    "docs/harness/MANAGER.md",
)


def _count(cited: str) -> str:
    """The command that counts `cited`, so the number in a row is never typed by hand."""
    return {
        "docs/adr": "ls -d docs/adr/[0-9]* 2>/dev/null | wc -l | tr -d ' '",
        "scripts/verdict": "ls scripts/verdict*.py 2>/dev/null | wc -l | tr -d ' '",
        "scripts/tests": "grep -rhoE '^def test_[a-z0-9_]+' scripts/tests/*.py | wc -l | tr -d ' '",
        "Makefile targets": "grep -cE '^[a-z][a-z0-9_-]*:' Makefile",
        "docs/harness/HEAD.md commands": "grep -cE '^- .*\u2192 ' docs/harness/HEAD.md",
        "docs/harness/MANAGER.md": "wc -c < docs/harness/MANAGER.md | tr -d ' '",
        ".github/workflows/verify.yml": (
            "grep -cE '^  [a-z][a-z0-9_-]*:$' .github/workflows/verify.yml"
        ),
        "prune_runs": (
            "python3 -c \"import inspect,sys;sys.path.insert(0,'harness/bin');"
            "from tdt_test_visibility.common import prune_runs;"
            "print(inspect.signature(prune_runs).parameters['keep'].default)\""
        ),
    }[cited]


def count_facts() -> tuple[Seed, ...]:
    """Numbers a brief states, each measured by the command a reader can run instead.

    `{n}` is filled from `probe` at generation time, and the same number is baked into `verify`,
    so `--check` is a comparison rather than a re-telling. A count that moves is therefore red on
    the next `--check` with the row id named -- the `count_stale` class (13 of 44) closed at the
    only place it can be: the moment it stops being true.
    """
    rows = []
    for cited, claim, source in (
        (
            "docs/adr",
            "`docs/adr` holds {n} ADRs",
            "docs/adr/",
        ),
        (
            "scripts/verdict",
            (
                "`scripts/verdict*.py` is {n} files "
                "(the suite-row readers a brief twice assumed absent)"
            ),
            "scripts/verdict_lake.py",
        ),
        (
            "scripts/tests",
            (
                "`scripts/tests` defines {n} test functions; pytest collection is a different "
                "number, and a brief quoting one for the other is how `count_stale` happens"
            ),
            "scripts/tests/",
        ),
        (
            "Makefile targets",
            "the Makefile declares {n} targets; `make explain` is the census of them",
            "Makefile",
        ),
        (
            "docs/harness/HEAD.md commands",
            "`docs/harness/HEAD.md` lists {n} runnable commands before a lane's first grep",
            "docs/harness/HEAD.md",
        ),
        (
            "docs/harness/MANAGER.md",
            (
                "`docs/harness/MANAGER.md` is {n} bytes: a page, not the three-line "
                "pointer a brief called the briefs"
            ),
            "docs/harness/MANAGER.md",
        ),
        (
            ".github/workflows/verify.yml",
            (
                "`.github/workflows/verify.yml` declares {n} jobs; `make explain`'s `when:` "
                "line says which gate each runs, and no prose joins the two"
            ),
            ".github/workflows/verify.yml",
        ),
        (
            "prune_runs",
            (
                "a run dir survives {n} entries in the runs dir (`prune_runs` deletes the oldest "
                "first), so a missing `events.jsonl` is usually pruning, not a schema change"
            ),
            "harness/bin/tdt_test_visibility/common.py:48",
        ),
    ):
        probe = _count(cited)
        rows.append(
            Seed(
                id="count-"
                + cited.replace("/", "-").replace(" ", "-").replace(".", "").replace("_", ""),
                kind="count",
                source=source,
                expect=probe,
                probe=probe,
                claim=claim,
                verify=probe,
            )
        )
    return tuple(rows)


def target_facts() -> tuple[Seed, ...]:
    """`make` targets a brief named, present or absent, decided by the Makefile's own census.

    `target_absent` is 7 of the 44 mechanical premises and every one of them was a `make` command:
    a brief ordered `make evidence REL=`, `make scorecard`, `make worktrees`. Two landed and one
    never did, so both answers are facts -- the useful half is the negative one, because a lane
    that asks "does `make worktrees` exist" today gets no answer from `make help`.
    """
    absent_verify = (
        "python3 -c \"import sys;sys.path.insert(0,'scripts');"
        "import makefile_census as m;"
        "sys.exit(0 if 'worktrees' not in m.makefile_targets(open('Makefile').read()) else 1)\""
    )
    present = lambda name: (  # noqa: E731 - a one-expression factory reads better than a helper
        "python3 -c \"import sys;sys.path.insert(0,'scripts');"
        "import makefile_census as m;"
        f"sys.exit(0 if '{name}' in m.makefile_targets(open('Makefile').read()) else 1)\""
    )
    return (
        Seed(
            id="target-evidence",
            kind="target",
            source="Makefile",
            expect="present",
            probe=present("evidence"),
            claim=(
                "`make evidence REL=<path>` exists and is the spelling "
                "(not `PATH=`, which make swallows)"
            ),
            verify=present("evidence"),
        ),
        Seed(
            id="target-scorecard",
            kind="target",
            source="Makefile",
            expect="present",
            probe=present("scorecard"),
            claim="`make scorecard` exists; two lanes were told it did not",
            verify=present("scorecard"),
        ),
        Seed(
            id="target-worktrees",
            kind="target",
            source="Makefile",
            expect="absent",
            probe=absent_verify,
            claim=(
                "no `worktrees` target exists; the instrument for parallel lanes is "
                "`git worktree` + `make lanes`"
            ),
            verify=absent_verify,
        ),
        Seed(
            id="target-facts",
            kind="target",
            source="Makefile",
            expect="present",
            probe=present("facts"),
            claim="`make facts` regenerates this file and `make fact ID=<id>` prints one row",
            verify=present("facts"),
        ),
    )


def schema_facts() -> tuple[Seed, ...]:
    """The shape of a run dir -- the 199x question, answered by the tuple that declares it.

    Q1 in `docs/harness/CONTEXT-PLAN.md` sec 11 cost **54 267 B over 8 files** to answer, when
    `sed -n '73,80p' lake.py` answers it in 273 B. The brief that started it named
    `meta.json`; a run dir has `manifest.json` and `snapshot.json`, and the selection vocabulary
    is a module, not a key. This row is that answer in one line, verified against its owner.
    """
    verify = (
        "python3 -c \"import sys;sys.path.insert(0,'harness/bin');"
        "from tdt_test_visibility.lake import _SOURCE_FILES;"
        "from tdt_test_visibility import selector;s=set(_SOURCE_FILES);"
        "sys.exit(0 if {'manifest.json','summary.json','snapshot.json','events.jsonl'} <= s "
        "and 'meta.json' not in s else 1)\""
    )
    return (
        Seed(
            id="lake-run-dir",
            kind="path",
            source="harness/bin/tdt_test_visibility/lake.py:73",
            expect="manifest.json",
            probe=verify,
            claim=(
                "a run dir has `manifest.json`, `summary.json`, `snapshot.json` and "
                "`events.jsonl` -- never `meta.json`; the selection vocabulary is a module "
                "(`selector.py`), not a key in a run dir"
            ),
            verify=verify,
        ),
    )


def boundary_facts() -> tuple[Seed, ...]:
    """Two facts a brief gets wrong about its own deliverable, each one grep away.

    `harness-local/` is `.gitignore:12`, so the standard, the briefs and `scripts/facts.py`'s own
    readers can never be committed from it: a lane told to "commit the brief" has an impossible
    premise (`doc-etude`'s finding). And a receipt is appended to `<runs>/receipts.jsonl` by
    `scripts/memguard.sh`, which is why "does a receipt know its lane" was 46x of reading for a
    241 B answer.
    """
    receipts = "grep -q 'receipts.jsonl' scripts/memguard.sh"
    ignored = "grep -q '^harness-local/$' .gitignore"
    return (
        Seed(
            id="boundary-harness-local",
            kind="env",
            source=".gitignore:12",
            expect="ignored",
            probe=ignored,
            claim=(
                "`harness-local/` is git-ignored, so a brief, the standard's private copy and the "
                "brief linter cannot be committed from it -- a deliverable path there is impossible"
            ),
            verify=ignored,
        ),
        Seed(
            id="receipts-owner",
            kind="env",
            source="scripts/memguard.sh:83",
            expect="appended",
            probe=receipts,
            claim=(
                "a receipt is one JSON line appended to `<runs>/receipts.jsonl` by "
                "`scripts/memguard.sh`, so it says a command ran, never what passed"
            ),
            verify=receipts,
        ),
    )


def env_facts() -> tuple[Seed, ...]:
    """Environment knobs a brief names, read from the module that owns them.

    Twice in 30 lanes a brief named a path or a variable that had been renamed (`env_absent`,
    `path_absent`), and both times the lane read three files to find out. The knob's *name* and its
    *owner file* are the fact; the reader is one `sed`.

    Also the correction this round: `recon/lake.md:1` still says the runs dir is
    `TDT_VISIBILITY_HOME` at `harness/bin/tdt_test_visibility/common.py:43-50`. The variable is
    `VISIBILITY_HOME` (`harness/bin/tdt_test_visibility/home.py:29`), and `run_root` lives at
    `harness/bin/tdt_test_visibility/home.py:124`; the `common.py` re-export at line 45 is just
    a name for it.
    """
    verify = (
        "python3 -c \"import sys;sys.path.insert(0,'harness/bin');"
        "from tdt_test_visibility import home;"
        "sys.exit(0 if home.HOME_ENV == 'VISIBILITY_HOME' else 1)\""
    )
    lanes_dir_verify = (
        'python3 -c "import re,sys;'
        "src=open('scripts/lanes_ledger.py').read();"
        "sys.exit(0 if 'TDTOBS_LANES_DIR' in src and 'tea-lanes' in src else 1)\""
    )
    return (
        Seed(
            id="env-runs-dir",
            kind="env",
            source="harness/bin/tdt_test_visibility/home.py:29",
            expect="VISIBILITY_HOME",
            probe=verify,
            claim=(
                "the runs dir is `VISIBILITY_HOME`, and it *is* the runs dir itself, not its "
                "parent; `run_root` is `harness/bin/tdt_test_visibility/home.py:124`, not "
                "`harness/bin/tdt_test_visibility/common.py:43-50`"
            ),
            verify=verify,
        ),
        Seed(
            id="env-lanes-dir",
            kind="env",
            source="scripts/lanes_ledger.py:89",
            expect="TDTOBS_LANES_DIR",
            probe=lanes_dir_verify,
            claim=(
                "the claim ledger lives at `$TDTOBS_LANES_DIR`, else "
                "`<git-common-dir>/tea-lanes` -- "
                "so two worktrees of one clone share it and two clones do not"
            ),
            verify=lanes_dir_verify,
        ),
        Seed(
            id="env-lane-var",
            kind="env",
            source="harness/core/selftest.py:382",
            expect="popped",
            probe=("grep -q 'env.pop(\"MEMGUARD_LANE\"' harness/core/selftest.py"),
            claim=(
                "`MEMGUARD_LANE` is popped before a selftest assertion, so exporting it cannot "
                "change a suite result -- and never export it on a suite command line"
            ),
            verify="grep -q 'env.pop(\"MEMGUARD_LANE\"' harness/core/selftest.py",
        ),
    )


def seeds() -> tuple[Seed, ...]:
    return (
        _path_facts("present")
        + _path_facts("absent")
        + count_facts()
        + schema_facts()
        + target_facts()
        + boundary_facts()
        + env_facts()
    )
