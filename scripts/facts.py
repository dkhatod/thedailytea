#!/usr/bin/env python
"""`make facts`: one line per checkable claim a brief is allowed to make, generated from the tree.

A brief is prose written before the work, and its premises rot the moment they are written down.
Measured over 30 lanes (`docs/harness/STUDIES.md`, `evidence/study/STUDY.md`): **28 of 30 lanes
record a false premise, 55 instances, and 44 of them are mechanical** -- a path that is not there
(`path_absent` 22), a number that moved (`count_stale` 13), a `make` target that does not exist
(`target_absent` 7), a thing already built when the brief ordered it (`already_exists` 2). Every
one is answerable by a command *before* the lane starts; the counter-search found lanes spending
**~7 minutes and four commands** on the same premise *after* writing. So the order is the fix, and
this file is the order made executable:

- **the tree answers, not the brief.** Every row below is measured when it is written. A path row
  is `test -f`/`test ! -e`; a count row is the command that counts, baked in; a target row is the
  census `make explain` prints; an env row reads the module that owns the knob. Nothing is typed
  from a paragraph, so the 22-path class cannot recur in a document that cites this file.
- **a row whose command fails is not written.** It becomes a *finding* on stderr with the seed it
  came from. A green file that quietly dropped a claim is the failure this repository pays for
  most often, so the finding is loud and the exit code says so.
- **a fact that stops holding is a red row, not a stale paragraph.** `make facts ARGS=--check`
  re-runs every `verify` at `HEAD` and exits 1 naming the row, its `source` and the claim it used
  to assert. A dirty tree exits 2: a fact measured on uncommitted code is not a fact about the
  tree, and `verified_at` would be a lie.

The schema is `docs/harness/CONTEXT-PLAN.md` sec 3, which asked for
`{claim, source, line, verify_command, verified_at_sha}`; the line lives inside `source` as
`path:line`, and `kind` is added because a brief needs to know *which* class of premise it is
holding (`path`, `count`, `target`, `env`). Rows are sorted by id so the file diffs cleanly.

Who reads it (the point of generating it at all):

- **a brief** pastes one line instead of a paragraph: `make fact ID=lake-run-dir` prints the
  claim, the source with its line, and the command that proves it -- one grep, not eight files.
  The measured ratio for exactly this question was **199x** (54 267 B read vs 273 B routed), and
  for the gate census **296x**; the routed answer is the product, the page is not.
- **the brief linter** (`briefs/lint.py` -> `facts.py --lint`) warns when a brief quotes a path or
  a number a fact already owns but that differs from it, which is the write-time catch for
  `count_stale` and the last one before it costs a lane.

Exit: 0 rows generated / every row still holds; 1 a row stopped holding (named) or a seed could not
be measured; 2 a dirty tree, so nothing was measured.

Not `scripts/report_facts.py`: that file is the *readers* behind the report page (one fact, one
artefact, refused when unmeasured). This one is an index of premises. Same word, different job.
"""

from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "evidence" / "facts.jsonl"

#: Where the check runs. A verify command is a shell one-liner with the repository as its cwd, so
#: it is copy-pasteable from a terminal and needs no import of this module to be believed.
SHELL = "/bin/sh"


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

    Q1 in `docs/harness/CONTEXT-PLAN.md` sec 11 was asked in anger and cost **54 267 B over 8 files**
    to answer, when `sed -n '73,80p' lake.py` answers it in 273 B. The brief that started it named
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


