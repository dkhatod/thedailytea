"""The certificate ceremony: where a wall's reading is recorded, and the one verb that takes it.

`tip_audit.py` answers one question -- *is each wall's certificate true at this tree* -- and its
`STALE` red used to end with a four-step recipe a lane had to remember (`make sabotage`,
`make knob-proofs`, `make scenarios`, `make verify-fast`) and then `--record`. One of those four no
lane may run, and under pressure the `--record` arrives alone, which is worse than no check at all:
it signs a certificate for a wall nobody re-read here. This module is the other half of that pair.

**What it owns, one fact each.**

- `STAMPS` -- `scripts/tip_stamps.json`, `{wall: {sha, inputs, seconds}}`: where a certificate
  lives. This module writes it, and `stamps()` below is how anything reads it, so an unreadable
  file has one answer instead of two.
- `record` -- write the input set of every wall whose inputs moved, with the sha it was read at and
  the seconds the read cost. It may not *upgrade* a certificate nobody re-read: a wall whose inputs
  did not move keeps its older sha, and `only` narrows the write further, to the walls a caller
  actually ran.
- `refresh` -- the remedy as one verb. It says which walls are stale and what each cost the last
  time it was read, runs exactly their own commands, and records only the ones that exited 0 --
  after the loop and never inside it, so a partial refresh cannot sign for a wall it did not read.
  A wall that failed keeps its old certificate byte for byte, and its command's last line is
  printed, because "red" without the line is a wall a lane cannot repair.
- `main` -- `--record` and `--refresh`, the two modes that write. The audit's own page stays in
  `tip_audit.py`, which delegates these two here so that a documented `make tip-audit ARGS=--record`
  keeps working.

**The import runs one way, and `tip_audit` is upstream.** A wall's command, its declared inputs,
its digest and its staleness are the audit's vocabulary (`WALLS`, `wall_paths`, `inputs_digest`,
`walls`), so this module never re-derives what a wall is. It imports `tip_audit` inside the two
functions that need the table and not at module load: the audit imports *this* module to read the
certificate it grades, so a module-level import here would be a cycle, and the direction keeps the
verb a lane types from pulling the audit's page into its own startup.

Why a file at all, and why a reading is signed by a human's `--record` rather than by a run: see
`tip_audit.py`'s docstring. In short, on 15 Dec four walls were quoted as current for three hours
while each was green at its own sha, and a printed warning is what a manager scrolls past.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import sabotage  # noqa: E402  # pyrefly: ignore[missing-import]

#: Where each wall's certificate lives: `{wall: {sha, inputs, seconds}}`. Data, beside the
#: catalogues it names, because a certificate a reviewer cannot read in a diff is not a claim
#: anyone can audit.
STAMPS = ROOT / "scripts" / "tip_stamps.json"

#: What one wall's command may spend before it is a hang rather than a read. The harness's own caps
#: are 500/900 s (`docs/harness/CAPACITY.md`), and a wall that outlives this is a finding, never a
#: refresh: the cap exists so a wedged command cannot freeze the lane that typed the remedy.
RUN_CAP = 900.0


def stamps() -> dict[str, dict[str, str]]:
    """The recorded certificates, `{wall: {sha, inputs, seconds}}`; empty when unreadable."""
    try:
        raw = json.loads(STAMPS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    walls = raw.get("wall") if isinstance(raw, dict) else None
    return (
        {k: v for k, v in walls.items() if isinstance(v, dict)} if isinstance(walls, dict) else {}
    )


def _refuse_dirty() -> int:
    """The one sentence for a stamp on a checkout that is not a commit: `record` and `refresh`."""
    print(
        "tip-audit: refusing to record on a dirty tree - a stamp names a commit, and this "
        "checkout is not one",
        file=sys.stderr,
    )
    return 2


def record(
    root: Path = ROOT,
    only: frozenset[str] | None = None,
    seconds: Mapping[str, float] | None = None,
) -> int:
    """Write the input set of every wall whose inputs moved, with the sha it was read at.

    A dirty tree is a refusal (2): the stamp names a commit, and a checkout mid-edit is not one.
    What the file asserts is that somebody read the wall here -- true or red, `make sabotage`'s
    own verdict stays the wall's -- so the next tree that moves an input has to read it again.
    A wall whose inputs did *not* move keeps its older reading: `--record` may never upgrade a
    certificate nobody re-read, which would let one lane's re-read sign for the other three.

    `only` narrows that further, to the walls a caller actually ran (`refresh` below), so a
    refresh that read three walls cannot sign the fourth; `seconds` is what each of those reads
    cost, kept beside the certificate because the next lane has to be told the price before it
    pays it.
    """
    import tip_audit  # late: `tip_audit` imports this module for the certificate it grades

    if tip_audit.tree_condition(root) != "clean":
        return _refuse_dirty()
    head = tip_audit.git("rev-parse", "--short", "HEAD", root=root) or "?"
    kept = stamps()
    rows: dict[str, dict[str, str]] = {}
    moved: list[str] = []
    for wall in tip_audit.WALLS:
        name = wall.name
        paths = tip_audit.wall_paths(wall, root)
        digest = tip_audit.inputs_digest(paths, root)
        if not digest:
            print(
                f"tip-audit: {name} has no input set at {head} - nothing recorded", file=sys.stderr
            )
            return 2
        if only is not None and name not in only:
            if kept.get(name):
                rows[name] = kept[name]
            continue
        if kept.get(name, {}).get("inputs") == digest:
            rows[name] = kept[name]
            continue
        stamp = {"sha": head, "inputs": digest}
        cost = (seconds or {}).get(name, kept.get(name, {}).get("seconds"))
        if isinstance(cost, (int, float)):
            stamp["seconds"] = round(float(cost), 1)
        rows[name] = stamp
        moved.append(name)
    STAMPS.write_text(json.dumps({"wall": rows}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        f"tip-audit: recorded {', '.join(moved) or 'nothing new'} at {head} in {STAMPS.name} - "
        "that says each was read at this tree, so the next tree that moves an input must read "
        "it again; "
        f"kept {sorted(set(rows) - set(moved)) or 'none'} at their own shas"
    )
    return 0


def _secs(seconds: float) -> str:
    """One duration, one decimal, a unit: a number a lane compares against its own clock."""
    return f"{float(seconds):.1f} s"


def _cost(seconds: object) -> str:
    """What this wall's last read cost, or the cap when nobody has measured it on this tree."""
    if isinstance(seconds, (int, float)):
        return f"{_secs(seconds)}, last read"
    return f"unmeasured, {RUN_CAP:g} s cap"


