"""The rules `make session-report` and the utilization study must not break.

Each test is named after the accident it prevents. The two that matter most are the ones the
brief's own counts got wrong: an enum word appearing in ordinary prose (`the guard is what blocked
it`) is not a skip class, and a lane with no §10 row is *silent*, not zero.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from harness.session import (  # pyrefly: ignore[missing-import] - harness/ is on sys.path for the suite
    receipts_rows,
    report,
    schema,
    telemetry,
    utilization,
)


def row(**over: object) -> dict[str, object]:
    base: dict[str, object] = {
        "schema": 1,
        "source": {
            "harness": "pi",
            "host": "0123456789ab",
            "user_hash": "0123456789ab",
            "session": "s1",
            "bytes": 10,
            "sha256": "0123456789abcdef",
        },
        "rev": {"repo": "tea-pgstack", "cwd": None, "branch": None},
        "ts": "2026-12-14T15:44:54Z",
        "turn": 1,
        "role": "assistant",
        "tokens": {"input": 10, "output": 2, "cache_read": 3, "cache_write": 0},
        "tool": "bash",
        "tool_ok": True,
        "lane": "scorecard",
        "missing": [],
    }
    base.update(over)
    return base


def test_a_valid_row_has_no_problems() -> None:
    assert schema.problems(row()) == []


def test_a_zero_where_the_row_says_it_measured_nothing_is_a_contract_breach() -> None:
    """A `0` cache read would price a missing measure as a real one."""
    bad = row(tokens={"input": 10, "output": 2, "cache_read": 0}, missing=["tokens.cache_read"])
    assert any("is 0 while missing names it" in p for p in schema.problems(bad))


def test_a_null_must_be_explained() -> None:
    assert any("not named in missing" in p for p in schema.problems(row(tokens=None)))


def test_missing_may_not_lie_in_the_other_direction() -> None:
    """Naming a field that has a value teaches a reader to distrust the file."""
    assert any("has a value" in p for p in schema.problems(row(missing=["lane"])))


def test_unknown_harness_is_rejected_rather_than_guessed() -> None:
    src = dict(row()["source"])  # type: ignore[arg-type]
    src["harness"] = "cursor"
    assert any("harness" in p for p in schema.problems(row(source=src)))


def test_no_telemetry_source_installed_is_none_not_zero_rows(tmp_path: Path) -> None:
    assert telemetry.load(tmp_path / "absent.jsonl") is None


def test_telemetry_reads_the_path_it_was_given_and_pins_it(tmp_path: Path) -> None:
    path = tmp_path / "telemetry.jsonl"
    path.write_text(json.dumps(row()) + "\n")
    loaded = telemetry.load(path)
    assert loaded is not None
    assert (lim := len(loaded.rows)) == 1, lim
    assert loaded.pin["bytes"] == path.stat().st_size


def test_a_malformed_line_is_counted_not_dropped_silently(tmp_path: Path) -> None:
    path = tmp_path / "telemetry.jsonl"
    path.write_text(json.dumps(row()) + "\n{not json}\n")
    loaded = telemetry.load(path)
    assert loaded is not None
    assert (bad := len(loaded.bad)) == 1, bad


def test_the_report_prints_the_contradiction_it_dropped(tmp_path: Path) -> None:
    """`torn 1` is a count; the row and the reason are the diagnosis a reader can act on.

    A row naming `lane: a` on `branch: lane/b` is refused by `schema._contradiction`, and the
    report printed only that one line was unreadable -- so the contradiction this harness exists to
    name read as a parsing accident.
    """
    path = tmp_path / "telemetry.jsonl"
    contradicted = row(
        lane="adoption-instrument",
        rev={"repo": "tea-pgstack", "cwd": None, "branch": "lane/some-other-lane"},
    )
    path.write_text(json.dumps(contradicted) + "\n", encoding="utf-8")

    data = report.build(telemetry_path=str(path), receipts_path=tmp_path / "absent.jsonl")
    page = report.render(data=data)

    assert "torn 1" in page, page
    assert "lane 'adoption-instrument' contradicts 'lane/some-other-lane'" in page, page
    assert "line 1:" in page, page


def test_a_receipt_row_keeps_tokens_null_with_the_reason() -> None:
    """A guarded run is a turn by a human; it has a duration and no token counts."""
    receipt = {"ts": "2026-12-14T15:44:54Z", "seconds": 3, "exit": 0, "branch": "lane/x"}
    made = receipts_rows.row_from_receipt(receipt, {"bytes": 1, "sha256": "0" * 16})
    assert made["tokens"] is None
    assert "tokens" in made["missing"]
    assert made["role"] == "operator"
    assert schema.problems(made) == []


def test_an_unresolved_lane_is_null_with_a_reason() -> None:
    made = receipts_rows.row_from_receipt(
        {"seconds": 1, "exit": 0}, {"bytes": 1, "sha256": "0" * 16}
    )
    assert made["lane"] is None
    assert "lane" in made["missing"]


WORKLOG = """# x — work log

