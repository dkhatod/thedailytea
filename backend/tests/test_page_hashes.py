"""Did this composition change a page? Three cheap nights, hashed, in seconds.

The question every layout lane asks — pruning candidates, memoising steps, the settle pin — used
to cost a 430-520 s compose of thirty captured days. Here it costs seconds: three cheap captures
are composed through the product's own composer and compared to the baseline beside this file
(`page_hashes.json`).

**The recipe.** `sha256(json.dumps(plan.model_dump(mode="json"), sort_keys=True))` for each
`(day, frame, style)`, where the plan is the one the compose service stores in an edition row
(`services.curated_compose.compose_plans`) - never the wall clock. Proved a function of the plan
and not of the process: `watching-2026-11-15` printed one hash per frame under three
`PYTHONHASHSEED`s, and `quiet-2026-11-10` hashed the same alone and after its neighbours.

**The three cheap days.** `quiet-2026-11-10` (6.8 kB), `nopictures-2026-11-13` (38 kB) and
`watching-2026-11-15` (37 kB) from the owner's `harness-local/corpus/real/`; measured 0.5, 0.8 and
1.5 s each for both frames. The heavy nights stay in `test_curated_page_compositions.py`, which
keys their pages per desk; this gate is the whole plan of the cheap ones.

**A red names the day, the frame, and the first path that moved** — `pages[2]` with the desk it
prints, or `scale_step`, `reading_order`, `findings` — and then what to do: if the change is
intended, run `uv run python scripts/page_hashes.py --write` and say why in the commit, because
that diff is the record of a design decision (ADR-0121 §"the page negotiates with its material").
If it is not intended, you have the defect before pushing.

**Re-pinned 19 December 2026** (lane `curated-oracles-repin-1`, audit cluster 1): the
template-wins fix (`curated-template-wins-fix-1`, ADR-0088 amendment 38) restored the six
cheap-day plans to their pre-`d8aec9326` pages. Composed at `1b1fd36b5`, every page, ledger,
reading-order and score digest equals this baseline's; the one leaf that moved per plan is
`findings[i].params.tried`. The baseline predates `4da91b33b` (ADR-0088 amendment 39), which
composes only the default arrangement map and keeps the declined offers in the allowance
denominator, so `tried` no longer names the declined offer. Only that `findings` digest is
re-pinned; the page assertions are unchanged.

**Re-pinned 19 December 2026** (lane `curated-phone-layout-truth-1-pass2`):
`COLOPHON_FOOT_AIR_PX` 26 -> 12 in `furniture/colophon.py`
(`docs/composition-engine-decisions.md`) let the colophon's next owners row fit column 1
instead of spilling onto a nearly empty page. Three of six plans moved:
`quiet-2026-11-10` a4 `pages[2]` colophon (4 -> 3 pages, `reading_order`),
`watching-2026-11-15` a4 `pages[6]` colophon, and `watching-2026-11-15` phone `pages[8]` and
`pages[9]` colophon (`reading_order`). Every moved primitive sits on a colophon page; the
oracles repin's findings-only `tried` digests are unchanged.

A machine without the owner's corpus skips with one stated reason (`private_study.py`'s rule). A
missing baseline is never a skip: `--check` exits 2 and this file fails, because a baseline that is
not there cannot pass.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts import page_hashes  # noqa: E402

#: The one stated reason. `harness-local/` is the owner's scratch and no worktree carries it.
REASON = "the measured corpus is absent; harness-local/corpus is not carried by a worktree"

#: The instruction a red carries, so the next reader does not have to find this file.
NEXT = (
    "if the change is intended: uv run python scripts/page_hashes.py --write, and say why in the "
    "commit; if not: this is the defect, and it is not yet pushed"
)


def _page(desk: str, *, reason: str = "") -> dict[str, Any]:
    """One page as the plan dumps it: what a page-level hash is over."""
    return {"n": 1, "desk": desk, "role": desk, "primitives": [], "finding": reason}


def _one(scale_step: float, page: dict[str, Any]) -> dict[str, Any]:
    """One plan dump, small enough to say what moved without the engine."""
    return {"scale_step": scale_step, "pages": [_page("cover"), page], "findings": []}


# --------------------------------------------------------------- nothing to compare is not a pass


def test_a_missing_baseline_exits_two_and_names_the_command(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A baseline that is not there is a gap, not a green: exit 2, and say what writes one."""
    code = page_hashes.main(["--check", "--manifest", str(tmp_path / "absent.json")])
    said = capsys.readouterr()
    assert code == 2, f"a missing baseline exited {code}, not 2"
    assert "--write" in said.err, f"the exit said {said.err!r}, which names no command"


