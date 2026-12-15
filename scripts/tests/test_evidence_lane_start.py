"""`make lane-start` — the one command that makes a lane's start an observation (LAW-QUEUE 68).

**Why this file exists.** The instrument landed with no test, and the writer's third state —
"this work log already has the block" — was a substring test: `"## LOG" in text`. So a log that
*mentions* the block in prose was reported `(kept)` and stayed red, which is the trial's own
foolable grep (§72) reproduced one layer down, in the tool that is supposed to fix it. The
writer and the reader (`harness/devx/worklog_lint.py`, tracked since §71) must agree on what a block
is, or the instrument lies in the direction of green - so they share **one** rule and the last test
here asserts the identity rather than the equality of two copies.

The properties, each one a way the instrument could look right and fail:
1. **First run creates both files** — the work log with a `## LOG` header and a fenced row, and
   the sidecar under the *clone's* evidence root, through `resolve()` (one writer, one root).
2. **The stamp is observed** — a real clock reading, not `"t": null`.
3. **A second run changes no byte** — idempotent by content, so a reload cannot forge a second
   start. Proven with `read_bytes()` before and after, not with the printed state.
4. **A prose mention is not the block** — the red test: a hand-written log that says `## LOG` in
   a sentence has no block, and the writer must repair it.
5. **A log that has the block is kept** — repaired never rewritten: the lane's words stay.
6. **A lane name that is a path is refused** — `..`, `/`, a dot-lead: exit 2, no file written.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS / "tests"))

# `from scripts import evidence`, not `import evidence`: a bare `evidence` resolves to the
# repo's top-level `evidence/` data directory (a namespace package, and where pyrefly pointed all
# fourteen `missing-attribute` reds below). `scripts` is a package, so this names one module.
from lanes_harness import git, git_on_path  # noqa: E402  # pyrefly: ignore[missing-import]
from scripts import evidence  # noqa: E402

#: The clone this test runs in: the only repository whose sha `_tip` can be asked for for real.
REPO = Path(__file__).resolve().parents[2]

#: The lint's rule, **imported** — `harness/devx/worklog_log.py` owns it (§71 moved it out of the
#: gitignored directory, which is what made an import impossible before). The identity is asserted
#: below, so a future copy of this regex in either half is a red and not a review finding.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "harness" / "devx"))

import worklog_log  # noqa: E402  # pyrefly: ignore[missing-import]

HEADING_ALONE = worklog_log.LOG_HEADING


@pytest.fixture()
def root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A scratch checkout whose evidence root is inside the test, not in the clone."""
    evidence_dir = tmp_path / "evidence-root"
    evidence_dir.mkdir()
    monkeypatch.setenv(evidence.ENV, str(evidence_dir))
    (tmp_path / "evidence" / "worklogs" / "lanes").mkdir(parents=True)
    return tmp_path


def lane_paths(root: Path) -> tuple[Path, Path]:
    return (
        root / "evidence" / "worklogs" / "lanes" / "probe.md",
        Path(str(root)) / "evidence-root" / "lanes" / "probe" / "progress.jsonl",
    )


def rows(text: str) -> list[dict]:
    """The LOG fence's rows, read the way the lint reads them: a heading alone, then a fence."""
    located = HEADING_ALONE.search(text)
    assert located is not None, f"no `## LOG` heading alone on its line in:\n{text}"
    body = text[located.end() :]
    fence = body.split("```")
    assert len(fence) >= 3, f"the heading has no fenced body in:\n{text}"
    lines = fence[1].splitlines()
    if lines and lines[0].strip() in ("jsonl", "json"):
        lines = lines[1:]  # the fence's language tag is not a row
    return [json.loads(line) for line in lines if line.strip()]


# --- 0. one owner: the writer uses the reader's rule ---------------------------
def test_the_writer_and_the_reader_share_one_heading_rule() -> None:
    """Accident (§71): the rule is spelled in two files, so a fix to one half is green in the
    other."""
    assert evidence.LOG_HEADING is worklog_log.LOG_HEADING, "imported, not re-spelled"
    assert evidence.LOG_HEADING.pattern == r"^#{1,6}\s+LOG\s*$"
    assert evidence.LOG_HEADING.flags & re.MULTILINE, "a heading is alone on its line, any level"
    assert evidence.LOG_HEADING.flags & re.IGNORECASE