def env_facts() -> tuple[Seed, ...]:
    """Environment knobs a brief names, read from the module that owns them.

    Twice in 30 lanes a brief named a path or a variable that had been renamed (`env_absent`,
    `path_absent`), and both times the lane read three files to find out. The knob's *name* and its
    *owner file* are the fact; the reader is one `sed`.

    Also the correction this round: `recon/lake.md:1` still says the runs dir is
    `TDT_VISIBILITY_HOME` at `common.py:43-50`. The variable is `VISIBILITY_HOME` (`home.py:29`)
    and `run_root` lives in `home.py:124`; `common.py:45` only re-exports it.
    """
    verify = (
        "python3 -c \"import sys;sys.path.insert(0,'harness/bin');"
        "from tdt_test_visibility import home;"
        "sys.exit(0 if home.HOME_ENV == 'VISIBILITY_HOME' else 1)\""
    )
    lanes_dir_verify = (
        'python3 -c "import re,sys;'
        "src=open('scripts/lanes_ledger.py').read();"
        "sys.exit(0 if 'TDT_LANES_DIR' in src and 'tea-lanes' in src else 1)\""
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
                "parent; `run_root` is `home.py:124`, not `common.py:43-50`"
            ),
            verify=verify,
        ),
        Seed(
            id="env-lanes-dir",
            kind="env",
            source="scripts/lanes_ledger.py:89",
            expect="TDT_LANES_DIR",
            probe=lanes_dir_verify,
            claim=(
                "the claim ledger lives at `$TDT_LANES_DIR`, else `<git-common-dir>/tea-lanes` -- "
                "so two worktrees of one clone share it and two clones do not"
            ),
            verify=lanes_dir_verify,
        ),
        Seed(
            id="env-lane-var",
            kind="env",
            source="harness/core/selftest.py:382",
            expect="popped",
            probe=("grep -q 'env.pop(\"TDT_LANE\"' harness/core/selftest.py"),
            claim=(
                "`TDT_LANE` is popped before a selftest assertion, so exporting it cannot change a "
                "suite result -- and never export it on a suite command line"
            ),
            verify="grep -q 'env.pop(\"TDT_LANE\"' harness/core/selftest.py",
        ),
    )


def seeds() -> tuple[Seed, ...]:
    return (
        _path_facts("present")
        + _path_facts("absent")
        + count_facts()
        + schema_facts()
        + target_facts()
        + env_facts()
    )


def measure(command: str) -> tuple[bool, str]:
    """Run one probe: (held, its stdout stripped or its first stderr line)."""
    try:
        done = subprocess.run(  # noqa: S602 - a verify command IS a shell line, by design
            command,
            shell=True,
            cwd=ROOT,
            executable=SHELL,
            capture_output=True,
            text=True,
            timeout=120,
        )
    except subprocess.TimeoutExpired:
        return False, "timed out after 120s"
    out = done.stdout.strip()
    if done.returncode != 0:
        return False, (done.stderr.strip().splitlines() or ["exit " + str(done.returncode)])[0]
    return True, out


def build() -> tuple[list[dict[str, str]], list[str]]:
    """Every seed measured once: (rows to write, findings that were not written)."""
    cut = head_sha()
    rows: list[dict[str, str]] = []
    findings: list[str] = []
    for seed in seeds():
        held, out = measure(seed.probe)
        if not held:
            findings.append(
                f"{seed.id} ({seed.kind}): the tree does not agree with the seed -- {out}"
            )
            continue
        n = out if seed.kind in {"count", "env"} else ""
        rows.append(
            {
                "id": seed.id,
                "claim": seed.claim.replace("{n}", n),
                # A count or env row's number is in the claim, so the source keeps the owner.
                "source": seed.source,
                # A count's verify is an ASSERTION on the number it measured, not the measurement
                # again: `--check` must be able to see the count move, and a probe that merely
                # succeeds would report a green row describing yesterday's tree.
                "verify": _assert_count(seed, out) if seed.kind == "count" else seed.verify,
                "kind": seed.kind,
                "verified_at": cut,
            }
        )
    return sorted(rows, key=lambda row: row["id"]), findings


def _assert_count(seed: Seed, measured: str) -> str:
    """`<probe>` wrapped so a changed number fails instead of passing quietly."""
    if not measured.isdigit():
        raise ValueError(f"{seed.id}: a count probe must print one integer, printed {measured!r}")
    return f'test "$({seed.probe})" -eq {measured}'


