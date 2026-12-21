"""Falsifiers for the claim register: every mechanism is shown failing before it is shown passing.

Five things here could each look right and be useless:
1. **A row with no confidence** — it would score as 0 or be skipped, and an unscored prediction is a
   sentence. `test_a_claim_with_no_confidence_is_a_defect`.
   an edited outcome — if `--judge` rewrote the prediction line, a reader could not tell what was
   predicted before the result was known. Byte-compared here, not trusted.
3. **A retro-fitted claim** — written after its implementing commit is a story. Both directions are
   proven: red without `backfilled`, green with it, and the backfilled row is *quarantined* from the
   calibration sentence rather than merely tolerated.
4. **An absent target read as a pass** — a forward claim whose artifact does not exist is
   guard-inactive, and must say so.
5. **Silence read as a pass** — an expired claim with no outcome scores failed.

Only synthetic registers in `tmp_path`; one real `git init` where the retro-fit guard needs commits.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

BIN = Path(__file__).resolve().parents[1] / "bin"
sys.path.append(str(BIN))

import claims  # noqa: E402

TODAY = "2026-12-14"


def row(ident: str = "c1", **over: object) -> dict:
    base: dict[str, object] = {
        "id": ident,
        "lane": "lane-a",
        "claim": "the thing happens",
        "predicted": {"effect": "it happens", "confidence": 0.8},
        "falsifier": "a run where it does not happen",
        "owner": "lane-a",
        "implements": [],
        "written": "2026-12-14T10:00Z",
        "expires": "2026-12-21",
        "outcome": None,
    }
    base.update(over)
    return base


def write(path: Path, *rows: dict) -> Path:
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return path


def run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, str]:
    code = claims.main(list(argv))
    captured = capsys.readouterr()
    return code, captured.out + captured.err


# --- 1. confidence is required ----------------------------------------------------------------


def test_a_claim_with_no_confidence_is_a_defect(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A prediction without a number cannot be scored; a default of 0.5 would invent one."""
    path = write(tmp_path / "c.jsonl", row("no-conf", predicted={"effect": "it happens"}))
    code, out = run(capsys, "--file", str(path), "--check")
    assert code == claims.EXIT_RED
    assert "no-confidence" in out
    write(path, row("no-conf"))
    assert run(capsys, "--file", str(path), "--check")[0] == claims.EXIT_OK


def test_a_confidence_outside_0_to_1_is_a_defect(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = write(tmp_path / "c.jsonl", row("wild", predicted={"effect": "x", "confidence": 1.4}))
    assert run(capsys, "--file", str(path), "--check")[0] == claims.EXIT_RED


# --- 2. the outcome is appended, never edited -------------------------------------------------


def test_judge_appends_and_leaves_the_prediction_byte_identical(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The whole point: what was predicted is still readable after the result is known."""
    path = write(tmp_path / "c.jsonl", row("c1"))
    before = path.read_text(encoding="utf-8").splitlines()
    code, out = run(
        capsys, "--file", str(path), "--judge", "c1=held", "--evidence", "evidence/x.json"
    )
    after = path.read_text(encoding="utf-8").splitlines()
    assert code == claims.EXIT_OK and "appended outcome held" in out
    assert after[: len(before)] == before, "the prediction row was rewritten"
    assert len(after) == len(before) + 1
    outcome = json.loads(after[-1])
    assert outcome["outcome_of"] == "c1" and outcome["verdict"] == "held"
    assert outcome["evidence"] == "evidence/x.json" and outcome["judged"].endswith("Z")


def test_judge_refuses_an_outcome_with_no_evidence_pointer(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """An outcome with no evidence pointer is the story the register exists to prevent."""
    path = write(tmp_path / "c.jsonl", row("c1"))
    assert run(capsys, "--file", str(path), "--judge", "c1=held")[0] == claims.EXIT_USAGE
    assert len(path.read_text(encoding="utf-8").splitlines()) == 1


def test_judge_refuses_an_unknown_id_and_a_bad_verdict(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = write(tmp_path / "c.jsonl", row("c1"))
    assert (
        run(capsys, "--file", str(path), "--judge", "nope=held", "--evidence", "e")[0]
        == claims.EXIT_USAGE
    )
    assert (
        run(capsys, "--file", str(path), "--judge", "c1=maybe", "--evidence", "e")[0]
        == claims.EXIT_USAGE
    )


# --- 3. the retro-fit guard -------------------------------------------------------------------


def commit(path: Path, text: str, when: str) -> None:
    """One commit in a throwaway repo, dated by us so the guard has something to compare."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    env = {
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@t",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@t",
        "GIT_AUTHOR_DATE": when,
        "GIT_COMMITTER_DATE": when,
        "PATH": "/usr/bin:/bin:/usr/local/bin",
    }
    root = path.parents[
        len(path.parents)
        - 1
        - next(i for i, p in enumerate(reversed(path.parents)) if (p / ".git").exists())
    ]
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True, env=env, capture_output=True)
    subprocess.run(
        ["git", "-C", str(root), "commit", "-qm", "impl"], check=True, env=env, capture_output=True
    )


