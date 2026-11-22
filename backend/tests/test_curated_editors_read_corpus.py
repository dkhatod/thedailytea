"""Current real-paper defects: each strict xfail flips when its fault is fixed.

The fixture composes fresh through the review path, never from a saved historical plan.
The private corpus and all display-list text stay out of test output.
"""

from functools import cache

import pytest

from app.curated.contracts.page_plan import PagePlan
from app.curated.dev import review
from app.curated.dev.editors_read import editors_read
from app.curated.flow import cuts_for
from app.curated.styles import load_style

pytestmark = pytest.mark.slow


class KnownFault(AssertionError):
    """Only the expected finding may satisfy an xfail."""


@pytest.fixture(scope="module")
def composed():
    if not review.CORPUS.is_dir() and not review.REFETCHED.is_dir():
        pytest.skip("private corpus absent")
    days = {name: (plan, pool) for name, plan, pool in review.real_day_plans()}

    @cache
    def get(name: str):
        if name not in days:
            pytest.skip("private corpus day absent")
        editorial, pool = days[name]
        facts = {item.item_id: item for item in pool}
        style = load_style()
        result = review._frame_bundle(style, editorial, facts, cuts_for(style), "a4")
        if result["plan"] is None:
            pytest.fail("corpus compose refused; the judge did not inspect the paper")
        return editors_read(PagePlan.model_validate(result["plan"]), editorial, facts)

    return get


@pytest.mark.parametrize(
    ("edition", "check", "detail"),
    [
        pytest.param(
            "live-2026-11-16-desks",
            "numbers.over_sitting",
            "unqualified_desk_minutes",
            marks=pytest.mark.xfail(
                strict=True, raises=KnownFault, reason="unqualified desk minutes exceed the sitting"
            ),
        ),
        pytest.param(
            "live-2026-11-16-desks",
            "numbers.unit_ambiguous",
            "desk_minutes_unqualified",
            marks=pytest.mark.xfail(
                strict=True, raises=KnownFault, reason="desk minute units are ambiguous"
            ),
        ),
        pytest.param(
            "live-2026-11-16-desks",
            "furniture.contents_numbering",
            "ordinal_gap",
            marks=pytest.mark.xfail(
                strict=True, raises=KnownFault, reason="contents desk ordinals skip numbers"
            ),
        ),
        pytest.param(
            "heavy-2026-11-14-desks",
            "furniture.count",
            "singular_plural",
            marks=pytest.mark.xfail(
                strict=True, raises=KnownFault, reason="singular count uses a plural noun"
            ),
        ),
        pytest.param(
            "live-2026-11-16-desks",
            "text.chrome",
            "deck_repeats_body",
        ),
        pytest.param(
            "live-2026-11-16-desks",
            "text.chrome",
            "logo_alt",
        ),
        pytest.param(
            "live-2026-11-16-desks",
            "text.chrome",
            "backref",
        ),
        pytest.param(
            "live-2026-11-16-desks",
            "furniture.folio_not_section",
            "preset_in_section_folio",
            marks=pytest.mark.xfail(
                strict=True, raises=KnownFault, reason="folio prints preset instead of desk"
            ),
        ),
        pytest.param(
            "heavy-2026-11-14-desks",
            "lead.form",
            "form_marker",
            marks=pytest.mark.xfail(
                strict=True, raises=KnownFault, reason="commerce listicle leads the cover"
            ),
        ),
        pytest.param(
            "nopictures-2026-11-13-desks",
            "cover.list_only",
            "equal_headlines",
            marks=pytest.mark.xfail(
                strict=True, raises=KnownFault, reason="cover is a list of equal headlines"
            ),
        ),
        pytest.param(
            "live-2026-11-16-desks",
            "watch.no_stills",
            "video_row_without_still",
            marks=pytest.mark.xfail(
                strict=True, raises=KnownFault, reason="available video stills are omitted"
            ),
        ),
        pytest.param(
            "live-2026-11-16-desks",
            "furniture.source_slug",
            "owner_label_printed",
            marks=pytest.mark.xfail(
                strict=True, raises=KnownFault, reason="owner source label prints on the page"
            ),
        ),
    ],
)
def test_corpus_fault_is_absent(composed, edition: str, check: str, detail: str) -> None:
    def is_named_fault(row: dict) -> bool:
        if row["check"] != check or row["detail_code"] != detail:
            return False
        if detail in ("unqualified_desk_minutes", "desk_minutes_unqualified"):
            return row["params"].get("figure") == 164
        if detail == "singular_plural":
            return row["params"].get("noun") == "features"
        if detail == "deck_repeats_body":
            return row.get("item_id") == "555249f7-8187-4e90-a7a2-b1a82504b525"
        if detail == "logo_alt":
            return row.get("item_id") == "83167544-fb4e-4a7d-9f64-a3b01d3788c7"
        if detail == "backref":
            return row.get("item_id") == "edfa6821-78fc-4815-9bf1-2b018f6f0fa8"
        if detail == "owner_label_printed":
            return (
                row.get("item_id") == "23af7ce2-5704-4e79-ae89-c3762bfcee47"
                and row["params"].get("source_id") == "src-hnrss"
            )
        return True

    if any(is_named_fault(row) for row in composed(edition)):
        raise KnownFault(f"{check}/{detail} remains")
