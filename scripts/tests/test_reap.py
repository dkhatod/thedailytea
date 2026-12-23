"""`make reap`: two rules for "nobody owns this", and the guard that outranks both.

The reaper is the one tool in this tree that **kills processes**, so a test that only proved it can
find a planted pid would be the least useful one here. These tests are shaped around the three ways
it can be wrong:

1. **It reads the wrong column.** `ps` gives `etime`, not `etimes`, on macOS and `rss` in KB; a
   parser that quietly returned 0 would misprice every row (`seconds`, `proc_mb`).
2. **It matches a wrapper instead of a runner.** A `bash -c "… pytest …"` matches on its arguments;
   reaping the shell would free nothing and hide the python under it.
3. **It kills a lane that is working.** A live claim outranks *both* rules — that is the assertion
   the whole thing is worth having, because the reaper runs from the same fleet it cleans.

The one behavioural test spawns a real `sleep`-ing interpreter and ends it, because "the process is
gone" is not a claim a fake process table can make.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import reap  # noqa: E402  # pyrefly: ignore[missing-import]

#: The fixture's one entry, typed. `dict[str, object]` made every `machine["wire"](...)` in this
#: file `not-callable` to pyrefly - six reds that named the fake, not the reaper.
Machine = dict[str, Callable[..., dict[str, object]]]

# --- reading the machine ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("03:20", 200),  # macOS `etime` mm:ss
        ("1:02:03", 3723),  # hh:mm:ss
        ("2-01:02:03", 176523),  # dd-hh:mm:ss
        ("0:00", 0),
        ("  10:00", 600),
        ("nonsense", 0),  # an unreadable age is 0 and visible, never a plausible lie
    ],
)
def test_elapsed_time_is_parsed_from_the_shape_macos_actually_prints(
    text: str, expected: float
) -> None:
    assert reap.seconds(text) == expected


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("/usr/bin/python3 -c import time", True),
        ("/work/wt/.venv/bin/python -m pytest harness/tests -n 18", True),
        ("pytest -q", True),
        ("py.test -q", True),
        # A shell that merely *mentions* pytest is the wrapper a suite runs under, not the suite.
        ("/bin/bash -c cd /tmp/wt && uv run pytest -q", False),
        ("/usr/bin/rsync --exclude python a b", False),
        ("/usr/bin/git log --format=%s python", False),
    ],
)
def test_a_runner_is_the_program_not_any_word_in_its_arguments(
    command: str, expected: bool
) -> None:
    assert reap.is_runner(command) is expected


@pytest.mark.parametrize(
    ("cwd", "expected"),
    [
        ("/private/work/wt-beta2", "beta"),
        ("/private/work/wt-beta2/harness/tests", "beta"),  # a suite runs in a subdirectory
        ("/private/work/wt-beta20", ""),  # a prefix is not a parent: `wt-beta2` != `wt-beta20`
        ("", ""),
    ],
)
def test_a_claim_protects_the_tree_and_not_only_the_worktree_root(cwd: str, expected: str) -> None:
    assert reap.inside(cwd, {"/private/work/wt-beta2": "beta"}) == expected


# --- the two rules ----------------------------------------------------------------------------


def row(pid: int, *, ppid: int = 1, command: str = "python -m pytest", mb: int = 100) -> reap.Row:
    return reap.Row(
        pid=pid, ppid=ppid, age_s=3600.0, rss_mb=mb, command=command, cwd="/private/work/wt-beta2"
    )


@pytest.fixture()
def machine(monkeypatch: pytest.MonkeyPatch) -> Machine:
    """A fake machine: a process table, a cwd per pid, and whatever claims the test declares."""

    def wire(
        rows: list[reap.Row],
        *,
        cwds: dict[int, str] | None = None,
        live: dict[str, str] | None = None,
        commits: dict[str, float | None] | None = None,
    ) -> dict[str, object]:
        table = {got.pid: got.ppid for got in rows}
        monkeypatch.setattr(reap, "processes", lambda: list(rows))
        monkeypatch.setattr(reap, "cwd_of", lambda pid: (cwds or {}).get(pid, ""))
        monkeypatch.setattr(reap, "live_checkouts", lambda ttl: dict(live or {}))
        monkeypatch.setattr(reap, "commit_minutes", lambda cwd: (commits or {}).get(cwd))
        monkeypatch.setattr(reap, "ancestors", lambda pid, t: {pid, table.get(pid, 1)})
        return {"rows": rows, "cwds": cwds or {}, "live": live or {}, "commits": commits or {}}

    return {"wire": wire}


def test_a_missing_parent_is_a_candidate_and_a_living_one_is_not(
    machine: Machine,
) -> None:
    """Rule 1 needs nothing but the table: `ppid` 1 is the proof that whatever asked is gone."""
    machine["wire"]([row(101, ppid=1), row(202, ppid=9)])
    report = reap.candidates(ttl=90.0)
    assert [got.pid for got in report.candidates] == [101]
    assert report.candidates[0].reason == "parent gone (ppid 1)"


def test_a_quiet_checkout_is_the_weaker_second_rule_and_names_its_age(
    machine: Machine,
) -> None:
    machine["wire"](
        [row(303, ppid=9)],
        cwds={303: "/private/tmp/wt-quiet"},
        commits={"/private/tmp/wt-quiet": 45.0},
    )
    report = reap.candidates(ttl=90.0, quiet_min=30.0)
    assert [got.pid for got in report.candidates] == [303]
    assert "no commit in 45m" in report.candidates[0].reason
    # The same process in a checkout that committed 5 minutes ago is a lane that is working.
    machine["wire"](
        [row(303, ppid=9)],
        cwds={303: "/private/tmp/wt-live"},
        commits={"/private/tmp/wt-live": 5.0},
    )
    assert reap.candidates(ttl=90.0, quiet_min=30.0).candidates == []


def test_a_process_under_a_live_claim_is_kept_even_when_its_parent_is_gone(
    machine: Machine,
) -> None:
    """The guard that outranks both rules: a lane that holds a claim keeps its processes."""
    machine["wire"](
        [row(404, ppid=1)],
        cwds={404: "/private/work/wt-beta2"},
        live={"/private/work/wt-beta2": "beta"},
    )
    report = reap.candidates(ttl=90.0)
    assert report.candidates == []
    assert [why for _got, why in report.kept] == ["live claim held by beta"]


def test_an_orphaned_playwright_headless_browser_is_a_candidate(machine: Machine) -> None:
    chromium = (
        "/Users/x/Library/Caches/ms-playwright/chromium_headless_shell-1248/"
        "chrome-headless-shell-mac-arm64/chrome-headless-shell --disable-gpu --headless"
        " --user-data-dir=/var/folders/x/T/playwright_chromiumdev_profile-abc"
        " --remote-debugging-pipe"
    )
    helper = (
        "/Users/x/Library/Caches/ms-playwright/chromium_headless_shell-1248/"
        "chrome-headless-shell-mac-arm64/chrome-headless-shell --type=gpu-process"
        " --headless --no-sandbox"
    )
    machine["wire"]([row(606, ppid=1, command=chromium), row(607, ppid=1, command=helper)])
    report = reap.candidates(ttl=90.0)
    assert sorted(got.pid for got in report.candidates) == [606, 607]


def test_the_users_own_chrome_is_never_a_browser_candidate(machine: Machine) -> None:
    chrome = (
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
        " --user-data-dir=/Users/x/Library/Application Support/Google/Chrome"
    )
    machine["wire"]([row(608, ppid=1, command=chrome)])
    assert reap.candidates(ttl=90.0).candidates == []


def test_a_browser_under_a_live_claim_is_kept(machine: Machine) -> None:
    chromium = (
        "/Users/x/Library/Caches/ms-playwright/chromium_headless_shell-1248/"
        "chrome-headless-shell-mac-arm64/chrome-headless-shell --headless"
        " --user-data-dir=/var/folders/x/T/playwright_chromiumdev_profile-abc"
    )
    machine["wire"](
        [row(609, ppid=1, command=chromium)],
        cwds={609: "/private/work/wt-beta2"},
        live={"/private/work/wt-beta2": "beta"},
    )
    report = reap.candidates(ttl=90.0)
    assert report.candidates == []
    assert [why for _got, why in report.kept] == ["live claim held by beta"]


def test_a_process_this_reaper_runs_inside_is_never_a_candidate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A reaper that can kill itself or its own parent is a reaper nobody can diagnose."""
    mine = reap.Row(
        pid=505, ppid=1, age_s=5.0, rss_mb=1, command="python scripts/reap.py", cwd="/work/x"
    )
    monkeypatch.setattr(reap, "processes", lambda: [mine])
    monkeypatch.setattr(reap, "cwd_of", lambda pid: "/work/x")
    monkeypatch.setattr(reap, "live_checkouts", lambda ttl: {})
    monkeypatch.setattr(reap, "ancestors", lambda pid, table: {505})
    assert reap.candidates(ttl=90.0).candidates == []


