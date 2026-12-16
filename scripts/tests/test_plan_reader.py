"""Two readers, and the one thing they may never do: print a number nobody measured.

`make judge` and `make cover` exist so that a question about a plan a compose already wrote costs
a read instead of 90-180 s. That economy is only worth having if the answer can be trusted, so the
falsifiers here are aimed at the failure that looks like success: a `0` where the plan carried
nothing, a rung read off the wrong frame, a band invented for a front that never had one, a
stale paper with no label. Each test names the mistake, and the last one proves the numbers are
the engine's own `engine_ab_space.spaces` rather than a second derivation that would drift from
it the first time the critic changed.

The fixture is a real `PagePlan` dumped to JSON — the same shape `compose_days.write_bundle`
writes — because a hand-written dict would pass tests the contract rejects.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS / "probes"))
sys.path.insert(0, str(SCRIPTS / "edition_reel"))
sys.path.insert(0, str(SCRIPTS.parent / "backend"))

import cover  # noqa: E402  # pyrefly: ignore[missing-import]
import judge  # noqa: E402  # pyrefly: ignore[missing-import]
import plan_reader  # noqa: E402  # pyrefly: ignore[missing-import]
from compose_days import file_sha256, input_key  # noqa: E402  # pyrefly: ignore[missing-import]
from engine_ab_space import spaces  # noqa: E402  # pyrefly: ignore[missing-import]

from app.curated.contracts.page_plan import (  # noqa: E402
    Page,
    PagePlan,
    Palette,
    Primitive,
    Provenance,
)

PALETTE = Palette(
    stock="#f2eee4", accent="#87420a", paper="#f7f4ec", ink="#1b221f", chalk="#f4f1e8",
    soft="#8a867c",
)  # fmt: skip
FRONT = {
    "kind": "layout",
    "code": "layout.cover.type_led",
    "params": {"family": "sections", "step": 64, "bands": 1, "band_px": 53, "deck": "summary"},
}
PICTURED = {"kind": "layout", "code": "cover.picture_choice", "params": {"item": "an-item"}}


def box(y: int, height: int = 100) -> Primitive:
    """A drawn box: any primitive's box is ink, and a rule needs no lines to be one."""
    return Primitive(type="rule", x_px=40, y_px=y, w_px=300, h_px=height, role="rule")


def plan_json(
    *,
    frame: str = "a4",
    edition: str = "day-2026-12-01",
    findings: list[dict[str, Any]] | None = None,
    badness: float | None = 12.5,
    middle: int = 400,
    pages: int = 2,
) -> dict[str, object]:
    """A plan as `write_bundle` stores it: the contract's own dump, in JSON."""
    body = [
        Page(n=1, role="cover", slack_px=0, primitives=[box(56, 83), box(405, 80)]),
        Page(n=2, role="body", slack_px=41, primitives=[box(100), box(middle)]),
    ][:pages]
    plan = PagePlan(
        schema_version="12",
        edition_id=edition,
        frame_id=frame,
        provenance=Provenance(
            engine="curated",
            engine_version="1",
            style_name="magazine",
            style_version="1",
            contract_versions={"page_plan": "12"},
        ),
        palette=PALETTE,
        pages=body,
        badness=badness,
        findings=[] if findings is None else findings,
    )
    stored = plan.model_dump(mode="json")
    if findings is None:
        stored.pop("findings")
    return stored


def written(tmp_path: Path, plan: dict[str, object], name: str = "day-2026-12-01-a4.json") -> Path:
    """The plan on disk, which is the only input either reader may have."""
    path = tmp_path / name
    path.write_text(json.dumps(plan))
    return path


def bundle(*frames: tuple[str, dict[str, object]]) -> dict[str, object]:
    """A station bundle: the frame files with the critic's report beside them."""
    return {
        "kind": "real",
        "date": "2026-12-01",
        "edition_id": "day-2026-12-01",
        "frames": [
            {
                "frame": {"frame_id": frame},
                "plan": plan,
                "report": {
                    "edition_id": "day-2026-12-01",
                    "pages": len(plan["pages"]),  # type: ignore[arg-type]
                    "badness": plan.get("badness"),
                    "findings": 7,
                    "by_rule": {"slack": 4, "type": 3},
                    "by_page": {"1": 0.5, "2": 61.0},
                    "worst_page": 2,
                },
            }
            for frame, plan in frames
        ],
    }