def test_a_baseline_from_another_recipe_is_a_gap(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A file written by another recipe is a gap too: every page would look changed, none is."""
    other = tmp_path / "other.json"
    other.write_text('{"recipe": "md5 of the wall clock", "plans": {}}')
    code = page_hashes.main(["--check", "--manifest", str(other)])
    assert code == 2, f"a foreign recipe exited {code}, not 2"
    assert page_hashes.RECIPE in capsys.readouterr().err


def test_a_frame_the_style_does_not_draw_is_a_gap_not_a_crash(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A typo'd `--frames` exits 2 naming the frames it could draw; a crash would read as red."""
    from app.curated.probes.review import CORPUS

    if not (CORPUS / f"{page_hashes.CHEAP_DAYS[0]}.json").is_file():
        pytest.skip(REASON)

    code = page_hashes.main(["--check", "--days", page_hashes.CHEAP_DAYS[0], "--frames", "a5"])

    said = capsys.readouterr()
    assert code == 2, f"an unknown frame exited {code}, not 2"
    assert "no frame" in said.err and "a4" in said.err, said.err


# ------------------------------------------------------------------ what a red says


def test_a_changed_plan_names_the_day_frame_and_first_path() -> None:
    """The diagnosis: the day, the frame, and the path that moved first, not just "differs"."""
    key = ("watching-2026-11-15", "a4", "magazine")
    want = page_hashes.fingerprint_of(_one(1.0, _page("news")))
    got = page_hashes.fingerprint_of(_one(1.25, _page("news", reason="fit.squeezed")))

    changes = page_hashes.compare({key: want}, {key: got})

    assert len(changes) == 1, f"one moved plan reported {changes}"
    said = str(changes[0])
    assert said.startswith("watching-2026-11-15 a4 magazine"), said
    assert "pages[1] (news)" in said, f"the message names no page: {said}"
    assert "scale_step" in said, f"the message names no field: {said}"
    assert "findings" not in said, f"a field that did not move is named: {said}"


def test_an_entry_added_or_removed_is_named() -> None:
    """A frame or day that stops composing is a change too, and says which."""
    key = ("quiet-2026-11-10", "phone", "magazine")
    fingerprint = page_hashes.fingerprint_of(_one(1.0, _page("news")))

    added = page_hashes.compare({}, {key: fingerprint})
    removed = page_hashes.compare({key: fingerprint}, {})

    assert [str(one) for one in added] == ["quiet-2026-11-10 phone magazine: added"], added
    assert [str(one) for one in removed] == ["quiet-2026-11-10 phone magazine: removed"], removed


# ------------------------------------------------------------------ the gate itself


def test_the_three_cheap_days_still_hash_to_their_baseline() -> None:
    """The golden-hash gate: any composition change is deliberate, or this is red and names it."""
    from app.curated.probes.review import CORPUS

    absent = [day for day in page_hashes.CHEAP_DAYS if not (CORPUS / f"{day}.json").is_file()]
    if absent:
        pytest.skip(f"{REASON} (absent: {', '.join(absent)} in {CORPUS})")

    checked = page_hashes.check()

    assert checked.plans, "the check compared no plan, so its green measured nothing"
    assert not checked.changes, (
        "a page changed:\n" + "\n".join(str(one) for one in checked.changes) + "\n" + NEXT
    )


def _written(path: Path, entries: dict[tuple[str, str, str], dict[str, Any]]) -> None:
    """A baseline as the writer stores it, from explicit fingerprints."""
    plans: dict[str, Any] = {}
    for (day, frame, style), fingerprint in entries.items():
        plans.setdefault(day, {}).setdefault(frame, {})[style] = fingerprint
    path.write_text(json.dumps({"recipe": page_hashes.RECIPE, "plans": plans}))


def test_a_partial_write_preserves_untouched_plan_keys(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`--frames a4 --write` must not drop a measured day's phone plan."""
    quiet, watching = "quiet-2026-11-10", "watching-2026-11-15"
    a4 = page_hashes.fingerprint_of(_one(1.0, _page("news")))
    phone = page_hashes.fingerprint_of(_one(1.0, _page("body")))
    moved_a4 = page_hashes.fingerprint_of(_one(1.25, _page("news")))
    other = page_hashes.fingerprint_of(_one(1.0, _page("cover")))
    path = tmp_path / "page_hashes.json"
    _written(
        path,
        {
            (quiet, "a4", "magazine"): a4,
            (quiet, "phone", "magazine"): phone,
            (watching, "a4", "magazine"): other,
        },
    )
    monkeypatch.setattr(
        page_hashes, "measure", lambda days, **kw: {(quiet, "a4", "magazine"): moved_a4}
    )

    code = page_hashes.main(["--write", "--frames", "a4", "--manifest", str(path)])

    assert code == 0, code
    got = page_hashes.read_manifest(path)
    assert got[(quiet, "phone", "magazine")] == phone, "the partial write dropped the phone plan"
    assert got[(watching, "a4", "magazine")] == other
    assert got[(quiet, "a4", "magazine")] == moved_a4


def test_a_full_write_still_replaces_plans_no_longer_composed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A full write is regeneration: a plan the tree no longer composes leaves the baseline."""
    quiet, watching = "quiet-2026-11-10", "watching-2026-11-15"
    a4 = page_hashes.fingerprint_of(_one(1.0, _page("news")))
    phone = page_hashes.fingerprint_of(_one(1.0, _page("body")))
    other = page_hashes.fingerprint_of(_one(1.0, _page("cover")))
    path = tmp_path / "page_hashes.json"
    _written(
        path,
        {
            (quiet, "a4", "magazine"): a4,
            (quiet, "phone", "magazine"): phone,
            (watching, "a4", "magazine"): other,
        },
    )
    monkeypatch.setattr(
        page_hashes,
        "measure",
        lambda days, **kw: {
            (quiet, "a4", "magazine"): a4,
            (watching, "a4", "magazine"): other,
        },
    )

    code = page_hashes.main(["--write", "--manifest", str(path)])

    assert code == 0, code
    got = page_hashes.read_manifest(path)
    assert (quiet, "phone", "magazine") not in got, "a full write kept a stale plan"


def test_a_partial_write_without_a_baseline_refuses_before_composing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Nothing to preserve is a refusal, not a silent baseline of only the named subset."""
    called: list[object] = []
    monkeypatch.setattr(page_hashes, "measure", lambda *a, **kw: called.append(a) or {})
    path = tmp_path / "absent.json"

    code = page_hashes.main(["--write", "--days", "quiet-2026-11-10", "--manifest", str(path)])

    said = capsys.readouterr()
    assert code == 2, (code, said.err)
    assert "--write" in said.err and "baseline" in said.err, said.err
    assert not called, "it composed before refusing a partial write with nothing to preserve"
    assert not path.exists()


def test_a_partial_write_refuses_a_foreign_manifest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A file from another recipe cannot be merged into, so a partial write leaves it alone."""
    path = tmp_path / "foreign.json"
    path.write_text('{"recipe": "md5 of the wall clock", "plans": {}}')
    before = path.read_text()
    called: list[object] = []
    monkeypatch.setattr(page_hashes, "measure", lambda *a, **kw: called.append(a) or {})

    code = page_hashes.main(["--write", "--frames", "a4", "--manifest", str(path)])

    said = capsys.readouterr()
    assert code == 2, (code, said.err)
    assert page_hashes.RECIPE in said.err
    assert not called, "it composed over a manifest it could not preserve"
    assert path.read_text() == before


def test_a_partial_write_refuses_a_non_object_manifest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Valid JSON that is not the baseline's object shape is a gap, not an AttributeError crash."""
    path = tmp_path / "malformed.json"
    path.write_text(json.dumps([page_hashes.RECIPE]))
    before = path.read_text()
    called: list[object] = []
    monkeypatch.setattr(page_hashes, "measure", lambda *a, **kw: called.append(a) or {})

    code = page_hashes.main(["--write", "--frames", "a4", "--manifest", str(path)])

    said = capsys.readouterr()
    assert code == 2, (code, said.err)
    assert "Traceback" not in said.err, said.err
    assert "--write" in said.err and "JSON object" in said.err, said.err
    assert not called, "it composed over a malformed manifest"
    assert path.read_text() == before


def test_a_partial_write_refuses_a_non_object_plans_table(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "malformed-plans.json"
    path.write_text(json.dumps({"recipe": page_hashes.RECIPE, "plans": []}))
    before = path.read_text()
    called: list[object] = []
    monkeypatch.setattr(page_hashes, "measure", lambda *a, **kw: called.append(a) or {})

    code = page_hashes.main(["--write", "--frames", "a4", "--manifest", str(path)])

    said = capsys.readouterr()
    assert code == 2, (code, said.err)
    assert "Traceback" not in said.err, said.err
    assert "--write" in said.err and "plans" in said.err, said.err
    assert not called, "it composed over a malformed plans table"
    assert path.read_text() == before


def test_a_full_write_drops_a_stale_whole_day_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A full write regenerates the default cheap days, so a retired whole-day key leaves."""
    cheap, stale = page_hashes.CHEAP_DAYS[0], "retired-2020-01-01"
    one = page_hashes.fingerprint_of(_one(1.0, _page("news")))
    path = tmp_path / "page_hashes.json"
    _written(
        path,
        {
            (stale, "a4", "magazine"): one,
            (cheap, "a4", "magazine"): one,
        },
    )
    seen: list[tuple[str, ...]] = []
    monkeypatch.setattr(
        page_hashes,
        "measure",
        lambda days, **kw: seen.append(tuple(days)) or {(cheap, "a4", "magazine"): one},
    )

    code = page_hashes.main(["--write", "--manifest", str(path)])

    assert code == 0, code
    assert seen == [page_hashes.CHEAP_DAYS], seen
    got = page_hashes.read_manifest(path)
    assert (stale, "a4", "magazine") not in got, "a full write kept a stale whole-day key"
    assert got[(cheap, "a4", "magazine")] == one


def test_a_red_lists_every_moved_page_and_page_additions_removals() -> None:
    """The reviewable diff names every moved page, plus pages and desks added or removed."""
    key = ("watching-2026-11-15", "a4", "magazine")
    want = page_hashes.fingerprint_of(
        {
            "scale_step": 1.0,
            "pages": [_page("cover"), _page("news"), _page("body")],
            "findings": [],
        }
    )
    got = page_hashes.fingerprint_of(
        {
            "scale_step": 1.0,
            "pages": [
                _page("cover"),
                _page("news", reason="fit.squeezed"),
                _page("body", reason="fit.squeezed"),
            ],
            "findings": [],
        }
    )

    said = str(page_hashes.compare({key: want}, {key: got})[0])
    assert "pages[1] (news)" in said and "pages[2] (body)" in said, said
    assert "scale_step" not in said and "findings" not in said, said

    smaller = page_hashes.fingerprint_of(_one(1.0, _page("news")))
    larger = page_hashes.fingerprint_of(
        {
            "scale_step": 1.0,
            "pages": [_page("cover"), _page("news"), _page("local")],
            "findings": [],
        }
    )
    added = str(page_hashes.compare({key: smaller}, {key: larger})[0])
    assert "pages[2] (local) added" in added, added
    assert "pages (2 -> 3)" in added, added
    assert "desks added: local" in added, added
    removed = str(page_hashes.compare({key: larger}, {key: smaller})[0])
    assert "pages[2] (local) removed" in removed, removed
    assert "pages (3 -> 2)" in removed, removed
    assert "desks removed: local" in removed, removed


def test_pages_are_compared_by_desk_ordinal_so_another_desk_s_insertion_does_not_cascade() -> None:
    """One desk's new page is named as added; unchanged pages after it are not accused."""
    key = ("quiet-2026-11-10", "a4", "magazine")
    want = page_hashes.fingerprint_of(
        {
            "scale_step": 1.0,
            "pages": [_page("cover"), _page("news"), _page("body")],
            "findings": [],
        }
    )
    got = page_hashes.fingerprint_of(
        {
            "scale_step": 1.0,
            "pages": [_page("cover"), _page("news"), _page("local"), _page("body")],
            "findings": [],
        }
    )

    said = str(page_hashes.compare({key: want}, {key: got})[0])
    assert "pages[2] (local) added" in said, said
    assert "(news)" not in said and "(body)" not in said, said


def test_the_baseline_covers_the_three_cheap_days_in_every_frame() -> None:
    """The baseline measured something: every cheap day, every frame the style declares."""
    from app.curated.styles import load_style

    entries = page_hashes.read_manifest(page_hashes.MANIFEST)
    frames = tuple(frame.frame_id for frame in load_style().frames)

    assert {day for day, _, _ in entries} == set(page_hashes.CHEAP_DAYS), sorted(entries)
    assert {frame for _, frame, _ in entries} == set(frames), sorted(entries)
    assert all(len(one["sha256"]) == 64 for one in entries.values()), sorted(entries)
