#!/usr/bin/env python
"""`known-reds`: the red tests of `scripts/tests`, as a list that may only shrink.

**The finding.** On the night of 15 Dec, `scripts/tests` ran in **no** workflow: `git grep -n
scripts/tests .github/workflows/` printed nothing, while 21 of its tests were red on the tip and
twelve of them -- `test_sabotage.py`, the suite of the wall that protects sabotage -- had been red
for a day. The lane that ran them by hand attributed all 21 in a report; the wall they guard stayed
green the whole time, because nothing ran the suite that guards it. A suite nobody runs is a claim
nobody tests.

**Why a list and not a green gate.** Making the suite green in one night would have meant either
weakening assertions or editing other lanes' files. So the night is red in exactly one place, and
the red is *frozen by name*: `scripts/tests/known_reds.toml` carries one row per red -- the pytest
node id and **the reason it is red** -- and this check refuses both ways the list can rot:

- **a new id appears** -- a red nobody named. Red, and printing the id. A list that can grow
  silently is the defect this lane exists to remove.
- **a listed id goes green** -- the fix landed and the row stayed: the list would then be a budget
  that absorbs improvement, which is the same defect inverted, and tomorrow's reader cannot tell
  which rows are still true. Red, and printing the id whose row must be deleted in the same commit.
  A listed id that no longer exists reads the same way, for the same reason.

Both are the shape the repo already uses one mechanism over: `OUTSIDE_PINS` in
`scripts/tip_audit.py` (counted against a pin), `scripts/tests/pyrefly_suppressions.toml` (a table
of reasons, never a budget), and `backend/vulture_baseline.txt` (a baseline whose shrinking is
printed).

**What this cannot see.** A frozen id that stays red *for a new cause* reads green, because the row
is keyed by name -- the reason is prose for a reader, not something this tool verifies. That is the
honest limit of a ratchet: it holds the count, and a human reads the reasons.

Exit 0 when the tree and the list agree, 1 on a finding, 2 on a config error (a row without a
reason, a duplicate id, a missing list), 3 when it measured nothing (pytest could not collect, exit
>= 2, or a report with no testcase) -- because "0 new" over an empty report is the green this
command exists to refuse.

    uv run python scripts/known_reds.py                 # run `scripts/tests` and compare
    uv run python scripts/known_reds.py --report r.xml  # compare an existing junit report, no run
"""

from __future__ import annotations

import argparse
import sys
import tempfile
import tomllib
import xml.etree.ElementTree as ET
from collections.abc import Mapping, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from land_check import SuiteConfigError, suite_argv  # noqa: E402  # pyrefly: ignore[missing-import]

LIST = ROOT / "scripts/tests/known_reds.toml"

OK, FINDING, CONFIG, NOT_MEASURED = 0, 1, 2, 3


class ConfigError(ValueError):
    """The list itself is wrong: a config error, never a default."""


def load(path: Path = LIST) -> dict[str, str]:
    """The frozen reds as `{node id: why it is red}`. A row without a reason is a config error."""
    data = tomllib.loads(path.read_text())
    rows = data.get("red", [])
    known: dict[str, str] = {}
    for row in rows:
        test, reason = str(row.get("id", "")).strip(), str(row.get("reason", "")).strip()
        if not test or not reason:
            raise ConfigError(f"{path}: a [[red]] row needs `id` and `reason`; got {row!r}")
        if test in known:
            raise ConfigError(f"{path}: `{test}` is listed twice")
        known[test] = reason
    return known


def node_id(classname: str, name: str, root: Path = ROOT) -> str:
    """`<module>::<test>[param]` -- the id pytest prints -- from a junit `classname`.

    junit carries the dotted classname, not the file, so the file is the longest prefix of it that
    resolves to a real module -- that is what keeps a method on a class inside a test file from
    being read as a file. An unresolvable classname is returned as prose rather than dropped: an id
    the ratchet cannot name is a new red, not a silent pass.
    """
    parts = [part for part in classname.split(".") if part]
    for cut in range(len(parts), 0, -1):
        module = Path(*parts[:cut]).with_suffix(".py")
        if (root / module).is_file():
            klass = "::".join(parts[cut:])
            return "::".join(filter(None, (str(module), klass, name)))
    return f"{classname}::{name}"


