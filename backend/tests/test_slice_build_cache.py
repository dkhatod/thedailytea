"""The two keys `build.py` files evidence under: a picture's shape, and a page's height.

A picture's shape is keyed by its source URL. A page's height is keyed by
`folding.candidate_key` over the page's `PageIdentity`, because a fold looks up the page it would
print. Both keys are stated here and nowhere else, and each has its own falsifier.

Three failure classes, named before the tests were written (`evidence-discipline`):

* **8, stale record** — `image-shapes.json` speaks for the derivation it was measured under. The
  falsifier changes that derivation and asserts the store is refused, not merely that a number
  moved.
* **1, two authors** (or **2, unbound claim**) — the refusal message used to say "re-derived from
  the DOM" while reading the very DOM the refusal was about: a picture excluded during that render
  is absent from it, so its shape cannot come back. The falsifier is a cache refusal whose only
  DOM omits a picture; the record must say the evidence is incomplete and name what is missing.
* **7, two authors** on the page key — the producer (this file, from the plan the DOM names) and
  the consumer (`folding.stated_pages`, from the contract) must state one page one way. Two
  derivations that agree today is the defect: the next change fixes one of them and every fold is
  then `verified: false`. The falsifier is the round trip below, and the page keys that follow it.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

from app.composition.intent import build_intent, identity, surface_plan
from app.composition.intent.folding import candidate_key, stated_pages
from app.composition.intent.geometry import box
from app.composition.intent.pagination import Fitted, PageFit

ROOT = Path(__file__).resolve().parents[2]


def load_build() -> Any:
    """`scripts/slice/build.py` is a script, not a package module: load it by path, once."""
    spec = importlib.util.spec_from_file_location(
        "slice_build_under_test", ROOT / "scripts" / "slice" / "build.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    # A dataclass looks its module up in `sys.modules` while it is being created.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def stored(build: Any, tmp_path: Path) -> Path:
    """A store written under the derivation this pass would write."""
    store = tmp_path / "image-shapes.json"
    payload = {"derivation": build._identity_derivation(), "shapes": {"a.example/x.png": [4, 2]}}
    store.write_text(json.dumps(payload))
    return store


def test_a_change_to_the_normalisation_constant_refuses_the_store(monkeypatch, tmp_path):
    """Class 8: the derivation is the rule, not the name of its wrapper.

    `asset_identity` only calls `identity_of`; hashing that wrapper's source left every edit to the
    query rule, the resize set or a helper invisible, so a stale key survived the change.
    """
    build = load_build()
    store = stored(build, tmp_path)
    assert build._load_evidence(store) == ({"a.example/x.png": [4, 2]}, None)

    monkeypatch.setattr(identity, "RESIZE_PARAMS", frozenset())
    assert build._load_evidence(store) == ({}, "another derivation")


def test_a_change_to_a_normalisation_helper_refuses_the_store(monkeypatch, tmp_path):
    """The same class from the other direction: a helper's behaviour, not only a constant."""
    build = load_build()
    store = stored(build, tmp_path)

    monkeypatch.setattr(identity, "_normalise_path", lambda path: path.lower())
    assert build._load_evidence(store) == ({}, "another derivation")


def test_a_refused_cache_cannot_be_rebuilt_from_doms_that_omit_a_picture(
    monkeypatch, tmp_path, capsys
):
    """Class 1: the refusal must not claim a recovery the DOM cannot supply.

    The only DOM this pass has drew one of the material's two pictures; the other was excluded
    during that render, so it is not in the snapshot. A refusal that starts from an empty store and
    reads that DOM loses the banner's shape for good, so the record must say the evidence is
    incomplete, name the picture, and not claim a re-derivation.
    """
    build = load_build()
    material = {
        "schema": 1,
        "name": "cache",
        "items": [
            {
                "id": "item-00",
                "body": [
                    {"kind": "image", "url": "https://cdn.example/printed.png"},
                    {"kind": "image", "url": "https://cdn.example/banner.png"},
                    {"kind": "paragraph", "text": "A sentence the surface can draw."},
                ],
            }
        ],
    }
    snapshot = "cache"
    out = tmp_path / "out"
    (out / snapshot).mkdir(parents=True)
    (out / snapshot / "image-shapes.json").write_text(
        json.dumps({"derivation": "written under another rule", "shapes": {}})
    )
    (out / snapshot / "dom-1440.json").write_text(
        json.dumps(
            {
                "pages": [
                    {
                        "height": 1122.5,
                        "box_height_px": 1122.52,
                        "blocks": [],
                        "pictures": [
                            {"w": 1200, "h": 100, "src": "https://cdn.example/printed.png"}
                        ],
                    }
                ]
            }
        )
    )
    monkeypatch.setattr(build, "OUT", out)
    monkeypatch.setattr(build, "material_for", lambda name: (material, "test"))
    monkeypatch.setattr(build, "slice_report", lambda *args, **kwargs: {"findings": []})

    assert build.main([snapshot]) == 0

    printed = capsys.readouterr().out
    record = json.loads((out / snapshot / "image-shapes.json").read_text())
    assert "another derivation" in printed, "the refusal names why the cache was refused"
    assert "dom-1440.json" in printed, "the refusal says what was searched"
    assert "incomplete" in printed and "banner" in printed, "and what could not be recovered"
    assert "re-derived from the DOM" not in printed, "no recovery was performed, so none is claimed"
    assert record["verified"] is False
    # Completeness is claimed per source URL (Q47), so `missing` names the URL, not the
    # normalised identity it collapses to.
    assert record["missing"] == ["https://cdn.example/banner.png"]
    assert record["searched"] == ["dom-1440.json"]