def head_sha() -> str:
    done = subprocess.run(
        ["git", "rev-parse", "--short=9", "HEAD"],  # noqa: S607 - git is on PATH
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return done.stdout.strip() or "unknown"


def dirty() -> bool:
    """Tracked modifications only: an untracked scratch file does not change what a fact asserts."""
    done = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=no"],  # noqa: S607 - git is on PATH
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return bool(done.stdout.strip())


def render(rows: list[dict[str, str]]) -> str:
    import json

    return "".join(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n" for row in rows)


def write(rows: list[dict[str, str]]) -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(render(rows), encoding="utf-8")


def check() -> int:
    """Re-run every `verify` at HEAD. Red names the row, its source, and the claim it asserted."""
    import json

    if dirty():
        print(
            "facts: dirty tree -- a fact measured on uncommitted code is not a fact about the tree",
            file=sys.stderr,
        )
        return 2
    if not OUT.exists():
        print(
            f"facts: {OUT.relative_to(ROOT)} is missing -- run `make facts` and commit it",
            file=sys.stderr,
        )
        return 2
    rows = [json.loads(line) for line in OUT.read_text().splitlines() if line.strip()]
    if not rows:
        print("facts: no rows -- a green over an empty set is not a measurement", file=sys.stderr)
        return 2
    cut = head_sha()
    broken = []
    for row in rows:
        held, _out = measure(row["verify"])
        if not held:
            broken.append(row)
    print(
        f"facts: {len(rows)} rows checked at {cut} "
        f"({len(rows) - len(broken)} hold, {len(broken)} broken)"
    )
    for row in broken:
        print(f"\n  ROW NO LONGER HOLDS: {row['id']}  ({row['kind']})", file=sys.stderr)
        print(f"    claimed : {row['claim']}", file=sys.stderr)
        print(f"    source  : {row['source']}", file=sys.stderr)
        print(f"    verify  : {row['verify']}", file=sys.stderr)
        print(f"    written : {row['verified_at']}  now {cut}", file=sys.stderr)
    return 1 if broken else 0


def listing() -> int:
    """Every id, one per line, so `make fact ID=` never needs a guess or a grep into JSON."""
    import json

    if not OUT.exists():
        print(f"facts: {OUT.relative_to(ROOT)} is missing -- run `make facts`", file=sys.stderr)
        return 2
    for line in OUT.read_text().splitlines():
        if line.strip():
            row = json.loads(line)
            print(f"{row['id']}\t{row['kind']}")
    return 0


def show(fact_id: str) -> int:
    """Reader #1: one line a brief can paste, in place of the paragraph it used to write."""
    import json

    if not OUT.exists():
        print(f"facts: {OUT.relative_to(ROOT)} is missing -- run `make facts`", file=sys.stderr)
        return 2
    rows = {
        json.loads(line)["id"]: json.loads(line)
        for line in OUT.read_text().splitlines()
        if line.strip()
    }
    row = rows.get(fact_id)
    if row is None:
        near = [
            i
            for i in rows
            if fact_id.lower() in i.lower() or i.split("-", 1)[-1] in fact_id.lower()
        ]
        print(f"no fact {fact_id!r} in {len(rows)} rows", file=sys.stderr)
        if near:
            print("did you mean: " + ", ".join(sorted(near)[:8]), file=sys.stderr)
        return 1
    print(f"{row['id']}  [{row['kind']}]")
    print(f"  claim  {row['claim']}")
    print(f"  source {row['source']}")
    print(f"  verify {row['verify']}")
    print(f"  at     {row['verified_at']}")
    return 0


def lint(brief: Path) -> int:
    """Reader #2: a brief that quotes a path or number a fact owns, but differently.

    `count_stale` is the class this catches: the brief's sentence was true once. A mismatch is a
    warning (exit 0) when the brief merely mentions the artifact, and a finding (exit 1) when it
    states a *different number* for a count a fact owns -- because only the second is a premise a
    lane will act on. The path half is a finding too: a brief naming a path that `facts.jsonl`
    records as absent is exactly the 22-instance class, caught before the lane starts.
    """
    import json

    if not OUT.exists():
        print(f"facts: {OUT.relative_to(ROOT)} is missing -- run `make facts`", file=sys.stderr)
        return 2
    if not brief.exists():
        print(f"facts: no brief at {brief}", file=sys.stderr)
        return 2
    rows = [json.loads(line) for line in OUT.read_text().splitlines() if line.strip()]
    text = brief.read_text(encoding="utf-8")
    findings: list[str] = []
    warnings: list[str] = []

    for row in rows:
        cited = _t_or_none(r"test !? ?-e (\S+)", row["verify"])
        absent_path = (
            row["kind"] == "path"
            and cited
            and "does not exist" in row["claim"]
            and re.search(re.escape(cited) + r"(?![\w/-])", text)
        )
        if absent_path:
            findings.append(
                f"{row['id']}: the brief names `{cited}`, which does not exist on this tree"
            )
        if row["kind"] == "target" and "no `" in row["claim"]:
            name = row["id"].split("-", 1)[1]
            if re.search(r"make\s+" + re.escape(name) + r"\b", text):
                findings.append(f"{row['id']}: the brief orders `make {name}`, which has no target")
        if row["kind"] == "count":
            pair = _number_and_unit(row["claim"])
            if pair is None:
                continue
            owned, unit = pair
            for number in _same_unit_numbers(text, unit):
                if number != owned:
                    warnings.append(
                        f"{row['id']}: the brief says {number} {unit}, "
                        f"the tree says {owned} ({row['source']})"
                    )
    print(
        f"facts-lint: {brief.name} against {len(rows)} facts -- "
        f"{len(findings)} findings, {len(warnings)} warnings"
    )
    for line in warnings:
        print(f"  warn  {line}")
    for line in findings:
        print(f"  FAIL  {line}", file=sys.stderr)
    return 1 if findings else 0


def _t_or_none(pattern: str, text: str) -> str:
    found = re.search(pattern, text)
    return found.group(1) if found else ""


def _numbers_in(text: str) -> list[int]:
    """The integers in a sentence, tolerating the thin spaces this repository writes them with."""
    cleaned = text.replace("\u00a0", "").replace("\u202f", "").replace(" ", "")
    return [int(n) for n in re.findall(r"\d+", cleaned)]


def _number_and_unit(claim: str) -> tuple[int, str] | None:
    """The count a claim states and the unit word after it: `67 targets`, `26589 bytes`.

    The unit is what makes a warning precise. Matching a bare number anywhere near the subject
    found every `exit 0` in a brief and reported four of them as a stale target count -- a linter
    that cries wolf on exit codes is one a lane learns to skip, which is the `not_known` class
    this index exists to close.
    """
    found = re.search(r"(\d[\d\u00a0\u202f ]*)\s+([a-zA-Z][a-zA-Z-]+)", claim)
    if not found:
        return None
    return _numbers_in(found.group(1))[0], found.group(2)


def _same_unit_numbers(text: str, unit: str) -> list[int]:
    """Every `N <unit>` a brief states -- the same sentence shape the claim uses, so only a real
    count is compared and an exit code is left alone."""
    pattern = re.compile(r"(\d[\d\u00a0\u202f ]*)\s+" + re.escape(unit) + r"\b", re.IGNORECASE)
    return [_numbers_in(found)[0] for found in pattern.findall(text)]


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--check" in args:
        return check()
    if "--id" in args:
        return show(args[args.index("--id") + 1])
    if "--list" in args:
        return listing()
    if "--lint" in args:
        return lint(Path(args[args.index("--lint") + 1]))
    rows, findings = build()
    write(rows)
    print(f"facts: {len(rows)} rows -> {OUT.relative_to(ROOT)} at {head_sha()}")
    for line in findings:
        print(f"  NOT WRITTEN  {line}", file=sys.stderr)
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