def cases(xml_text: str, root: Path = ROOT) -> list[tuple[str, bool]]:
    """Every testcase in a junit report as `(node id, passed)`."""
    out: list[tuple[str, bool]] = []
    for case in ET.fromstring(xml_text).iter("testcase"):  # noqa: S314 - a local junit report
        red = case.find("failure") is not None or case.find("error") is not None
        out.append((node_id(case.get("classname", ""), case.get("name", ""), root), not red))
    return out


def compare(failed: set[str], known: Mapping[str, str], path: Path = LIST) -> list[str]:
    """The two findings, as lines: a red that is not frozen, and a frozen row that is not red."""
    lines = []
    for test in sorted(failed - set(known)):
        lines.append(
            f"NEW RED  {test}\n"
            f"         not in {path}: fix it, or add a row naming why it is red -- never silently"
        )
    for test in sorted(set(known) - failed):
        lines.append(
            f"FIXED    {test}\n"
            f"         listed in {path} but not red: delete its row in the same commit -- a list"
            " that absorbs a fix is a budget, not a ratchet"
        )
    return lines


def run(xml_path: Path) -> int:
    """Run `scripts/tests` with the report this check reads. Output is never captured: the caller's
    log is the run's evidence, and a truncated log is what made this lane's predecessor re-run a
    suite three times.

    The argv is `land_check.suite_argv`'s (parallel `-n auto --dist loadfile -p no:randomly`,
    `LAND_SUITE_WORKERS` cap): one owner for the flags. The path stays `scripts/tests` alone --
    this frozen list is a scripts/tests ratchet, while the landing receipt covers the whole suite
    (`land_suite_config.SUITE_PATHS`).
    """
    xml_path.parent.mkdir(parents=True, exist_ok=True)
    argv = suite_argv(sys.executable, xml_path, tests="scripts/tests")
    return proc.run(argv, cwd=ROOT).code  # fixed argv, no shell; the seam takes the code


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--report",
        type=Path,
        default=None,
        help="an existing pytest junit report to compare; no suite is run",
    )
    parser.add_argument(
        "--junit-xml",
        type=Path,
        default=None,
        help="where the run writes its junit report (default: a fresh temp dir)",
    )
    parser.add_argument("--list", type=Path, default=LIST, help="the frozen list to read")
    args = parser.parse_args(argv)

    try:
        known = load(args.list)
    except (ConfigError, OSError, tomllib.TOMLDecodeError) as exc:
        print(f"known-reds: NOT MEASURED -- the list is unreadable: {exc}", file=sys.stderr)
        return CONFIG

    xml_path = (
        args.report
        or args.junit_xml
        or (Path(tempfile.mkdtemp(prefix="known-reds-")) / "scripts-tests.xml")
    )
    if args.report is None:
        try:
            rc = run(xml_path)
        except SuiteConfigError as exc:
            print(f"known-reds: CONFIG -- {exc}", file=sys.stderr)
            return CONFIG
        if rc not in (0, 1):
            print(
                f"known-reds: NOT MEASURED -- pytest exited {rc} (collection error): the report "
                "would read as a tree with no reds",
                file=sys.stderr,
            )
            return NOT_MEASURED
    elif not xml_path.is_file():
        print(f"known-reds: NOT MEASURED -- no report at {xml_path}", file=sys.stderr)
        return NOT_MEASURED

    try:
        measured = cases(xml_path.read_text())
    except ET.ParseError as exc:
        print(
            f"known-reds: NOT MEASURED -- {xml_path} is not a junit report: {exc}", file=sys.stderr
        )
        return NOT_MEASURED
    if not measured:
        print(f"known-reds: NOT MEASURED -- 0 testcases in {xml_path}", file=sys.stderr)
        return NOT_MEASURED

    failed = {test for test, passed in measured if not passed}
    findings = compare(failed, known, args.list)
    if findings:
        for line in findings:
            print(line)
        print(
            f"\nknown-reds: {len(failed - set(known))} new red(s),"
            f" {len(set(known) - failed)} fixed-but-listed, {len(known)} frozen,"
            f" {len(measured)} test(s) measured"
        )
        return FINDING
    print(
        f"known-reds: {len(known)} frozen red(s), {len(measured)} test(s) measured, 0 new,"
        " 0 fixed -- the list may only shrink"
    )
    return OK


if __name__ == "__main__":
    sys.exit(main())