# The page key: one page, one identity, stated by the producer and by the consumer ------


def fixture(name: str) -> dict[str, Any]:
    """A frozen or invented material, read the way `build.py` reads it, without the freeze."""
    return json.loads((ROOT / "scripts" / "slice" / "fixtures" / f"{name}.json").read_text())


def consumer_pages(contract: Any, *, shape: str) -> dict[str, Any]:
    """The consumer's own statement of the plan's pages: `contract.py`'s inputs, one call.

    The pages and the continuation records come from the contract the consumer built, not from
    the plan file, so this is an independent derivation of the same identities. If it agrees with
    the producer, the plan file kept every field the key binds.
    """
    body = next(
        item["body"] for item in contract.source["items"] if item["id"] == contract.lead.item
    )
    fit = PageFit(
        tuple(
            Fitted(
                page.number,
                page.blocks,
                page.used_px,
                page.overflow_px,
                page.reason,
                repeats=page.repeats,
            )
            for page in contract.pages
        ),
        contract.findings,
    )
    return stated_pages(
        fit,
        body=body,
        starts=frozenset(row.start for row in contract.segmentation.segments),
        box=box(shape),
    )


def continued_material() -> dict[str, Any]:
    """A material whose paragraphs are longer than a page's room, so one is continued.

    `synthetic` carries the display repeats and the front page's note row; it carries no continued
    paragraph. The fragment is a separate field of the identity, so it gets a material that states
    it. The paragraphs are counted, not written: the cut is the paginator's arithmetic.
    """
    return {
        "schema": 1,
        "name": "continued",
        "items": [
            {
                "id": "item-00",
                "title": "The clock that lies",
                "kind": "article",
                "source": "The Harbour Gazette",
                "byline": "A. Correspondent",
                "deck": "A town keeps a broken clock.",
                "url": "https://example.invalid/clock",
                "image": None,
                "body": [
                    {"kind": "paragraph", "text": (f"Sentence {n}. " * 30).strip()}
                    for n in range(12)
                ],
            }
        ],
    }


def test_the_producer_states_a_plan_page_as_the_consumer_does():
    """Class 7: one page stated twice, from the plan file and from the contract.

    The fold looks up `candidate_key(begin.merged_with(joined))`; the producer files the height the
    browser drew under `candidate_key(plan page)`. The two meet only while both ends state the same
    fields, so the falsifier is any field the plan file stops carrying — a fragment, a repeat, an
    opener — which would leave every fold `verified: false` with nothing saying why.
    """
    build = load_build()
    stated: list[Any] = []
    for material in (fixture("synthetic"), continued_material()):
        for shape in ("a4", "phone"):
            contract = build_intent(material, shape=shape)
            plan = surface_plan(contract, shape=shape)

            producer = build.plan_identities(plan, material, shape)
            consumer = consumer_pages(contract, shape=shape)

            assert set(producer) == set(consumer), "one identity per plan page, the same pages"
            for number, page in consumer.items():
                assert producer[number] == page, f"{shape} page {number} is stated one way"
            stated.extend(producer.values())

    # The fields the key binds must be exercised, or the round trip proves only the empty page.
    assert any(identity.fragments for identity in stated), "a continued paragraph must be stated"
    assert any(identity.devices for identity in stated), "a display repeat must be stated"
    assert any("opener" in identity.furniture for identity in stated), "an opener must be stated"
    assert any(cue in identity.furniture for identity in stated for cue in ("cue-in", "cue-out")), (
        "a cue must be stated"
    )
    assert any(identity.role == "front" for identity in stated)


def written_plan(
    build: Any,
    tmp_path: Path,
    monkeypatch: Any,
    *,
    snapshot: str = "synthetic",
    material: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], Path]:
    """A plan on disk for `synthetic`, and the shapes it was cut in, under a tmp ROOT.

    `build.py` resolves `plan_path` against the repository root, so the test moves the root rather
    than the path: a rule with a special case for tests is a second rule.
    """
    carried = material or fixture(snapshot)
    out = tmp_path / "slice" / "out"
    target = out / snapshot
    target.mkdir(parents=True)
    plans = {}
    for shape in ("a4", "phone"):
        plan = surface_plan(build_intent(carried, shape=shape), shape=shape)
        (target / f"plan-{shape}.json").write_text(json.dumps(plan, indent=2) + "\n")
        plans[shape] = plan
    monkeypatch.setattr(build, "ROOT", tmp_path)
    monkeypatch.setattr(build, "OUT", out)
    return plans, out


