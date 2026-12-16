"""The certificate ceremony: where a wall's reading is recorded, and the one verb that takes it.

`tip_audit.py` answers one question -- *is each wall's certificate true at this tree* -- and its
`STALE` red used to end with a four-step recipe a lane had to remember (`make sabotage`,
`make parameter-proofs`, `make scenarios`, `make verify-fast`) and then `--record`. One of those
four no
lane may run, and under pressure the `--record` arrives alone, which is worse than no check at all:
it signs a certificate for a wall nobody re-read here. This module is the other half of that pair.

**What it owns, one fact each.**

- `STAMPS` -- `scripts/tip_stamps.json`, `{wall: {sha, inputs, seconds}}`: where a certificate
  lives. This module writes it, and `stamps()` below is how anything reads it, so an unreadable
  file has one answer instead of two.
- `record` -- write the input set of every wall whose inputs moved, with the sha it was read at and
  the seconds the read cost. It may not *upgrade* a certificate nobody re-read: a wall whose inputs
  did not move keeps its older sha -- unless that reading was red at another tree, which a run
  re-reading the wall here replaces -- and `only` narrows the write further, to the walls a caller
  actually ran.
- `refresh` -- the remedy as one verb. It says which walls are stale and what each cost the last
  time it was read, runs exactly their own commands, and signs the ones that *reported*: a wall
  whose run printed its own verdict is signed `state: red` or `green`, and a run that printed none
  -- a crash, a timeout, a usage error -- signs nothing and keeps its old certificate byte for
  byte. Signing happens after the loop and never inside it, so a partial refresh cannot sign for a
  wall it did not read.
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
import re
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import sabotage  # noqa: E402  # pyrefly: ignore[missing-import]

if TYPE_CHECKING:  # the audit is imported at call time, so its name is needed only here
    import tip_audit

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
    states: Mapping[str, str] | None = None,
) -> int:
    """Write the input set of every wall whose inputs moved, with the sha it was read at.

    A dirty tree is a refusal (2): the stamp names a commit, and a checkout mid-edit is not one.
    What the file asserts is that somebody read the wall here -- true or red, `make sabotage`'s
    own verdict stays the wall's -- so the next tree that moves an input has to read it again.
    A wall whose inputs did *not* move keeps its older reading: `--record` may never upgrade a
    certificate nobody re-read, which would let one lane's re-read sign for the other three. The
    exception is a red reading taken at another tree: it is evidence about that tree, so a run
    that re-read the wall here replaces it even when the digest matches.

    `only` narrows that further, to the walls a caller actually ran (`refresh` below), so a
    refresh that read three walls cannot sign the fourth; `seconds` is what each of those reads
    cost, kept beside the certificate because the next lane has to be told the price before it
    pays it, and `states` is what the reading *said*.

    **A stamp written without a `state` is hand-signed, and a hand signature may not clear a red.**
    `--record` alone is a person saying "I read it", never a run saying "it is current", and until
    17 Dec that difference was invisible: `--record` on a two-red tree left `make tip-audit`
    printing `0 of 4 wall(s) STALE`, exit 0, with no wall run and every `state` dropped -- the
    escape hatch that skips the reading, used to erase the reading's verdict. So a hand-signed
    stamp grades `UNSIGNED` in the audit (red, whatever its inputs say) and this function returns
    2 with the walls named: `refresh` is the verb that runs a wall's own command and signs what it
    printed. A tree where nothing moved still records and exits 0.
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
        said = (states or {}).get(name)
        old = kept.get(name, {})
        # Keep a certificate on the same tree -- unless a caller brought the verdict it never had.
        # A hand signature is only ever replaced by a run's, and `refresh` is the caller that has
        # one; without this, `--record`'s refusal names a verb that cannot clear what it wrote.
        # A *red* reading is the other exception: it is evidence about the tree it was read at,
        # never a clearance for this one, so a run that re-read the wall here replaces it even
        # when the digest matches -- a fix outside the declared table cannot move the digest.
        signed = bool(old.get("state"))
        red_elsewhere = old.get("state") == "red" and old.get("sha") != head
        if old.get("inputs") == digest and (signed or not said) and not (said and red_elsewhere):
            rows[name] = old
            continue
        stamp = {"sha": head, "inputs": digest}
        cost = (seconds or {}).get(name, kept.get(name, {}).get("seconds"))
        if isinstance(cost, (int, float)):
            stamp["seconds"] = round(float(cost), 1)
        if said in ("red", "green"):
            stamp["state"] = said
        rows[name] = stamp
        moved.append(name)
    STAMPS.write_text(json.dumps({"wall": rows}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    hand = [name for name in moved if not rows[name].get("state")]
    if hand:
        # Two refusals share this exit code, so say which one a reader hit. `cleared` is a run's
        # reading about to be dropped; `unread` is a wall that moved with nobody having read it.
        cleared = [name for name in hand if kept.get(name, {}).get("state")]
        unread = [name for name in hand if name not in cleared]
        if cleared:
            at = ", ".join(f"{name} at {kept[name].get('sha')}" for name in cleared)
            print(
                f"tip-audit: {at}: a run signed a reading here, and a hand signature would clear "
                "it without reading it again",
                file=sys.stderr,
            )
        if unread:
            print(
                f"tip-audit: {', '.join(unread)}: the wall moved and no run has read it here, so "
                "a hand signature cannot make its inputs current",
                file=sys.stderr,
            )
        print(
            "tip-audit: `make tip-audit` grades hand-signed walls UNSIGNED (red) until a wall's "
            "own command signs one: `make walls-refresh` runs exactly those commands and signs "
            "what they printed",
            file=sys.stderr,
        )
        return 2
    verdicts = [f"{name} {rows[name]['state']}" for name in moved if rows[name].get("state")]
    print(
        f"tip-audit: recorded {', '.join(moved) or 'nothing new'} at {head} in {STAMPS.name} - "
        "that says each was read at this tree, so the next tree that moves an input must read "
        "it again; "
        f"kept {sorted(set(rows) - set(moved)) or 'none'} at their own shas"
        + (f"; the reads said {', '.join(verdicts)}" if verdicts else "")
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


def _reported(wall: tip_audit.Wall, kind: str, out: str) -> bool:
    """Did the command finish and print the wall's own verdict line -- or merely fail?

    The distinction the whole verb rests on. `make sabotage` exits 1 on its coverage pin *after*
    printing `26/26 guards bit`, and `make parameter-proofs` exits 2 after printing `15 proved`:
    those
    ran and reported, so they are red readings. A crash, a missing module or a usage error prints
    output too and reports nothing, and that is `rg` exit 127 beside `rg` exit 1 -- never ran,
    beside ran and found none. A timeout never finished, so its output is not a reading whatever it
    says. A wall that declares no line is only read on exit 0: the conservative direction.
    """
    if kind == "timeout":
        return False
    if not wall.verdict:
        return kind == "green"
    return re.search(wall.verdict, out) is not None


def _verdict_line(out: str, pattern: str) -> str:
    """The wall's own sentence, echoed: the ledger of *why* it is red stays where it belongs."""
    said = [one for one in out.splitlines() if one.strip() and re.search(pattern, one)]
    return " ".join(said[-1].split())[:160] if said else " ".join(out.split())[-160:]


def refresh(root: Path = ROOT) -> int:
    """Re-read every wall whose certificate is not current, then record -- nothing that did not run.

    The refusal in `tip_audit.certs` names this verb rather than one of four recipes, and this is
    that verb: it computes each wall's digest, says which, states what each of those cost the last
    time it was read and the total *before* spending it, runs exactly their commands, and records
    after the loop rather than inside it. It is also the only thing that signs a verdict, so it
    picks up the walls `--record` left `UNSIGNED`: those are current, not stale, and still want a
    run.

    Three prices, all paid here rather than discovered later: a wall that finished and printed its
    own verdict is signed whatever its exit code, with `state` saying what it said -- `make
    sabotage` exits 1 on its coverage pin and that is a red *reading*, not an absentee -- while a
    wall that printed no verdict keeps its old certificate and is named on stderr, a wall whose
    digest did not move is not run at all unless its last reading was red at another tree (a red
    stamp is not a clearance, and a fix outside the declared table leaves the digest still while
    the wall moves), and one command's failure does not throw away the reads beside it.

    Each line it runs is the wall's own `remedy`, and the digest it compares is derived from the
    wall's `command`: two facts, one row each, adjacent where a reader argues with them.
    """
    import tip_audit  # late: `tip_audit` imports this module for the certificate it grades

    if tip_audit.tree_condition(root) != "clean":
        return _refuse_dirty()
    head = tip_audit.git("rev-parse", "--short", "HEAD", root=root) or "?"
    table = {wall.name: wall.remedy for wall in tip_audit.WALLS}
    current = tip_audit.walls(root)
    stale = [
        one[0] for one in current if one[3] != tip_audit.OK or (one[4] == "red" and one[2] != head)
    ]
    if not stale:
        print(
            f"walls-refresh: 0 of {len(current)} wall(s) to re-read at {head} - nothing to "
            "re-read, nothing spent"
        )
        return 0
    kept = stamps()
    cost = {name: kept.get(name, {}).get("seconds") for name in stale}
    print(f"walls-refresh: {len(stale)} of {len(current)} wall(s) to re-read at {head}:")
    for name in stale:
        print(f"  {name:<12} {_cost(cost[name]):<26} {table.get(name, 'no command declared')}")
    measured = [one for one in cost.values() if isinstance(one, (int, float))]
    unmeasured = len(stale) - len(measured)
    print(
        f"  {'total':<12} {_secs(sum(measured))} measured"
        + (f" + {unmeasured} unmeasured" if unmeasured else "")
        + ", then recorded"
    )
    by_name = {wall.name: wall for wall in tip_audit.WALLS}
    read: dict[str, float] = {}
    states: dict[str, str] = {}
    red: list[tuple[str, str]] = []
    for name in stale:
        command = table.get(name)
        if not command:
            red.append((name, "no command says how to re-read it"))
            continue
        print(f"  reading {name}: {command}", flush=True)
        kind, out, seconds = sabotage.run_gate(root, command, RUN_CAP)
        wall = by_name[name]
        if not _reported(wall, kind, out):
            said = sabotage._last_line(out) or "it printed nothing"
            red.append((name, f"{kind} in {_secs(seconds)} with no verdict: {said}"))
            continue
        states[name] = "green" if kind == "green" else "red"
        read[name] = seconds
        print(
            f"  {name:<12} {states[name]} in {_secs(seconds)} — {_verdict_line(out, wall.verdict)}",
            flush=True,
        )
    if red:
        for name, why in red:
            print(f"tip-audit: NOT RECORDED {name}: {why}", file=sys.stderr)
        print(
            "tip-audit: a stamp says the wall was read *here*, and a run that printed no verdict "
            "did not read it -- a crash, a timeout or a usage error is not a red reading. Those "
            "certificates keep their own shas. The walls that did report are recorded, so a second "
            "attempt pays only for these",
            file=sys.stderr,
        )
        if read:
            record(root, only=frozenset(read), seconds=read, states=states)
        return 2
    return record(root, only=frozenset(read), seconds=read, states=states)


USAGE = (
    "usage: tip_stamps.py --record   (hand-sign this tree for every wall whose inputs moved: no "
    "verdict, so the audit grades them UNSIGNED -- red -- and this exits 2 until a run signs "
    "them; clean tree only)\n"
    "       tip_stamps.py --refresh  (re-read every stale wall with its own command, sign the "
    "walls that printed their verdict -- red or green -- and record nothing else; clean tree "
    "only)\n"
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