def test_check_is_red_when_a_claim_was_written_after_the_commit_that_implemented_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A claim written after the merge is a story. Red as written, green only by declaring it."""
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, capture_output=True)
    commit(tmp_path / "thing.py", "x = 1\n", "2026-12-14T09:00:00+00:00")
    path = write(
        tmp_path / "c.jsonl",
        row("retro", implements=["thing.py"], written="2026-12-14T11:00Z"),
    )
    code, out = run(capsys, "--file", str(path), "--check")
    assert code == claims.EXIT_RED
    assert "retro-fit" in out and "thing.py@" in out
    # Declaring it quarantines the row instead of hiding the defect: green, but named.
    write(
        path,
        row(
            "retro",
            implements=["thing.py"],
            written="2026-12-14T11:00Z",
            backfilled=True,
            backfilled_because="landed before the register existed",
        ),
    )
    code, out = run(capsys, "--file", str(path), "--check")
    assert code == claims.EXIT_OK and "backfilled" in out


def test_a_claim_written_before_its_commit_is_green(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The guard must not fire on the honest order: written first, implemented second."""
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, capture_output=True)
    commit(tmp_path / "thing.py", "x = 1\n", "2026-12-14T12:00:00+00:00")
    path = write(
        tmp_path / "c.jsonl", row("early", implements=["thing.py"], written="2026-12-14T10:00Z")
    )
    assert run(capsys, "--file", str(path), "--check")[0] == claims.EXIT_OK


def test_a_register_outside_a_checkout_says_the_guard_measured_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Found by planting a register in /tmp: it read /tmp as the repo, then called every row
    forward."""
    path = write(tmp_path / "c.jsonl", row("x", implements=["thing.py"]))
    code, out = run(capsys, "--file", str(path), "--check")
    assert code == claims.EXIT_OK
    assert "NOT MEASURED" in out and "no commit could be compared" in out


def test_an_absent_target_is_guard_inactive_and_says_so(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Absence is not a pass: the row prints as forward, and the guard is named inactive."""
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, capture_output=True)
    path = write(
        tmp_path / "c.jsonl", row("future", implements=["not_yet.py"], written="2026-12-14T10:00Z")
    )
    code, out = run(capsys, "--file", str(path), "--check")
    assert code == claims.EXIT_OK
    assert "forward claim" in out and "guard is inactive" in out


# --- 4. falsifier, expiry, and the broken line ------------------------------------------------


