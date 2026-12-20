"""The rest page is a whole sheet, judged on the real nights and a lawful synthetic plate."""

from __future__ import annotations


def _compose(day: str, **restyle):
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root / "scripts/edition_reel"))
    if not (root / f"harness-local/corpus/nightly/{day}.json").is_file():
        import pytest

        pytest.skip("corpus night absent")
    from compose_days import compose_one

    result = compose_one(
        day,
        corpus_dir=root / "harness-local/corpus/nightly",
        measured_dir=root / "harness-local/corpus/measured",
        **restyle,
    )
    return result["bundle"]


def _breathing_move(bundle: dict) -> dict:
    moves = bundle["editorial"]["art"]["moves"]
    return next(one for one in moves if one["code"] == "breathing_page")


def test_dec_1_and_2_print_no_breather_or_compensating_opener() -> None:
    for day in ("day-2026-12-01", "day-2026-12-02"):
        bundle = _compose(day)
        move = _breathing_move(bundle)
        assert move["params"].get("form") != "quote"
        assert move["reason"]["code"] != "art.breathing_page" or move["on"] is True
        for frame in bundle["frames"]:
            plan = frame["plan"]
            assert plan is not None
            pages = plan["pages"]
            assert not [page for page in pages if page["section"] in ("breather", "opener")]
            assert not [
                primitive
                for page in pages
                for primitive in page["primitives"]
                if (primitive.get("group_id") or "").startswith("air:")
            ]
            if move["on"]:
                refused = [
                    reason
                    for reason in plan.get("findings", [])
                    if reason.get("code") == "art.breathing_page_refused"
                ]
                assert len(refused) == 1
                assert refused[0]["params"]["because"] == move["params"]["because"]
                assert refused[0]["params"]["why"] in (
                    "spent_art",
                    "density",
                    "lost_neighbor",
                    "inseparable_head",
                )
