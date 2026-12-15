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
be measured; 2 the check could not vouch -- a dirty tree, a missing ledger, or a ledger line that is
not a JSON object (`null`, `[]`, `{}`, a syntax error). That last group used to traceback and exit
**1**, the code for "a fact is stale", which made a parse failure indistinguishable from a finding.

Not `scripts/report_facts.py`: that file is the *readers* behind the report page (one fact, one
artefact, refused when unmeasured). This one is an index of premises. Same word, different job.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

from fact_seeds import Seed, seeds  # pyrefly: ignore[missing-import]

#: Where a check runs. A verify command is a shell one-liner with the repository as its cwd, so it
#: is copy-pasteable from a terminal and needs no import of this module to be believed.
SHELL = "/bin/sh"

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
OUT = ROOT / "evidence" / "facts.jsonl"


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


def rows_of(path: Path) -> tuple[list[dict], str]:
    """The ledger's rows, or a refusal naming the line -- never a traceback.

    Three readers in this tree pass a JSON `null` through where a sibling guards the shape
    (LAW-QUEUE 64). Here the shape guard is load-bearing twice: a `null`/`[]`/`{}` line used to
    raise `TypeError`/`KeyError` out of `check()`, and a syntax error raised `JSONDecodeError` --
    all three exited **1**, which is the code for "a fact is stale". A check that cannot tell
    "I could not read this" from "this stopped holding" is the ambiguity DEAD ENDS is made of.
    """
    rows: list[dict] = []
    for number, line in enumerate(path.read_text().splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            return [], f"line {number} is not JSON"
        if not isinstance(row, dict):
            return [], f"line {number} is a {type(row).__name__}, not an object"
        if not isinstance(row.get("verify"), str) or not isinstance(row.get("id"), str):
            return [], f"line {number} has no string `id` and `verify`"
        rows.append(row)
    return rows, ""


def check() -> int:
    """Re-run every `verify` at HEAD. Red names the row, its source, and the claim it asserted."""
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
    rows, refusal = rows_of(OUT)
    if refusal:
        print(
            f"facts: {refusal} -- `evidence/facts.jsonl` must be one JSON object per line",
            file=sys.stderr,
        )
        return 2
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
