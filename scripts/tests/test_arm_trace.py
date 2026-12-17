"""`arm_trace.py`: one tracked path and one readable field, so a blind lane is scorable.

The blind template asks each lane for `evidence/<lane>.md` with a `First move: <command>` line. The
script parses that field before any prose, keeps the older heading and `## LOG` row as fallbacks so
lanes 13 and 17 still score, and reads both evidence paths the blind lanes used. Commits and diff
are measured from the merge-base with `land/final5`, never from a caller base behind the tip. Each
rule is checked on hand-built text or stubbed git, so the answer is known, not tonight's tree.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import arm_trace  # noqa: E402  # pyrefly: ignore[missing-import]


def test_the_template_path_comes_first_and_the_worklog_path_is_kept() -> None:
    assert arm_trace.EVIDENCE_PATHS == (
        "evidence/{lane}.md",
        "evidence/worklogs/lanes/{lane}.md",
    )


def test_the_first_move_field_is_read_before_any_prose() -> None:
    text = "# blind-19\n\nFirst move: git grep -n card\n\n## First thing I tried\n\nprose\n"
    assert arm_trace.first_move_source(text) == "field"


@pytest.mark.parametrize(
    "text",
    [
        "First move: <command>\n",
        "**First move:** <command>\n",
        "**First move:** `<command>`\n",
        'First move: "<command>"\n',
        "First move:\n",
        "The first move was obvious in hindsight.\n",
        "First move: I read the brief; then I ran the suite…\n",
        "First move: I opened the Makefile | then …\n",
        "First move: … the -base flag …\n",
    ],
)
def test_a_placeholder_or_prose_is_not_a_recorded_first_move(text: str) -> None:
    assert arm_trace.first_move_source(text) == ""


def test_a_bold_or_fenced_field_still_parses() -> None:
    assert arm_trace.first_move_source("**First move:** `make search TERM=card`\n") == "field"
    assert arm_trace.first_move_source("```\nFirst move: ls\n```\n") == "field"
    assert arm_trace.first_move_source("```First move: ls -la```\n") == "field"


def test_a_placeholder_followed_by_a_real_field_is_scored_by_the_real_one() -> None:
    text = "First move: <command>\n\n…\n\nFirst move: git grep -n card\n"
    assert arm_trace.first_move_record(text) == ("field", False)


def test_old_heading_and_log_row_are_the_fallback() -> None:
    heading = "## First thing I tried (recorded before anything was tidied)\n\nI ran `ls -la`.\n"
    assert arm_trace.first_move_source(heading) == "legacy heading"
    log = '## LOG\n\n```jsonl\n{"t": "~10:00", "cmd": "make find", "why": "first look"}\n```\n'
    assert arm_trace.first_move_source(log) == "legacy LOG row"


@pytest.mark.parametrize(
    "value",
    [
        "read /tmp/x.md",
        "read `/Users/dkat/.../blind-22.md`",
        "cat /tmp/x.md",
        "ls -la",
        "find . -maxdepth 2",
    ],
)
def test_read_the_brief_and_probes_are_records_but_not_discoveries(value: str) -> None:
    text = f"First move: {value}\n"
    source, no_command, _credited = arm_trace.first_move_detail(text)
    assert (source, no_command) == ("field", False)
    assert arm_trace.mentions(text, arm_trace.scoped_prefixes()) == []
    trace = arm_trace.LaneTrace(
        "blind-21",
        "lane/blind-21",
        True,
        1,
        ("evidence/blind-21.md",),
        True,
        (),
        (),
        "field",
        False,
        value,
    )
    assert trace.scorable
    assert trace.status == "scored: not discovered"


def test_render_prints_the_credited_command_beside_its_source() -> None:
    trace = arm_trace.LaneTrace(
        "blind-19",
        "lane/blind-19",
        True,
        1,
        ("evidence/blind-19.md",),
        True,
        (),
        (),
        "field",
        False,
        "git grep -n card",
    )
    out = arm_trace.render([trace], "land/final5")
    assert "yes (field: git grep -n card)" in out


def test_a_heading_with_prose_and_no_command_is_unscorable() -> None:
    text = "## First move\n\nI looked around and read a few files.\n"
    source, no_command = arm_trace.first_move_record(text)
    assert source == ""
    assert no_command is True
    trace = arm_trace.LaneTrace(
        "blind-98",
        "lane/blind-98",
        True,
        1,
        ("evidence/blind-98.md",),
        False,
        (),
        (),
        no_command=True,
    )
    assert not trace.scorable
    assert trace.status == "unscorable: no command in the record"


def test_trace_reads_the_field_and_the_old_worklog_path(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    files = {
        "evidence/blind-19.md": "First move: git grep -n card\n",
        "evidence/worklogs/lanes/blind-20.md": "## First thing I tried\n\nI ran `ls -la`.\n",
    }

    def fake_git(*args: str) -> tuple[int, str]:
        if args[0] == "show":
            text = files.get(args[1].split(":", 1)[1])
            return (0, text) if text is not None else (1, "")
        if args[0] == "merge-base":
            return 0, "abc\n"
        if args[0] == "rev-list":
            return 0, "1\n"
        return 0, ""

    monkeypatch.setattr(arm_trace, "git", fake_git)
    new = arm_trace.trace("blind-19", "land/final5")
    old = arm_trace.trace("blind-20", "land/final5")
    assert (new.commits, new.evidence_paths, new.first_move_source, new.status) == (
        1,
        ("evidence/blind-19.md",),
        "field",
        "scored: not discovered",
    )
    assert old.evidence_paths == ("evidence/worklogs/lanes/blind-20.md",)
    assert old.first_move_source == "legacy heading"
    assert old.scorable


def test_a_lane_on_the_tip_has_zero_commits_under_an_old_base(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`--base 2dbcb8e37` gave blind-18 six landed commits; anchor merge-base(land/final5)."""
    calls: list[tuple[str, ...]] = []

    def fake_git(*args: str) -> tuple[int, str]:
        calls.append(args)
        if args[:2] == ("rev-parse", "--verify"):
            return (1, "") if args[-1].startswith("origin/") else (0, "")
        if args[0] == "show":
            return 1, ""
        if args[0] == "merge-base":
            return 0, "ffff\n"
        if args[0] == "rev-list":
            return 0, "0\n"
        return 0, ""

    monkeypatch.setattr(arm_trace, "git", fake_git)
    got = arm_trace.trace("blind-18", "2dbcb8e37")
    assert got.commits == 0
    assert got.diff_hits == ()
    assert got.status == "unscorable: no commits and no first-move record"
    assert ("merge-base", "land/final5", "lane/blind-18") in calls
    assert not any(call[:2] == ("merge-base", "2dbcb8e37") for call in calls)
    assert any("ffff..lane/blind-18" in call for call in calls for arg in call)