def _row(printed: str, page: str) -> list[str]:
    """The table row for one page, as cells: spacing is a formatter's business, not a test's."""
    found = [
        line.split()
        for line in printed.splitlines()
        if line.split()[:1] == [page] and len(line.split()) > 3
    ]
    assert found, f"no table row for page {page} in {printed!r}"
    return found[0]


def rung(printed: str) -> tuple[int, int, list[int]]:
    """The rung as printed: its index, how many rungs, and the ladder it indexed."""
    found = re.search(r"rung (\d+) of (\d+) \(([\d/]+)\)", printed)
    assert found, f"no rung in {printed!r}"
    return int(found.group(1)), int(found.group(2)), [int(one) for one in found.group(3).split("/")]


# ------------------------------------------------------- the judge: what the file does not carry


def test_a_plan_without_badness_is_not_measured_and_never_zero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A missing cost is absent, not free: `badness 0.0` is a claim the plan never made."""
    code = judge.main(["--plan", str(written(tmp_path, plan_json(badness=None)))])
    printed = capsys.readouterr().out
    assert "badness   NOT MEASURED" in printed
    assert "badness   0" not in printed
    assert code == 2, "a fact the plan does not carry is exit 2, so a script can see it"


def test_a_plan_without_findings_recorded_nothing_rather_than_none(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`0 findings` and `no findings field` are different facts about two different plans."""
    code = judge.main(["--plan", str(written(tmp_path, plan_json(findings=None)))])
    printed = capsys.readouterr().out
    assert "findings  NOT MEASURED" in printed
    assert "0 row(s)" not in printed
    assert code == 2


def test_an_empty_findings_list_is_measured_and_says_zero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The other half of the rule: a plan that recorded no decisions states exactly that."""
    code = judge.main(["--plan", str(written(tmp_path, plan_json(findings=[])))])
    printed = capsys.readouterr().out
    assert "findings  0 row(s)" in printed
    assert code == 0


def test_a_frame_the_style_does_not_know_is_a_reason_and_not_a_crash(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A plan from another style's frame is a plan nobody can measure here, and says so."""
    code = judge.main(["--plan", str(written(tmp_path, plan_json(frame="a5")))])
    printed = capsys.readouterr().out
    assert "NOT MEASURED" in printed
    assert "a5" in printed, "the reason names the frame it could not find"
    assert code == 2