def refresh(root: Path = ROOT) -> int:
    """Re-read every stale wall with its own command, then record -- nothing that did not run.

    The refusal in `tip_audit.certs` names this verb rather than one of four recipes, and this is
    that verb: it computes each wall's digest, says which are stale, states what each of those
    cost the last time it was read and the total *before* spending it, runs exactly their
    commands, and records after the loop rather than inside it.

    Three prices, all paid here rather than discovered later: a wall whose command exits non-zero
    is not recorded (its old certificate stands, and the exit names it), a wall whose digest did
    not move is not run at all, and one command's failure does not throw away the reads beside it
    -- `record` is asked for the walls that ran, so a lane that paid 48 s for `sabotage` keeps it
    when `parity` reds.

    Each line it runs is the wall's own `remedy`, and the digest it compares is derived from the
    wall's `command`: two facts, one row each, adjacent where a reader argues with them.
    """
    import tip_audit  # late: `tip_audit` imports this module for the certificate it grades

    if tip_audit.tree_condition(root) != "clean":
        return _refuse_dirty()
    head = tip_audit.git("rev-parse", "--short", "HEAD", root=root) or "?"
    table = {wall.name: wall.remedy for wall in tip_audit.WALLS}
    current = tip_audit.walls(root)
    stale = [name for name, _number, _sha, state in current if state != tip_audit.OK]
    if not stale:
        print(
            f"walls-refresh: 0 of {len(current)} wall(s) stale at {head} - nothing to re-read, "
            "nothing spent"
        )
        return 0
    kept = stamps()
    cost = {name: kept.get(name, {}).get("seconds") for name in stale}
    print(f"walls-refresh: {len(stale)} of {len(current)} wall(s) stale at {head}:")
    for name in stale:
        print(f"  {name:<12} {_cost(cost[name]):<26} {table.get(name, 'no command declared')}")
    measured = [one for one in cost.values() if isinstance(one, (int, float))]
    unmeasured = len(stale) - len(measured)
    print(
        f"  {'total':<12} {_secs(sum(measured))} measured"
        + (f" + {unmeasured} unmeasured" if unmeasured else "")
        + ", then recorded"
    )
    read: dict[str, float] = {}
    red: list[tuple[str, str]] = []
    for name in stale:
        command = table.get(name)
        if not command:
            red.append((name, "no command says how to re-read it"))
            continue
        print(f"  reading {name}: {command}", flush=True)
        kind, out, seconds = sabotage.run_gate(root, command, RUN_CAP)
        print(f"  {name:<12} {kind} in {_secs(seconds)}", flush=True)
        if kind == "green":
            read[name] = seconds
        else:
            said = sabotage._last_line(out) or "it printed nothing"
            red.append((name, f"{kind} in {_secs(seconds)}: {said}"))
    if red:
        for name, why in red:
            print(f"tip-audit: NOT RECORDED {name}: {why}", file=sys.stderr)
        print(
            "tip-audit: a stamp says the wall was read *here*, and a command that exited non-zero "
            "did not read it: those certificates keep their own shas. The walls that did run are "
            "recorded, so a second attempt pays only for these",
            file=sys.stderr,
        )
        if read:
            record(root, only=frozenset(read), seconds=read)
        return 2
    return record(root, only=frozenset(read), seconds=read)


USAGE = (
    "usage: tip_stamps.py --record   (record this tree as where each wall was read; clean tree "
    "only)\n"
    "       tip_stamps.py --refresh  (re-read every stale wall with its own command, then record "
    "only the walls that ran; clean tree only)\n"
    "       (the audit itself is `scripts/tip_audit.py`, and `make tip-audit` runs it)"
)

MODES = frozenset({"--record", "--refresh"})


def main(argv: list[str]) -> int:
    """The two modes that write a certificate. An argument nobody audited must not sign anything."""
    unknown = [one for one in argv if one not in MODES]
    if unknown or len(set(argv)) != len(argv) or len(argv) > 1:
        print(
            f"tip-stamps: {unknown or argv} is not one mode of this verb - nothing recorded\n"
            f"{USAGE}",
            file=sys.stderr,
        )
        return 2
    if not argv:
        print(f"tip-stamps: no mode given - nothing recorded\n{USAGE}", file=sys.stderr)
        return 2
    return refresh() if argv[0] == "--refresh" else record()


if __name__ == "__main__":  # pragma: no cover - the shell's entry point
    raise SystemExit(main(sys.argv[1:]))
