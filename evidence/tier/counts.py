#!/usr/bin/env python3
"""Re-derive the counts line from the audit's own table, and refuse to agree with a rounding.

    python3 evidence/tier/counts.py            # the line; exit 0 iff PROPOSAL.md carries it
    python3 evidence/tier/counts.py --table    # per-universe counts

The table is `table.tsv` beside this file: one row per tracked candidate
(`universe · path · tier · tie-break`). Nothing here reads git, so the arithmetic can be
checked by anyone who disagrees with a number in the proposal.
"""

# ruff: noqa: T201 - stdout is this file's output: the line it prints is the artefact
# `PROPOSAL.md` is checked against and the exit code is the verdict, so there is no logging channel
# to use instead. Silenced for the file, not for `evidence/**`: a directory-wide T20 exemption is
# how a real `print` in material that is not a CLI stops being a finding.
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
TIERS = ("repo", "harness", "host")


def load():
    rows = []
    for line in (HERE / "table.tsv").read_text().splitlines()[1:]:
        if not line.strip():
            continue
        universe, path, tier, why = line.split("\t")
        if tier not in TIERS:
            raise SystemExit(f"{path}: tier {tier!r} is not one of {TIERS}")
        rows.append((universe, path, tier, why))
    return rows


def main(argv):
    rows = load()
    counts = {t: sum(1 for r in rows if r[2] == t) for t in TIERS}
    unclassified = sum(1 for r in rows if not r[2])
    line = (
        f"tier: repo {counts['repo']} · harness {counts['harness']} · "
        f"host {counts['host']} · unclassified {unclassified}"
    )
    if "--table" in argv:
        for universe in ("script", "target", "doc"):
            sub = [r for r in rows if r[0] == universe]
            per = {t: sum(1 for r in sub if r[2] == t) for t in TIERS}
            print(f"{universe:7} {len(sub):4} {per}")
        print(f"{'total':7} {len(rows):4} {counts}")
    print(line)
    proposal = (HERE / "PROPOSAL.md").read_text()
    if line not in proposal:
        print("MISMATCH: PROPOSAL.md does not carry this line", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