# --- killing, and the receipt ------------------------------------------------------------------


def test_ending_a_process_really_ends_it_and_the_receipt_counts_it() -> None:
    """The one test that kills: a planted interpreter, reaped, and proved gone by the kernel."""
    import subprocess

    child = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(120)"], start_new_session=True
    )
    try:
        target = reap.Row(
            pid=child.pid, ppid=0, age_s=1.0, rss_mb=8, command="python -c sleep", cwd="/work"
        )
        killed, survived = reap.end([target])
        assert [got.pid for got in killed] == [child.pid]
        assert survived == []
        assert not reap.alive(child.pid)
        assert reap.Report(killed=killed).mb() == 8  # `reaped N process(es), M MB` is arithmetic
    finally:
        if child.poll() is None:  # pragma: no cover - only when the assertion above failed
            child.kill()


def test_a_row_carries_the_four_facts_a_kill_needs() -> None:
    line = reap.Row(
        pid=42, ppid=1, age_s=7200, rss_mb=412, command="python -m pytest x -n 18", cwd="/w"
    ).line()
    assert "42" in line and "2h 0m" in line and "412 MB" in line and "python -m pytest" in line


def test_listing_is_the_default_and_killing_needs_execute(
    machine: Machine, capsys: pytest.CaptureFixture[str]
) -> None:
    machine["wire"]([row(606, ppid=1, mb=64)])
    assert reap.main([]) == reap.EXIT_FOUND
    said = capsys.readouterr().out
    assert "1 candidate(s), 64 MB" in said
    assert "nothing killed" in said


def test_nothing_to_reap_is_green_and_says_what_it_kept(
    machine: Machine, capsys: pytest.CaptureFixture[str]
) -> None:
    machine["wire"]([])
    assert reap.main([]) == reap.EXIT_CLEAN
    assert "nothing to reap" in capsys.readouterr().out