def test_origin_land_final5_wins_over_a_stale_local_ref(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, ...]] = []

    def fake_git(*args: str) -> tuple[int, str]:
        calls.append(args)
        if args[:2] == ("rev-parse", "--verify"):
            ref = args[-1]
            if ref.startswith("origin/"):
                return 0, ""
            if ref.startswith("land/final5"):
                return 1, ""
            return 0, ""
        if args[0] == "merge-base":
            return 0, "ffff\n"
        if args[0] == "rev-list":
            return 0, "0\n"
        if args[0] == "show":
            return 1, ""
        return 0, ""

    monkeypatch.setattr(arm_trace, "git", fake_git)
    got = arm_trace.trace("blind-94", "2dbcb8e37")
    assert got.commits == 0
    assert ("merge-base", "origin/land/final5", "lane/blind-94") in calls
    assert not any(call[:2] == ("merge-base", "land/final5") for call in calls)


def test_render_names_the_anchor_used_and_a_fallback_base() -> None:
    used = arm_trace.render([], "2dbcb8e37", anchor="origin/land/final5")
    assert "anchor: merge-base(branch, origin/land/final5)" in used
    assert "--base 2dbcb8e37 ignored" in used
    fallback = arm_trace.render([], "2dbcb8e37", anchor="2dbcb8e37", fallback=True)
    assert "fallback --base" in fallback


def test_the_missing_harness_verbs_count_as_discovery() -> None:
    prefixes = arm_trace.scoped_prefixes()
    for verb in ("tip-audit", "reds", "selftest", "search", "brief-check", "reachable"):
        assert f"make {verb}" in prefixes
    record = "First move: make tip-audit\n"
    assert arm_trace.mentions(record, prefixes) == ["make tip-audit"]


def test_render_names_every_unscorable_lane_with_its_reason() -> None:
    traces = [
        arm_trace.LaneTrace(
            "blind-13",
            "lane/blind-13",
            True,
            1,
            ("evidence/blind-13.md",),
            True,
            (),
            (),
            "field",
        ),
        arm_trace.LaneTrace("blind-14", "lane/blind-14", True, 1, (), False, (), (), ""),
        arm_trace.LaneTrace("blind-18", "lane/blind-18", True, 0, (), False, (), (), ""),
    ]
    out = arm_trace.render(traces, "land/final5")
    assert "discovery: 0 of 1 scorable lane(s) discovered" in out
    assert "unscorable: blind-14 (no first-move record (diff names no scoped tool)), " in out
    assert "blind-18 (no commits and no first-move record)" in out


def test_the_cli_validates_the_resolved_origin_first_anchor(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A detached checkout has only `origin/land/final5`; the default `--base` is a fallback."""

    def fake_git(*args: str) -> tuple[int, str]:
        if args[:2] == ("rev-parse", "--verify") and args[-1].startswith("origin/"):
            return 0, ""
        if args[0] in ("rev-parse", "show-ref"):
            return 1, ""
        if args[0] == "merge-base":
            return 0, "ffff\n"
        return 0, "" if args[0] != "rev-list" else "0\n"

    monkeypatch.setattr(arm_trace, "git", fake_git)
    assert arm_trace.main(["--lanes", "blind-1"]) == 0
    out = capsys.readouterr().out
    assert "anchor: merge-base(branch, origin/land/final5)" in out
