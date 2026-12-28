"""Cut tables and picture provenance are reused inside one request, never across it.

The composer reads one style's width tables and one facts mapping's picture proofs for
every candidate of a request. These witnesses pin the bounded request-scoped reuse, the
exact refusal reasons it preserves, and the fresh copies outside it or for a new input.
"""

from __future__ import annotations

from datetime import date

import pytest

from app.curated.contracts import picture_provenance
from app.curated.contracts.page_plan import Page, Primitive
from app.curated.flow import cut_tables
from app.curated.flow.book import cuts_for
from app.curated.flow.picture_binding import PictureBindingRefused, require_proven_pictures
from app.curated.runtime import memo as memo_mod
from app.curated.styles import load_style
from app.curated.typeset import load_cut
from app.services.curated_compose import compose_plans
from tests.curated_editor_fixtures import edit, edition, facts
from tests.curated_picture_fixtures import drawn_picture

URL = "https://example.test/p.jpg"
DIGEST = "a" * 64


def _item(
    item_id: str = "i1",
    *,
    credit: str | None = "Photo Co",
    url: str = URL,
    digest: str = DIGEST,
):
    picture = drawn_picture(
        url=url,
        kind="photograph",
        credit=credit,
        label="A cover",
        content_hash=digest,
    )
    return facts(item_id, picture=True, minutes=12, words=800).model_copy(
        update={"picture": picture}
    )


def _composed(item):
    plan = edit(edition(item, day=date(2026, 11, 15)))
    return compose_plans(
        style=load_style(),
        editorial=plan,
        facts={item.item_id: item},
        frames=("a4",),
    ).page_plans["a4"]


def _source_picture(plan):
    return next(
        one
        for page in plan.pages
        for one in page.primitives
        if one.type == "picture" and one.picture_item_id == "i1" and one.src
    )


def _paper(plan, *primitives):
    page = Page(n=1, role="body", slack_px=0, primitives=list(primitives))
    return plan.model_copy(update={"pages": [page], "reading_order": []})


@pytest.fixture(scope="module")
def base():
    item = _item()
    plan = _composed(item)
    return item, plan, _source_picture(plan)


def _count_loads(monkeypatch) -> list[str]:
    calls: list[str] = []
    real = cut_tables.load_cut

    def counted(cut_id, *args, **kwargs):
        calls.append(cut_id)
        return real(cut_id, *args, **kwargs)

    monkeypatch.setattr(cut_tables, "load_cut", counted)
    return calls


def _count_owner_lookups(monkeypatch) -> list[str]:
    calls: list[str] = []
    real = picture_provenance.owner_pictures

    def counted(owner_id, facts_map):
        calls.append(owner_id)
        return real(owner_id, facts_map)

    monkeypatch.setattr(picture_provenance, "owner_pictures", counted)
    return calls


def test_cuts_for_reuses_one_copy_per_style_inside_a_request(monkeypatch) -> None:
    style = load_style()
    calls = _count_loads(monkeypatch)
    with memo_mod.use_memo() as memo:
        first = cuts_for(style)
        second = cuts_for(style)
        assert first == second
        assert first is not second
        assert all(first[key] is second[key] for key in first)
        assert len(calls) == len(style.fonts)
        assert memo.hits["cuts"] == 1
        assert memo.misses["cuts"] == 1
    third = cuts_for(style)
    assert third == first
    assert len(calls) == 2 * len(style.fonts)


def test_a_different_style_reloads_and_the_request_store_is_bounded(monkeypatch) -> None:
    monkeypatch.setattr(memo_mod, "MAX_REUSED", 1)
    style = load_style()
    other = style.model_copy(deep=True)
    calls = _count_loads(monkeypatch)
    with memo_mod.use_memo() as memo:
        cuts_for(style)
        cuts_for(other)
        cuts_for(style)
        assert len(calls) == 3 * len(style.fonts)
        assert memo.hits["cuts"] == 0
        assert memo.misses["cuts"] == 3


def test_cuts_for_matches_the_committed_tables_and_load_cut_stays_isolated() -> None:
    style = load_style()
    assert cuts_for(style) == {
        font.metrics_id: load_cut(font.metrics_id) for font in style.fonts.values()
    }
    cut_id = next(iter(style.fonts.values())).metrics_id
    first = load_cut(cut_id)
    advances = first.advances
    assert isinstance(advances, dict)
    stated = advances.get(ord("a"))
    advances[ord("a")] = 1 if stated != 1 else 2
    assert load_cut(cut_id).advances.get(ord("a")) == stated