# --- 1. the two files, on the first run --------------------------------------
def test_the_first_run_writes_the_header_and_the_sidecar(root: Path) -> None:
    assert evidence.lane_start("probe", root) == 0
    work_log, sidecar = lane_paths(root)
    assert work_log.exists() and sidecar.exists()
    assert rows(work_log.read_text())[0]["why"] == "lane start"
    assert rows("## LOG\n\n```jsonl\n" + sidecar.read_text() + "```\n")[0]["why"] == "lane start"


# --- 2. an observation, not a recollection ------------------------------------
def test_the_opening_row_carries_a_clock_reading(root: Path) -> None:
    assert evidence.lane_start("probe", root) == 0
    work_log, sidecar = lane_paths(root)
    for opening in (rows(work_log.read_text())[0], json.loads(sidecar.read_text())):
        assert opening["stamp"] == "observed"
        assert opening["t"], 'an `observed` row with `"t": null` is the failure the rule exists for'
        assert re.match(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d", opening["t"]), opening["t"]


# --- 3. idempotent by content -------------------------------------------------
def test_a_second_run_changes_no_byte(root: Path) -> None:
    assert evidence.lane_start("probe", root) == 0
    work_log, sidecar = lane_paths(root)
    first = (work_log.read_bytes(), sidecar.read_bytes())
    assert evidence.lane_start("probe", root) == 0
    assert (work_log.read_bytes(), sidecar.read_bytes()) == first


# --- 4. the red test: prose is not the block ----------------------------------
def test_a_log_that_only_mentions_the_block_is_repaired(root: Path) -> None:
    """`grep -c '## LOG'` says 1 here; the lint says red; the writer must repair, not keep."""
    work_log, _ = lane_paths(root)
    prose = (
        "# probe — work log\n\n"
        "## 1. Where I started\n\n"
        "I skipped `make lane-start`, so this log talks about the ## LOG block in a sentence.\n"
    )
    work_log.write_text(prose, encoding="utf-8")
    assert evidence.lane_start("probe", root) == 0
    repaired = work_log.read_text(encoding="utf-8")
    assert prose in repaired, "the lane's own words must survive a repair"
    assert rows(repaired)[0]["why"] == "lane start"


# --- 5. a block that exists is kept, words and all ----------------------------
def test_a_log_that_has_the_block_is_kept(root: Path) -> None:
    work_log, _ = lane_paths(root)
    written = (
        "# probe — work log\n\n## LOG\n\n```jsonl\n"
        '{"t": "2026-12-14T22:00:00-05:00", "stamp": "derived", "why": "lane start"}\n'
        "```\n\n## 1. my words\n\nThat they stay is the property.\n"
    )
    work_log.write_text(written, encoding="utf-8")
    assert evidence.lane_start("probe", root) == 0
    assert work_log.read_text(encoding="utf-8") == written


# --- 6. a lane name is a filename, not a path ---------------------------------
@pytest.mark.parametrize("name", ["../escape", "Upper", ".hidden", "", "a/b", "x" * 62])
def test_a_lane_name_that_is_not_a_filename_is_refused(root: Path, name: str) -> None:
    before = sorted(p.name for p in root.rglob("*"))
    assert evidence.lane_start(name, root) == 2
    assert sorted(p.name for p in root.rglob("*")) == before, "a refusal writes nothing"


# --- 7. `_tip`: the sha, or `unknown`, and never a plausible fake -------------
def test_the_tip_is_the_sha_the_checkout_really_has() -> None:
    """The docstring promises a sha, and no test named `_tip` before this one (review §6)."""
    tip = evidence._tip(REPO)

    assert re.fullmatch(r"[0-9a-f]{7,40}", tip), tip
    assert tip == git(REPO, "rev-parse", "--short", "HEAD").strip()


def test_the_tip_is_unknown_where_there_is_no_repository(tmp_path: Path) -> None:
    assert evidence._tip(tmp_path) == "unknown"


def test_the_tip_is_unknown_when_git_will_not_execute(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Review §2's `_tip` divergence: `PermissionError` used to leave the lane start."""
    git_on_path(tmp_path, monkeypatch, "echo never", mode=0o644)

    assert evidence._tip(tmp_path) == "unknown"


def test_the_tip_is_unknown_when_the_cwd_is_a_file(tmp_path: Path) -> None:
    """Review §2's second divergence: a lane whose checkout was replaced by a file."""
    afile = tmp_path / "afile"
    afile.write_text("")

    assert evidence._tip(afile) == "unknown"


def test_a_blank_sha_is_unknown_and_not_whitespace(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`and tip` and `.strip()` are each unpinned: a blank stdout became `"   "` -- a plausible
    fake."""
    git_on_path(tmp_path, monkeypatch, "printf '   \\n'")

    assert evidence._tip(tmp_path) == "unknown"
