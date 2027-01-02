"""Vulture @60 baseline ratchet: one owner of the dead-code compare against the baseline.

Vulture at `--min-confidence 60` measured ~30% precision on `backend/app` (spike census: ~530
findings, bimodal confidence), so it is not a lint gate; it is a ratchet. The known-dead set rides
in `backend/vulture_baseline.txt` (data, shrinkable by deleting code and regenerating), while
findings **new** against it are red. Removals are notices, never failures.

**Three states, three exit codes.** `0` green; `1` new findings (listed by name, with the triage
hint); `2` NOT MEASURED -- vulture itself failed (any rc other than 0 or 3), the baseline is
unreadable, or vulture printed something the parser cannot read. Vulture exits 3 when it found
dead code and 0 when clean, so rc 3 is findings (parsed), never a failure.

One owner: the nightly `vulture-triage` job and the land path (`make verify-static`, and
`make verify-static-changed` when the diff touches `backend/app`) call this script; the argv,
the compare and the annotations live here, not in a workflow heredoc.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

#: The baseline is data: normalized `path: kind 'name'` rows, one per finding name.
BASELINE = Path("backend") / "vulture_baseline.txt"

#: A child's own result, `subprocess.run`'s shape: a test injects a fake, a real run does not.
Runner = Callable[..., "subprocess.CompletedProcess[str]"]

EXIT_GREEN = 0
EXIT_NEW = 1
EXIT_NOT_MEASURED = 2

#: Vulture's rc when it printed findings; rc 0 means clean. Anything else is vulture failing.
VULTURE_FINDINGS_RC = 3

_FINDING = re.compile(r"^(.*\.py):\d+: (.+) \(\d+% confidence\)$")


def vulture_command() -> list[str]:
    """The one owner of the argv: `backend/app` plus its whitelist at confidence 60.

    `sys.executable -m vulture` rather than the console script on PATH: the same interpreter that
    runs this script must run vulture, so a host without the project env fails as NOT MEASURED
    instead of picking up some other vulture.
    """
    return [
        sys.executable,
        "-m",
        "vulture",
        "backend/app",
        "backend/thedailytea_sdk",
        "backend/vulture_whitelist.py",
        "--min-confidence",
        "60",
    ]


def normalize(raw: str) -> set[str]:
    """Findings as `path: kind 'name'`, stripping the line number and confidence suffix.

    Line shifts never churn the baseline, and the same name reported at several lines collapses
    to one entry -- the ratchet is per-name, not per-site.
    """
    found: set[str] = set()
    for line in raw.splitlines():
        match = _FINDING.match(line.strip())
        if match:
            found.add(f"{match.group(1)}: {match.group(2)}")
    return found


def load_baseline(path: Path) -> set[str]:
    """The baseline rows, ignoring blank lines and the `#` header. Raises `OSError` if absent."""
    rows: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            rows.add(stripped)
    return rows


def main(
    argv: list[str] | None = None,
    *,
    run: Runner = subprocess.run,
    root: Path | None = None,
) -> int:
    """Compare vulture @60 against the baseline; exit 0 green, 1 new, 2 NOT MEASURED.

    `root` defaults to the module's `ROOT` at call time, not at import: a `tmp_path` can never
    equal a path resolved at import, so a default argument would let a test prove the stub.
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--baseline",
        metavar="PATH",
        default=None,
        help=f"baseline file (default: {BASELINE.as_posix()} under the repository root)",
    )
    args = parser.parse_args(argv)
    here = ROOT if root is None else root
    baseline_path = Path(args.baseline) if args.baseline else here / BASELINE

    done = run(vulture_command(), capture_output=True, text=True, cwd=here)
    rc = done.returncode
    if rc not in (0, VULTURE_FINDINGS_RC):
        print(
            "::error title=vulture @60 triage::vulture itself failed "
            f"(rc={rc}); the ratchet cannot judge:"
        )
        if done.stderr:
            print(done.stderr.rstrip())
        print("vulture @60 ratchet: exit 2 — NOT MEASURED (vulture failed)")
        return EXIT_NOT_MEASURED

    raw = done.stdout or ""
    current = normalize(raw)
    if raw.strip() and not current:
        print(
            "::error title=vulture @60 triage::vulture printed findings in an unrecognized "
            "format; refusing a silent pass."
        )
        print("vulture @60 ratchet: exit 2 — NOT MEASURED (unparseable vulture output)")
        return EXIT_NOT_MEASURED

    try:
        baseline = load_baseline(baseline_path)
    except (OSError, UnicodeDecodeError) as failed:
        print(
            "::error title=vulture @60 triage::baseline "
            f"{BASELINE.as_posix()} is unreadable ({failed}); the ratchet cannot judge."
        )
        print("vulture @60 ratchet: exit 2 — NOT MEASURED (baseline unreadable)")
        return EXIT_NOT_MEASURED

    new = sorted(current - baseline)
    removed = sorted(baseline - current)
    for line in removed:
        print(f"removed from baseline set (dead code gone, or baseline stale): {line}")
    if removed:
        print(
            "::notice title=vulture @60 baseline::"
            f"{len(removed)} baseline finding(s) no longer reported; regenerate "
            f"{BASELINE.as_posix()} to shrink it (see its header)."
        )
    if new:
        print(
            "::error title=vulture @60 ratchet::"
            f"{len(new)} new dead-code finding(s) vs {BASELINE.as_posix()}:"
        )
        for line in new:
            print(f"NEW {line}")
        print(
            "Triage each new finding: delete the dead code, or -- only for a proven false "
            "positive -- whitelist it in backend/vulture_whitelist.py. Regenerating the baseline "
            "to absorb unexamined findings defeats the ratchet."
        )
        return EXIT_NEW

    print(
        f"vulture @60 ratchet: {len(current)} current finding(s), 0 new, {len(removed)} removed "
        f"vs baseline ({len(baseline)} entries)."
    )
    return EXIT_GREEN


if __name__ == "__main__":
    sys.exit(main())