def test_a_page_the_plan_does_not_print_is_named_and_not_silently_empty(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """An empty table under `--pages 99` reads as `page 99 is fine`, which nobody measured."""
    code = judge.main(["--plan", str(written(tmp_path, plan_json())), "--pages", "99"])
    printed = capsys.readouterr().out
    assert "asked for 99, which this plan does not print (1..2)" in printed
    assert code == 2


def test_a_plan_with_no_day_name_states_its_edition(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A bare plan carries no day: `edition showcase` is an answer, a bare NOT MEASURED is not."""
    path = written(tmp_path, plan_json(edition="showcase", findings=[FRONT]), "plan-a4.json")
    cover.main(["--plan", str(path)])
    printed = capsys.readouterr().out
    assert "day       edition showcase · frame a4" in printed
    assert "day       NOT MEASURED" not in printed


def test_the_air_numbers_are_the_engines_own_measure(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`engine_ab_space.spaces` owns foot, air and hole; a second derivation would drift."""
    plan = plan_json()
    found, why = plan_reader.air(plan)
    assert why == ""
    assert found == spaces(plan)
    judge.main(["--plan", str(written(tmp_path, plan))])
    printed = capsys.readouterr().out
    for space in found.values():
        assert f"{space.foot_px}" in printed and f"{space.hole_px}" in printed


def test_the_air_moves_when_the_page_moves(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A reader whose numbers do not follow the boxes is a template, not a measurement."""
    tight = plan_json(middle=400)
    loose = plan_json(middle=600)
    assert spaces(tight)[2].hole_px == 200
    assert spaces(loose)[2].hole_px == 400
    judge.main(["--plan", str(written(tmp_path, tight)), "--pages", "2"])
    first = _row(capsys.readouterr().out, page="2")
    judge.main(["--plan", str(written(tmp_path, loose)), "--pages", "2"])
    second = _row(capsys.readouterr().out, page="2")
    assert first[:4] == ["2", "519", "200", "200"], first
    assert second[:4] == ["2", "319", "400", "400"], second


def test_the_critic_line_is_read_when_the_file_carries_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The station bundle's report is the critic's own tally; a bare plan has none, and says so."""
    path = written(tmp_path, bundle(("a4", plan_json(findings=[]))), "day-2026-12-01.json")
    code = judge.main(["--plan", str(path)])
    with_report = capsys.readouterr().out
    assert "7 row(s) of the critic's own" in with_report
    assert "slack 4" in with_report and "worst page 2" in with_report
    assert code == 0
    judge.main(["--plan", str(written(tmp_path, plan_json()))])
    without = capsys.readouterr().out
    assert "critic    NOT MEASURED" in without


# -------------------------------------------------------- the cover: the front, and the rung


def test_the_cover_names_the_rung_and_the_band_of_a_type_front(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Step, rung and band are one line, and the rung's own ladder holds the step it names."""
    plan = plan_json(findings=[FRONT])
    code = cover.main(["--plan", str(written(tmp_path, plan)), "--frame", "a4"])
    printed = capsys.readouterr().out
    index, count, ladder = rung(printed)
    assert ladder[index - 1] == 64, f"rung {index} of {ladder} is not the step the front took"
    assert 1 <= index <= count
    assert "step 64 px" in printed
    assert "band 1 (53 px)" in printed
    assert "deck summary" in printed
    assert code == 0


def test_the_cover_prints_the_reason_row_the_colophon_prints(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The `reason` line is the plan's own row, so a lane can quote it without trusting us."""
    plan = plan_json(findings=[FRONT])
    cover.main(["--plan", str(written(tmp_path, plan)), "--frame", "a4"])
    printed = capsys.readouterr().out
    line = next(one for one in printed.splitlines() if one.startswith("reason"))
    stated = json.loads(line.partition("{")[2].rpartition("}")[0].join("{}"))
    assert stated == FRONT["params"]
    assert "layout.cover.type_led" in line


def test_a_pictured_front_says_why_it_has_no_step_and_no_band(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A still owns the page, not the type: `band 0` there would be a measurement nobody made."""
    plan = plan_json(findings=[PICTURED])
    code = cover.main(["--plan", str(written(tmp_path, plan)), "--frame", "a4"])
    printed = capsys.readouterr().out
    assert "front     NOT MEASURED" in printed
    assert "cover.picture_choice" in printed, "the reason names what the front decided instead"
    assert "band 0" not in printed
    assert code == 2


def test_a_step_off_the_ladders_own_rungs_is_not_measured(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A style edited after the plan was stored leaves a step no rung can explain."""
    plan = plan_json(findings=[{**FRONT, "params": {**FRONT["params"], "step": 63}}])
    code = cover.main(["--plan", str(written(tmp_path, plan)), "--frame", "a4"])
    printed = capsys.readouterr().out
    assert "rung NOT MEASURED" in printed
    assert "63" in printed
    assert not re.search(r"rung \d+ of", printed), "an off-ladder step still got a rung"
    assert code == 2


def test_the_phone_frame_is_read_with_its_own_ladder(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A phone is not a smaller A4: its own type table decides, so its rung may not exist at all."""
    plan = plan_json(
        frame="phone",
        findings=[{**FRONT, "params": {**FRONT["params"], "step": 30, "band_px": 3}}],
    )
    code = cover.main(["--plan", str(written(tmp_path, plan)), "--frame", "phone"])
    printed = capsys.readouterr().out
    assert "frame phone" in printed
    assert "step 30 px" in printed
    assert "band 1 (3 px)" in printed
    assert code == 0


def test_a_bundle_answers_for_the_frame_it_was_asked(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A bundle holds every frame it composed, so the frame is an argument and not a guess."""
    path = written(
        tmp_path,
        bundle(("a4", plan_json()), ("phone", plan_json(frame="phone", findings=[FRONT]))),
        "day-2026-12-01.json",
    )
    code = cover.main(["--plan", str(path), "--frame", "phone"])
    printed = capsys.readouterr().out
    assert "frame phone" in printed and "step 64 px" in printed
    assert code == 0
    refused = judge.main(["--plan", str(path)])
    assert refused == 1, "a bundle with two frames and no --frame is unreadable, not a coin toss"


def test_cover_reads_the_second_pass_when_the_cache_cannot_serve_a_picture(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The paper this tree would print is the composer's own second pass, and only that one.

    `cached_compose` composes again with `cannot_serve` when the warm picture cache holds no file
    for a picture the first pass promised (ADR-0121: the page re-negotiates to its type front
    rather than printing a frame nobody can fill). A reader that took pass one would show a front
    this tree will never draw — on `day-2026-12-01` a4 that is 40 pictured pages against the 39 it
    composes — so the resolution is a falsifier and not a nicety.
    """
    corpus, measured, cache, pictures = (tmp_path / name for name in ("c", "m", "cache", "pic"))
    for path in (corpus, measured, cache, pictures):
        path.mkdir()
    night = corpus / "day-2026-12-01.json"
    night.write_text("{}")
    monkeypatch.setattr(
        cover.page_png,
        "resolve_day",
        lambda asked: cover.page_png.Day("day-2026-12-01", corpus, measured),
    )
    monkeypatch.setattr(cover, "engine_key", lambda: "engine")
    monkeypatch.setattr(cover, "style_sha256", lambda: "style")
    monkeypatch.setattr(cover, "measured_overlay", lambda directory, name: None)
    monkeypatch.setattr(cover, "DEFAULT_COMPOSE_CACHE", cache)
    monkeypatch.setattr(cover.page_png, "PICTURE_CACHE", pictures)
    inputs: dict[str, Any] = {
        "day": "day-2026-12-01",
        "engine_sha": "engine",
        "corpus_sha256": file_sha256(night),
        "overlay_sha256": None,
        "style_sha256_value": "style",
        "desks": True,
    }
    first = cache / input_key(**inputs)
    first.mkdir()
    asked = "https://example.invalid/a.jpg"
    bundle_file = first / "day-2026-12-01.json"
    bundle_file.write_text(
        json.dumps(
            {
                "frames": [
                    {
                        "plan": {
                            "pages": [
                                {
                                    "primitives": [
                                        {"type": "picture", "src": asked},
                                    ]
                                }
                            ]
                        }
                    }
                ]
            }
        )
    )
    (first / "day-2026-12-01-a4.json").write_text(json.dumps(plan_json(findings=[PICTURED])))
    absent = cover.unserved(json.loads(bundle_file.read_text()), pictures)
    assert absent, "the picture the first pass promised is not in the warm cache"
    second = cache / input_key(**inputs, cannot_serve=absent)
    second.mkdir()
    (second / "day-2026-12-01-a4.json").write_text(json.dumps(plan_json(findings=[FRONT])))

    code = cover.main(["--day", "2026-12-01", "--frame", "a4"])
    printed = capsys.readouterr().out
    assert "the second pass" in printed
    assert "step 64 px" in printed, "the reader took pass one's pictured front"
    assert code == 0


# ------------------------------------------------------------------------ both: the ground rules


def test_one_plan_prints_the_same_bytes_twice(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Deterministic: no clock, no network, no dict order — a diff of two runs is empty."""
    path = written(tmp_path, plan_json(findings=[FRONT]))
    judge.main(["--plan", str(path), "--rule", "cover"])
    first = capsys.readouterr()
    judge.main(["--plan", str(path), "--rule", "cover"])
    second = capsys.readouterr()
    assert first.out == second.out
    cover.main(["--plan", str(path)])
    third = capsys.readouterr().out
    cover.main(["--plan", str(path)])
    assert third == capsys.readouterr().out


@pytest.mark.parametrize("content", ['{"not": "a plan"}', "[]", "{broken"])
def test_a_file_that_is_not_a_plan_is_a_clean_exit_and_not_a_traceback(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], content: str
) -> None:
    """Both readers are handed whatever a lane has; a traceback teaches that lane nothing."""
    path = tmp_path / "whatever.json"
    path.write_text(content)
    assert judge.main(["--plan", str(path)]) == 1
    said = capsys.readouterr().err
    assert said.startswith("judge: ")
    assert "exit 1" in said
    assert cover.main(["--plan", str(path)]) == 1
    assert capsys.readouterr().err.startswith("cover: ")


def test_a_plan_that_is_not_there_names_the_path_it_wanted(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The commonest failure is a typo, so the message is the corrected command."""
    missing = tmp_path / "day-2026-12-01-a4.json"
    assert judge.main(["--plan", str(missing)]) == 1
    assert str(missing) in capsys.readouterr().err