def drawn_dom(
    out: Path,
    snapshot: str,
    shape: str,
    pages: list[dict[str, Any]],
    *,
    width: int | None = None,
) -> None:
    """A DOM snapshot that names the plan it was drawn from, with one entry per page."""
    plan = out / snapshot / f"plan-{shape}.json"
    at = width or {"a4": 1440, "phone": 390}[shape]
    (out / snapshot / f"dom-{at}.json").write_text(
        json.dumps(
            {
                "innerWidth": at,
                "pages": pages,
                "plan_path": f"/slice/out/{snapshot}/plan-{shape}.json",
                "plan_sha256": hashlib.sha256(plan.read_bytes()).hexdigest(),
            }
        )
    )


def plan_pages(plan: dict[str, Any]) -> list[dict[str, Any]]:
    """One DOM page per plan page: the blocks it holds, and a height to file."""
    return [
        {
            "id": f"page-{page['number']}",
            "height": 900.0 + page["number"],
            "blocks": [
                {"block": row["block"], "height": 20.0}
                for region in page.get("regions") or ()
                for row in (region.get("blocks") or {}).get("body") or ()
            ],
        }
        for page in plan["pages"]
    ]


def test_a_height_is_filed_under_the_plan_page_that_holds_its_blocks(monkeypatch, tmp_path):
    """Class 2 and 6: the height belongs to the material, never to the folio.

    The DOM here numbers its pages in the reverse order, so a producer that filed heights by page
    number would bind each height to the wrong page. The key must still be the identity of the plan
    page that holds those blocks.
    """
    build = load_build()
    material = fixture("synthetic")
    plans, out = written_plan(build, tmp_path, monkeypatch, material=material)
    plan = plans["a4"]

    pages = list(reversed(plan_pages(plan)))
    drawn_dom(out, "synthetic", "a4", pages)

    measured = build.measured_from_dom("synthetic", material)
    stated = build.plan_identities(plan, material, "a4")

    assert set(measured["pages"]["a4"]) == {candidate_key(row) for row in stated.values()}
    for page in plan["pages"]:
        held = [
            row["block"]
            for region in page.get("regions") or ()
            for row in (region.get("blocks") or {}).get("body") or ()
        ]
        identity = build._page_holding(stated, held)
        assert identity is not None, "every plan page is stated"
        assert measured["pages"]["a4"][candidate_key(identity)] == 900.0 + page["number"], (
            "the height measured for these blocks, whatever number the DOM gave the page"
        )


def test_a_page_no_plan_page_holds_is_not_filed(monkeypatch, tmp_path):
    """Class 2: a height for blocks the plan does not print is not evidence for any page.

    A measurement filed under a guessed identity is the defect this key exists to remove, so the
    unknown page contributes nothing and the fold stays `verified: false`.
    """
    build = load_build()
    material = fixture("synthetic")
    plans, out = written_plan(build, tmp_path, monkeypatch, material=material)
    pages = plan_pages(plans["a4"])
    pages.append({"id": "page-extra", "height": 400.0, "blocks": [{"block": 999}]})
    drawn_dom(out, "synthetic", "a4", pages)

    measured = build.measured_from_dom("synthetic", material)

    stated = build.plan_identities(plans["a4"], material, "a4")
    assert 400.0 not in measured["pages"]["a4"].values(), (
        "no key was invented for a page the plan cannot hold"
    )
    assert set(measured["pages"]["a4"]) == {candidate_key(row) for row in stated.values()}


def test_a_plan_edited_after_the_draw_files_no_page_heights(monkeypatch, tmp_path):
    """Class 8: a height is evidence for the plan it was drawn from, and no other.

    The falsifier rewrites the plan after the DOM recorded its digest. The heights are then a
    record of a page that no longer exists, so no key may be filed from them.
    """
    build = load_build()
    material = fixture("synthetic")
    plans, out = written_plan(build, tmp_path, monkeypatch, material=material)
    drawn_dom(out, "synthetic", "a4", plan_pages(plans["a4"]))
    (out / "synthetic" / "plan-a4.json").write_text("{}\n")

    measured = build.measured_from_dom("synthetic", material)

    assert measured["pages"].get("a4", {}) == {}, "a stale plan is not evidence"
    assert measured["heights"].get("a4"), "the block heights still stand: they cost the same"


def test_each_shape_files_its_own_page_keys(monkeypatch, tmp_path):
    """The box is part of the identity, so the two formats cannot share a key.

    A page's height is the height of a page in a box, and `a4` and `phone` cut different pages. Two
    shapes filing one key would let the phone's measurement answer for the a4 page.
    """
    build = load_build()
    material = fixture("synthetic")
    plans, out = written_plan(build, tmp_path, monkeypatch, material=material)
    for shape in ("a4", "phone"):
        drawn_dom(out, "synthetic", shape, plan_pages(plans[shape]))

    measured = build.measured_from_dom("synthetic", material)

    assert measured["pages"]["a4"] and measured["pages"]["phone"]
    assert not set(measured["pages"]["a4"]) & set(measured["pages"]["phone"]), (
        "a page printed on a4 is not the same page printed on a phone"
    )