def test_check_is_red_on_a_missing_falsifier_then_green(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = write(tmp_path / "c.jsonl", row("no-falsifier", falsifier="   "))
    code, out = run(capsys, "--file", str(path), "--check")
    assert code == claims.EXIT_RED and "no-falsifier" in out
    write(path, row("no-falsifier"))
    assert run(capsys, "--file", str(path), "--check")[0] == claims.EXIT_OK


def test_check_is_red_on_a_missing_expiry(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = write(tmp_path / "c.jsonl", row("no-expiry", expires=None))
    code, out = run(capsys, "--file", str(path), "--check")
    assert code == claims.EXIT_RED and "no-expiry" in out


def test_a_line_that_is_not_json_is_reported_not_skipped(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A silently skipped row is the failure mode: the register would count fewer claims."""
    path = tmp_path / "c.jsonl"
    path.write_text(
        '{"id":"ok","lane":"a","falsifier":"f","expires":"2026-12-21",'
        '"written":"2026-12-14T10:00Z","predicted":{"confidence":0.5}}\nnot json\n',
        encoding="utf-8",
    )
    code, out = run(capsys, "--file", str(path), "--check")
    assert code == claims.EXIT_RED and "not JSON" in out


# --- 5. expiry and silence --------------------------------------------------------------------


def test_expired_exits_1_on_a_planted_past_expiry(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = write(tmp_path / "c.jsonl", row("late", expires="2026-12-01"))
    code, out = run(capsys, "--file", str(path), "--expired", "--today", TODAY)
    assert code == claims.EXIT_RED
    assert "late" in out
    write(path, row("soon", expires="2026-12-21"))
    assert run(capsys, "--file", str(path), "--expired", "--today", TODAY)[0] == claims.EXIT_OK


def test_an_expired_claim_with_no_outcome_scores_as_failed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Silence is not a pass: confidence 0.9 with no judgement must land near Brier 0.81."""
    path = write(
        tmp_path / "c.jsonl",
        row("silent", expires="2026-12-01", predicted={"effect": "x", "confidence": 0.9}),
    )
    code, out = run(capsys, "--file", str(path), "--score", "--today", TODAY)
    assert code == claims.EXIT_OK
    assert "0.8100" in out and "scored failed" in out


# --- 6. the score -----------------------------------------------------------------------------


def test_score_prints_hit_rate_and_brier_per_lane_and_overall(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Hand-computed: lane-a 0.8 held -> 0.04, 0.6 failed -> 0.36; mean 0.20, hit 50 %."""
    path = write(
        tmp_path / "c.jsonl",
        row("a1", lane="lane-a", predicted={"effect": "x", "confidence": 0.8}),
        row("a2", lane="lane-a", predicted={"effect": "x", "confidence": 0.6}),
        row("b1", lane="lane-b", predicted={"effect": "x", "confidence": 1.0}),
        {"outcome_of": "a1", "verdict": "held", "evidence": "e1", "judged": "2026-12-14T12:00Z"},
        {"outcome_of": "a2", "verdict": "failed", "evidence": "e2", "judged": "2026-12-14T12:00Z"},
        {"outcome_of": "b1", "verdict": "held", "evidence": "e3", "judged": "2026-12-14T12:00Z"},
    )
    code, out = run(capsys, "--file", str(path), "--score", "--today", TODAY)
    assert code == claims.EXIT_OK
    lane_a = next(line for line in out.splitlines() if line.strip().startswith("lane-a"))
    assert "50%" in lane_a and "0.2000" in lane_a
    overall = next(line for line in out.splitlines() if "OVERALL" in line)
    assert "67%" in overall and "0.1333" in overall  # (0.04+0.36+0.00)/3
    assert "calibration:" in out


def test_a_backfilled_row_is_quarantined_from_the_calibration_sentence(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The number you gained by retro-fitting must not become the register's evidence."""
    path = write(
        tmp_path / "c.jsonl",
        row("late", backfilled=True, predicted={"effect": "x", "confidence": 0.95}),
        {"outcome_of": "late", "verdict": "held", "evidence": "e", "judged": "2026-12-14T12:00Z"},
    )
    code, out = run(capsys, "--file", str(path), "--score", "--today", TODAY)
    assert code == claims.EXIT_OK
    assert "QUARANTINED" in out
    sentence = next(line for line in out.splitlines() if line.startswith("calibration:"))
    assert "no calibration evidence" in sentence and "0.95" not in sentence


def test_the_last_judgement_wins(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A correction is a new row, so file order is the only authority the register needs."""
    path = write(
        tmp_path / "c.jsonl",
        row("c1"),
        {
            "outcome_of": "c1",
            "verdict": "failed",
            "evidence": "wrong",
            "judged": "2026-12-14T12:00Z",
        },
        {"outcome_of": "c1", "verdict": "held", "evidence": "right", "judged": "2026-12-14T13:00Z"},
    )
    code, out = run(capsys, "--file", str(path), "--score", "--today", TODAY)
    assert code == claims.EXIT_OK and "100%" in out


def test_a_missing_register_is_a_usage_error_not_a_green(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A gate that passes because its input is absent is the vacuum this repository refuses."""
    assert run(capsys, "--file", str(tmp_path / "absent.jsonl"))[0] == claims.EXIT_USAGE


# --- 7. one lane's rows, and nobody else's --------------------------------------------------
#
# A lane closes with a sentence about its own rows. These tests are what makes that sentence
# checkable: the filter is exact, it cannot inherit a neighbour's held claim, it is read-only, and
# a lane name that does not exist is exit 2 rather than the quiet zero that looks like a pass.


def _two_lanes(path: Path) -> Path:
    return write(
        path,
        row("mine", lane="claims", predicted={"effect": "x", "confidence": 0.8}),
        row("theirs", lane="claims-gate", predicted={"effect": "x", "confidence": 0.9}),
        {"outcome_of": "mine", "verdict": "held", "evidence": "e1", "judged": "2026-12-14T12:00Z"},
        {
            "outcome_of": "theirs",
            "verdict": "failed",
            "evidence": "e2",
            "judged": "2026-12-14T12:00Z",
        },
    )


def test_score_lane_prints_the_one_line_a_report_pastes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _two_lanes(tmp_path / "c.jsonl")
    code, out = run(capsys, "--file", str(path), "--score", "--lane", "claims", "--today", TODAY)
    assert code == claims.EXIT_OK
    assert out.splitlines()[0] == "lane/claims: 1 row, 1 held, 0 open"
    assert "theirs" not in out and "claims-gate" not in out


def test_a_neighbour_lane_is_not_this_lane(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Exact matching: `claims` must not be satisfied by `claims-gate`'s failed row, or by the
    reverse — a prefix match would let a lane quote a neighbour's outcome as its own."""
    path = _two_lanes(tmp_path / "c.jsonl")
    code, out = run(
        capsys, "--file", str(path), "--score", "--lane", "claims-gate", "--today", TODAY
    )
    assert code == claims.EXIT_OK
    assert out.splitlines()[0] == "lane/claims-gate: 1 row, 0 held, 1 failed, 0 open"


def test_an_open_row_is_counted_open_not_held(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = write(tmp_path / "c.jsonl", row("open1", lane="claims"))
    code, out = run(capsys, "--file", str(path), "--score", "--lane", "claims", "--today", TODAY)
    assert code == claims.EXIT_OK
    assert out.splitlines()[0] == "lane/claims: 1 row, 0 held, 1 open"


def test_an_expired_row_is_failed_in_the_tally_as_in_the_score(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The tally and the score must never disagree; silence is not a pass in either."""
    path = write(tmp_path / "c.jsonl", row("late", lane="claims", expires="2026-12-01"))
    code, out = run(capsys, "--file", str(path), "--score", "--lane", "claims", "--today", TODAY)
    assert code == claims.EXIT_OK
    assert out.splitlines()[0] == "lane/claims: 1 row, 0 held, 1 failed, 0 open"


def test_an_unknown_lane_is_a_usage_error_that_names_the_real_ones(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _two_lanes(tmp_path / "c.jsonl")
    code, out = run(
        capsys, "--file", str(path), "--score", "--lane", "no-such-lane", "--today", TODAY
    )
    assert code == claims.EXIT_USAGE
    assert "claims-gate" in out and "claims" in out


def test_lane_without_check_or_score_is_refused_rather_than_a_silent_no_op(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _two_lanes(tmp_path / "c.jsonl")
    code, out = run(capsys, "--file", str(path), "--lane", "claims", "--today", TODAY)
    assert code == claims.EXIT_USAGE
    assert "with neither it would print nothing" in out


def test_check_lane_ignores_a_defect_owned_by_another_lane(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = write(
        tmp_path / "c.jsonl",
        row("mine", lane="claims"),
        row("theirs", lane="claims-gate", falsifier=""),
    )
    assert run(capsys, "--file", str(path), "--check")[0] == claims.EXIT_RED
    code, out = run(capsys, "--file", str(path), "--check", "--lane", "claims", "--today", TODAY)
    assert code == claims.EXIT_OK
    assert out.splitlines()[0] == "lane/claims: 1 row, 0 held, 1 open"
    assert "theirs" not in out


def test_check_lane_is_still_red_on_this_lane_s_own_defect(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = write(tmp_path / "c.jsonl", row("mine", lane="claims", falsifier=""))
    code, out = run(capsys, "--file", str(path), "--check", "--lane", "claims", "--today", TODAY)
    assert code == claims.EXIT_RED and "no-falsifier" in out


def test_lane_never_writes_to_the_register(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Read-only: the lane records outcomes with `--judge`, so a report cannot be manufactured by
    reading."""
    path = _two_lanes(tmp_path / "c.jsonl")
    before = path.read_bytes()
    run(capsys, "--file", str(path), "--score", "--lane", "claims", "--today", TODAY)
    run(capsys, "--file", str(path), "--check", "--lane", "claims", "--today", TODAY)
    assert path.read_bytes() == before


# --- 8. the register prints its denominator, or says why it cannot ---------------------------
#
# The list printed `open claims (5)` and a reader took 5 for the whole register. ADR 0195: an
# instrument that prints a rate prints its denominator on the same line, and below the floor it
# prints UNKNOWN. The three absence cases are the ones that were wrong in the wild: no register, an
# empty register, and a register whose outcomes nothing ever wrote back.


def test_the_list_prints_how_many_predictions_have_an_outcome(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """0 of 2 is zero observed, and the register declares no floor: the fraction is the measurement.

    `claims` is an append-only accumulation, so no floor over its whole history is reachable by
    construction (review of `lane/denominator`, finding 4). It prints `0/2 (0.0 %) — PARTIAL`.
    """
    path = write(tmp_path / "c.jsonl", row("a"), row("b"))
    code, out = run(capsys, "--file", str(path), "--today", TODAY)
    assert code == claims.EXIT_OK
    assert "claims: resolved 0/2 (0.0 %) — PARTIAL" in out, out


def test_the_list_prints_the_rate_when_every_prediction_resolved(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = write(
        tmp_path / "c.jsonl",
        row("a"),
        {"outcome_of": "a", "verdict": "held", "evidence": "e", "judged": "2026-12-14T12:00Z"},
    )
    code, out = run(capsys, "--file", str(path), "--today", TODAY)
    assert code == claims.EXIT_OK
    assert "claims: resolved 1/1 (100.0 %)" in out, out


def test_an_empty_register_is_unknown_and_not_an_all_resolved_green(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The historical defect: `0 open (every prediction has an outcome)` over zero predictions."""
    path = write(tmp_path / "c.jsonl")
    code, out = run(capsys, "--file", str(path), "--today", TODAY)
    assert "claims: resolved 0/0 — UNKNOWN (nothing eligible)" in out, out
    assert "every prediction has an outcome" not in out, out
    assert code == claims.EXIT_USAGE


def test_a_missing_register_prints_unknown_with_its_reason_and_is_not_green(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out = run(capsys, "--file", str(tmp_path / "absent.jsonl"))
    assert code == claims.EXIT_USAGE
    assert "claims: resolved ? / ? — UNKNOWN (no register at " in out, out