def test_a_request_asks_owner_pictures_once_and_reuses_its_proof(base, monkeypatch) -> None:
    item, plan, picture = base
    pool = {"i1": item}
    calls = _count_owner_lookups(monkeypatch)
    paper = _paper(plan, picture, picture, picture)
    with memo_mod.use_memo() as memo:
        require_proven_pictures(paper, pool)
        require_proven_pictures(paper, pool)
        assert calls == ["i1"]
        assert memo.hits["provenance"] == 1
        assert memo.misses["provenance"] == 1


def test_the_provenance_cache_is_keyed_by_the_facts_mapping_and_not_global(base) -> None:
    item, plan, picture = base
    good = {"i1": item}
    changed_item = item.model_copy(
        update={"picture": item.picture.model_copy(update={"credit": "Other Co"})}
    )
    changed = {"i1": changed_item}
    expected = picture_provenance.source_picture_problem(picture, changed)
    assert expected is not None
    with memo_mod.use_memo():
        require_proven_pictures(_paper(plan, picture), good)
        with pytest.raises(PictureBindingRefused) as caught:
            require_proven_pictures(_paper(plan, picture), changed)
        assert caught.value.reason == expected
    require_proven_pictures(_paper(plan, picture), good)


def test_cached_provenance_keeps_every_refusal_reason_exact(base) -> None:
    item, plan, picture = base
    other = _item("i2", url="https://example.test/other.jpg", credit="Other Co", digest="b" * 64)
    pool = {"i1": item, "i2": other}
    placeholder = Primitive(
        type="picture",
        x_px=0,
        y_px=0,
        w_px=100,
        h_px=100,
        role="picture",
        alt="Sleeve unavailable",
        credit="Photo Co",
        picture_item_id="i1",
        picture_placeholder=True,
    )
    cases = (
        picture,
        picture.model_copy(update={"picture_item_id": "i2"}),
        picture.model_copy(update={"picture_item_id": None}),
        picture.model_copy(update={"credit": "Invented Co"}),
        picture.model_copy(update={"picture_digest": "c" * 64}),
        placeholder,
        placeholder.model_copy(update={"credit": "Other"}),
        placeholder.model_copy(update={"picture_item_id": "i2"}),
    )
    with memo_mod.use_memo():
        require_proven_pictures(_paper(plan, picture), pool)
        for primitive in cases:
            expected = picture_provenance.source_picture_problem(primitive, pool)
            if expected is None:
                require_proven_pictures(_paper(plan, primitive), pool)
            else:
                with pytest.raises(PictureBindingRefused) as caught:
                    require_proven_pictures(_paper(plan, primitive), pool)
                assert caught.value.reason == expected


def test_the_provenance_index_matches_the_uncached_contract_on_every_primitive(base) -> None:
    from app.curated.contracts.picture_provenance import PictureProvenance

    item, plan, _picture = base
    pool = {"i1": item}
    index = PictureProvenance(pool)
    assert index.owner_pictures("i1") == picture_provenance.owner_pictures("i1", pool)
    assert index.owner_pictures("missing") == ()
    primitives = [one for page in plan.pages for one in page.primitives if one.type == "picture"]
    for primitive in primitives:
        assert picture_provenance.source_picture_problem(
            primitive, pool, cache=index
        ) == picture_provenance.source_picture_problem(primitive, pool)


def test_the_provenance_index_is_bounded_per_request(base, monkeypatch) -> None:
    monkeypatch.setattr(memo_mod, "MAX_REUSED", 1)
    item, plan, picture = base
    pool_one = {"i1": item}
    pool_two = {"i1": item.model_copy(update={"title": "Another title"})}
    paper = _paper(plan, picture)
    with memo_mod.use_memo() as memo:
        require_proven_pictures(paper, pool_one)
        require_proven_pictures(paper, pool_one)
        require_proven_pictures(paper, pool_two)
        require_proven_pictures(paper, pool_one)
        assert memo.hits["provenance"] == 1
        assert memo.misses["provenance"] == 3
