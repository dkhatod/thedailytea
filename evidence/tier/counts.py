#!/usr/bin/env python3
"""Re-derive the counts line from the audit's own table, and refuse to agree with a rounding.

    make tier-census                            # the line; exit 0 iff PROPOSAL.md carries it
    make tier-census ARGS=--table               # per-universe counts

That `make` target is not decoration: a row in `harness/selftest.toml` runs it on every
`make selftest` (nightly, `.github/workflows/nightly.yml`), which is the only reason a lane that
edits `table.tsv` finds the pinned line it forgot. Before that row existed this file exited 1 on a
tree whose every gate was green, because nothing ran it — an instrument with no invoker is not an
instrument. It answers with a row and refuses with `NOT MEASURED` (exit 2) when the page it must
agree with is not there, so the refusal is a state of the tree rather than a traceback.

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
PAGE = HERE / "PROPOSAL.md"


def page_file(argv):
    """The page the line must appear in: `PROPOSAL.md` beside this file, or `--proposal=<path>`.

    A parameter rather than a constant so the row in `selftest.toml` can reach the refusal at all:
    `run_row` builds its child from `shlex.split`, so an argument is the only thing a probe can
    pass, and a refusal nobody can trigger is the `accepted` the manifest refuses to print.
    """
    for argument in argv:
        if argument.startswith("--proposal="):
            return pathlib.Path(argument.split("=", 1)[1])
    return PAGE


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
    where = page_file(argv)
    if not where.is_file():
        print(
            f"NOT MEASURED: no page at {where} — nothing to check the line against",
            file=sys.stderr,
        )
        return 2
    if line not in where.read_text():
        print(f"MISMATCH: {where.name} does not carry this line", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