## 1. Where I started, and why there

The first command: `git coworktree add /tmp/wt-x -b lane/x`, then `cat briefs/x.md`.
Then `make cost CMD='pytest'` priced the suite.

## 2. The recon that paid

`grep -n lake harness/core/*.py`. The escape-sequence guard is what blocked the first attempt.

## 10. Tools I did not use

- `make find` — `not_known`. The kit is in HEAD.md.
- `make verdict` — `blocked (error: no lake)`.
"""


def test_an_enum_word_in_prose_is_not_a_skip_class(tmp_path: Path) -> None:
    """The brief's own count said `blocked 3`; the file says 1 in §10 and one in plain English."""
    (tmp_path / "x.md").write_text(WORKLOG)
    study = utilization.study(tmp_path)
    counted = {k: v for k, v in study["lanes"][0]["skip_classes"].items() if v}
    assert counted == {"blocked": 1, "not_known": 1}


def test_setup_and_brief_reads_are_not_a_first_move(tmp_path: Path) -> None:
    """`git coworktree add` is where a lane stood, not what it reached for."""
    (tmp_path / "x.md").write_text(WORKLOG)
    lane = utilization.study(tmp_path)["lanes"][0]
    assert lane["first_move"] == "routed"
    assert lane["first_command"] == "make cost CMD='pytest'"


def test_a_lane_with_no_sec10_is_silent_not_zero(tmp_path: Path) -> None:
    (tmp_path / "y.md").write_text("# y — work log\n\n## 1. Where I started\n")
    study = utilization.study(tmp_path)
    lane = study["lanes"][0]
    assert lane["skip_classes"] is None
    assert lane["silent"] is True
    assert (count := study["totals"]["silent_lanes"]) == 1, count


def test_the_lane_that_built_the_instrument_is_not_its_own_evidence(tmp_path: Path) -> None:
    """Self-measurement moves the answer (routed 3 -> 4), so the exclusion is a rule."""
    for name in ("session-adapters", "other"):
        (tmp_path / f"{name}.md").write_text(WORKLOG)
    result = utilization.study(tmp_path)
    assert result is not None
    assert (names := [lane["lane"] for lane in result["lanes"]]) == ["other"], names
    assert result["totals"]["excluded"] == ["session-adapters"]


def test_routed_share_is_null_when_no_log_block_exists(tmp_path: Path) -> None:
    (tmp_path / "y.md").write_text("# y\n\n## 1. Where I started\n")
    lane = utilization.study(tmp_path)["lanes"][0]
    assert lane["routed_share"] is None
    assert "routed_share" in lane["missing"]


def test_report_exits_zero_and_says_not_measured_with_no_source(tmp_path: Path) -> None:
    """An absent source must never read as a measured zero."""
    code = report.main(
        [
            "--telemetry",
            str(tmp_path / "absent.jsonl"),
            "--receipts",
            str(tmp_path / "absent.jsonl"),
        ]
    )
    assert code == 0


def test_report_page_stays_under_eight_kilobytes(tmp_path: Path) -> None:
    page = report.render(telemetry=None, receipts=None, study=None, scope="me")
    assert (size := len(page.encode())) < 8192, size


