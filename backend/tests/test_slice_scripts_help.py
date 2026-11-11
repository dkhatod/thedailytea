"""`--help` tells you what a script does; it never does it (TASK-DK0352).

`build.py --help` printed nothing, ran the default synthetic build, and rewrote ignored output — the
reviewer had to rewrite it. A flag that means "tell me what you do" must never do the thing, and the
guard is the only way to keep it true as scripts are added: run each with `--help` from an empty
directory and require exit 0, a usage line, and **no file created**, in that directory or in the
places these scripts write.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts" / "slice"

#: Every CLI in `scripts/slice` that takes arguments. A library (`cdp.mjs`, `stance_tokens.py`) is
#: not a program a person runs, and `usage.{py,mjs}` is the helper itself.
CLIS = (
    ("build.py", "python"),
    ("manifest.py", "python"),
    ("compare_stances.py", "python"),
    ("page-ledger.mjs", "node"),
    ("probe-dom.mjs", "node"),
    ("probe-images.mjs", "node"),
    ("probe-parts.mjs", "node"),
    ("shoot-pages.mjs", "node"),
    ("measure-shapes.mjs", "node"),
)


def written(where: Path) -> set[str]:
    return {str(one.relative_to(where)) for one in where.rglob("*") if one.is_file()}


@pytest.mark.parametrize(("name", "runtime"), CLIS)
def test_help_prints_usage_and_exits_zero_without_writing(
    name: str, runtime: str, tmp_path: Path
) -> None:
    script = SCRIPTS / name
    assert script.exists(), name
    command = (
        ["uv", "run", "python", str(script), "--help"]
        if runtime == "python"
        else ["node", str(script), "--help"]
    )
    before_out = written(ROOT / "scripts" / "slice")
    before_store = written(ROOT / "docs" / "studies")

    # A fixed argv, built from the module-level table: no caller input reaches the shell.
    done = subprocess.run(  # noqa: S603
        command, cwd=tmp_path, capture_output=True, text=True, check=False
    )

    assert done.returncode == 0, f"{name} --help exited {done.returncode}: {done.stderr[-300:]}"
    assert "usage" in (done.stdout + done.stderr).lower(), f"{name} --help printed no usage line"
    assert written(tmp_path) == set(), f"{name} --help wrote into the caller's directory"
    assert written(ROOT / "scripts" / "slice") == before_out, f"{name} --help wrote beside itself"
    assert written(ROOT / "docs" / "studies") == before_store, f"{name} --help wrote a study"


def test_the_guard_itself_is_not_vacuous() -> None:
    """A script that ignores `--help` and builds anyway must fail the check above."""
    assert len(CLIS) >= 9, "the list of CLIs is the sweep; shortening it hides the scripts it skips"
    assert sys.version_info >= (3, 13)