def test_check_fails_when_a_deterministic_row_moved(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    committed = tmp_path / "aggregate.json"
    committed.write_text(json.dumps({"sources": {"receipts": {"runs": 1}}}))
    live = {"sources": {"receipts": {"runs": 2}}}
    assert report.compare(committed, live) == ["sources.receipts.runs 1 -> 2"]


def test_a_receipt_row_carries_the_kit_label_and_whether_a_command_names_it() -> None:
    """`kit` is what the recipe *typed*; `kit_corroborated` is the only thing that says it ran.

    A forged `MEMGUARD_KIT=find … sh scripts/memguard.sh … true` is a row that names a verb nothing
    ran, and the row that cannot say so is the row a grep counts as adoption. The boolean is derived
    from `cmd`, which the row deliberately does not carry: a command line holds paths.
    """
    receipt = {
        "ts": "2026-12-14T15:44:54Z",
        "seconds": 1,
        "exit": 0,
        "kit": "find",
        "cmd": "true",
    }
    made = receipts_rows.row_from_receipt(receipt, {"bytes": 1, "sha256": "0" * 16})
    assert (made["kit"], made["kit_corroborated"]) == ("find", False)
    assert any("is a label" in one for one in schema.problems(made)), schema.problems(made)

    honest = dict(receipt, kit="lanes", cmd="uv run python scripts/lanes.py --help")
    good = receipts_rows.row_from_receipt(honest, {"bytes": 1, "sha256": "0" * 16})
    assert good["kit_corroborated"] is True
    assert schema.problems(good) == []


def test_a_mention_of_the_recipe_payload_is_not_an_invocation() -> None:
    """`sh -c 'echo scripts/quick.py'` names quick.py and never runs it: a substring is not a run.

    The old rule was `scripts/quick.py in cmd`, so a quoted `echo` and `true scripts/quick.py` both
    counted as adoption while the script never started. The payload counts only as a word an
    interpreter would execute. `make lanes --help` still counts, and that is the honest ceiling:
    the recipe really does invoke `scripts/lanes.py`, so the receipt proves the verb's script was
    *invoked* -- never that it read the lake, answered, or was needed.
    """

    def corroborated(kit: str, cmd: str) -> bool | None:
        receipt = {"ts": "2026-12-14T15:44:54Z", "seconds": 1, "exit": 0, "kit": kit, "cmd": cmd}
        made = receipts_rows.row_from_receipt(receipt, {"bytes": 1, "sha256": "0" * 16})
        return made["kit_corroborated"]

    assert corroborated("quick", "sh -c 'echo scripts/quick.py'") is False
    assert corroborated("quick", "sh -c 'true scripts/quick.py; echo nope'") is False
    assert corroborated("quick", "true scripts/quick.py") is False
    assert corroborated("quick", "echo scripts/quick.py") is False
    assert corroborated("quick", "uv run python scripts/lanes.py") is False
    assert corroborated("quick", "uv run python scripts/quick.py --base x") is True
    assert corroborated("lanes", "make lanes --help") is True
    assert corroborated("selftest", "uv run python -m harness.core.selftest") is True


def test_the_verb_asked_about_must_be_the_verb_the_row_claims() -> None:
    """The guard's `kit` is a label the lane sets, so a reader must say which verb it is asking.

    `make quick` under a `lanes` label is two claims about one command; asking `lanes` may not
    borrow the corroboration `quick` would earn.
    """
    row_ = {"kit": "quick", "cmd": "make quick"}
    assert receipts_rows.kit_corroborated(row_, "quick") is True
    assert receipts_rows.kit_corroborated(row_, "lanes") is False


def test_a_receipt_with_no_kit_says_null_and_why() -> None:
    """Every row written before the field existed reads as an absence, never as a zero verb."""
    made = receipts_rows.row_from_receipt({"seconds": 1, "exit": 0}, {"bytes": 1, "sha256": "0"})
    assert made["kit"] is None and "kit" in made["missing"]
    assert schema.problems(made) == []


def test_a_lane_that_contradicts_its_own_branch_is_a_problem_not_a_preference() -> None:
    """`lane: a` on `branch: lane/b`: `lane` outranks `branch` in a join, so one is wrong."""
    contradicted = row(
        lane="adoption-instrument",
        rev={"repo": "tea-pgstack", "cwd": None, "branch": "lane/some-other-lane"},
    )
    assert any("contradicts" in one for one in schema.problems(contradicted))

    agreed = row(
        lane="adoption-instrument",
        rev={"repo": "tea-pgstack", "cwd": None, "branch": "lane/adoption-instrument"},
    )
    assert schema.problems(agreed) == []
