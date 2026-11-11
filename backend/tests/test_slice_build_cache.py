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


def stored(build: Any, tmp_path: Path, *, shapes: dict[str, Any] | None = None) -> Path:
    """A store written under the schema and derivation this pass would write."""
    store = tmp_path / "image-shapes.json"
    payload = {
        "schema": build.SHAPE_SCHEMA,
        "derivation": build._shape_derivation(),
        "shapes": shapes if shapes is not None else {"https://a.example/x.png": [4, 2]},
    }
    store.write_text(json.dumps(payload))
    return store


def test_an_identity_change_does_not_refuse_the_store(monkeypatch, tmp_path):
    """Class 8, the narrowing: the store depends on the measurement, not on the identity rule.

    Every key is a source URL, so `asset_identity` decides only which stored shape the plan *asks
    by*; it never decides which number is stored. Hashing the rule refused evidence the store does
    not depend on: when the identity value-rule changed, all four snapshots' stores were refused,
    and the sponsor asset behind 15 `long-read` and 17 `image-heavy` shapes now answers 404, so it
    cannot be measured again (Q53). The falsifier is that same identity change, twice: a new
    evidenced host, and a patched normalisation helper.
    """
    build = load_build()
    store = stored(build, tmp_path)
    assert build._load_evidence(store) == ({"https://a.example/x.png": [4, 2]}, None)

    monkeypatch.setattr(
        identity, "RESIZE_EVIDENCE", {"a.example": identity.ResizeEvidence(path_tokens=True)}
    )
    assert build._load_evidence(store) == ({"https://a.example/x.png": [4, 2]}, None)

    monkeypatch.setattr(identity, "_normalise_path", lambda path, evidence: path.lower())
    assert build._load_evidence(store) == ({"https://a.example/x.png": [4, 2]}, None), (
        "an identity change is not a measurement change"
    )


def test_a_change_to_the_measurement_refuses_the_store(monkeypatch, tmp_path):
    """Class 8, the other direction: a stored size is evidence only for the method that read it.

    The stored pair is the picture's intrinsic size, and two places read it: the browser pass and
    the DOM reader. A reader that swaps the pair, or that accepts a zero, means something else by
    every stored number, so the store is refused rather than re-interpreted. The falsifier patches
    the reader itself, not a constant beside it.
    """
    build = load_build()
    store = stored(build, tmp_path)
    assert build._load_evidence(store) == ({"https://a.example/x.png": [4, 2]}, None)

    reads = build.shape_evidence_from_dom

    def swapped(drawn: Any) -> dict[str, list[int]]:
        return {key: [size[1], size[0]] for key, size in reads(drawn).items()}

    monkeypatch.setattr(build, "shape_evidence_from_dom", swapped)
    assert build._load_evidence(store) == ({}, "another derivation")


def test_a_store_written_under_another_schema_is_refused_and_named(monkeypatch, tmp_path):
    """The schema is the part of the derivation that says what a record *is*.

    A bump is explicit, so the refusal names the schema it found instead of reporting a derivation
    mismatch that could equally be a changed reader. Falsifier: an archived payload with no schema
    at all, which is what the pre-narrowing stores look like.
    """
    build = load_build()
    store = tmp_path / "image-shapes.json"
    store.write_text(
        json.dumps(
            {
                "schema": build.SHAPE_SCHEMA - 1,
                "derivation": build._shape_derivation(),
                "shapes": {"https://a.example/x.png": [4, 2]},
            }
        )
    )

    assert build._load_evidence(store) == ({}, f"another schema: {build.SHAPE_SCHEMA - 1}")

    store.write_text(json.dumps({"derivation": build._shape_derivation(), "shapes": {}}))
    assert build._load_evidence(store) == ({}, "another schema: None")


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
        json.dumps(
            {"schema": build.SHAPE_SCHEMA, "derivation": "written under another rule", "shapes": {}}
        )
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


# Adopting an archive: a person re-stamps a measurement, once -----------------------


#: The derivation the archived stores carry. They were measured under the identity-hashing rule
#: this narrowing replaces, and the store is otherwise unchanged: same URLs, same sizes.
PRE_NARROWING = "28b36ca987c54ecb"


def archive(tmp_path: Path, **stores: Any) -> Path:
    """A directory of archived stores, and the `INDEX.json` an archive also carries."""
    path = tmp_path / "shapes-archive"
    path.mkdir()
    (path / "INDEX.json").write_text(json.dumps({"long-read": {"shapes": 2}}))
    for snapshot, payload in stores.items():
        (path / f"{snapshot}.json").write_text(json.dumps(payload))
    return path


def one_picture(url: str) -> dict[str, Any]:
    """A material carrying one picture, so a store can be judged against the material it serves."""
    return {
        "schema": 1,
        "name": "shapes",
        "items": [
            {
                "id": "item-00",
                "body": [
                    {"kind": "image", "url": url},
                    {"kind": "paragraph", "text": "A sentence the surface can draw."},
                ],
            }
        ],
    }


def archived(**shapes: Any) -> dict[str, Any]:
    """One archived store as the shape pass wrote it: shapes, reasons, no schema."""
    return {
        "derivation": PRE_NARROWING,
        "verified": True,
        "missing": [],
        "unmeasured": {},
        "conflicts": [],
        "searched": ["measure-shapes"],
        "shapes": shapes or {"https://cdn.example/a.png": [1200, 800]},
    }


def test_adoption_refuses_a_key_that_is_not_a_source_url(monkeypatch, tmp_path, capsys):
    """Class 2: a store is only adopted for the pictures it names.

    The key is a source URL, and nothing else can be checked against an asset: a normalised
    identity or a filename names no picture, and re-stamping it would file a size under a key no
    measurement could ever be taken for. Two falsifiers, one archive each, and the whole archive is
    refused either way — half an archive reads as a whole one.
    """
    build = load_build()
    out = tmp_path / "out"
    monkeypatch.setattr(build, "OUT", out)
    assert build._is_url("https://cdn.example/a.png"), "a picture on a host"
    inline = "data:image/svg+xml;utf8,<svg width='600' height='300'/>"
    assert build._is_url(inline), "`synthetic`'s invented picture is an inline URL, not a file"
    for index, bad in enumerate(("cover.jpg", "cdn.example/b.png")):
        assert not build._is_url(bad)
        tmp = tmp_path / f"case-{index}"
        tmp.mkdir()
        payload = archived(**{"https://cdn.example/a.png": [1200, 800]})
        payload["shapes"] = {"https://cdn.example/a.png": [1200, 800], bad: [4, 2]}
        path = archive(tmp, **{"long-read": archived(), "image-heavy": payload})

        assert build.main(["--shapes-adopt", str(path)]) == 1
        printed = capsys.readouterr().out
        assert bad in printed and "not a source URL" in printed
        assert "nothing was adopted" in printed
        assert not (out / "long-read" / "image-shapes.json").exists(), (
            "the good store is not adopted beside a bad one"
        )


def test_adoption_refuses_a_size_that_is_not_two_positive_pixels(monkeypatch, tmp_path, capsys):
    """Class 2: a `0x0`, a one-number pair or a negative is not a measured size.

    A zero pair is what a broken asset fires `load` with, and a negative or a one-number pair is
    not a size at all. Each is refused by name, and the store is written nowhere.
    """
    build = load_build()
    out = tmp_path / "out"
    monkeypatch.setattr(build, "OUT", out)
    for index, size in enumerate(([0, 2], [4], [-4, 2], ["4", 2], [4, 2, 1], 4)):
        tmp = tmp_path / f"case-{index}"
        tmp.mkdir()
        path = archive(tmp, **{"long-read": archived(**{"https://cdn.example/a.png": size})})

        assert build.main(["--shapes-adopt", str(path)]) == 1, f"{size!r} is not a measured size"
        assert "two positive whole pixels" in capsys.readouterr().out
        assert not (out / "long-read" / "image-shapes.json").exists()


def test_adoption_prints_the_old_and_the_new_derivation(monkeypatch, tmp_path, capsys):
    """Class 8: an adoption is a re-stamp, and both derivations are named when it happens.

    The record says which derivation it was measured under and which one it now speaks under, so a
    reader can see that one measurement was re-filed and not a second one taken. The reasons a
    picture has no shape travel with it: a reason is a fact about a request, not an interpretation.
    """
    build = load_build()
    out = tmp_path / "out"
    monkeypatch.setattr(build, "OUT", out)
    gone = "https://offline.example/gone.png"
    payload = archived(**{"https://cdn.example/a.png": [1200, 800]})
    payload["unmeasured"] = {gone: "http 404"}
    path = archive(tmp_path, **{"long-read": payload})

    assert build.main(["--shapes-adopt", str(path)]) == 0
    printed = capsys.readouterr().out
    assert PRE_NARROWING in printed and build._shape_derivation() in printed

    store = json.loads((out / "long-read" / "image-shapes.json").read_text())
    assert store["derivation"] == build._shape_derivation()
    assert store["schema"] == build.SHAPE_SCHEMA
    assert store["shapes"] == {"https://cdn.example/a.png": [1200, 800]}
    assert store["unmeasured"] == {gone: "http 404"}
    assert store["adopted"] == {"from": str(path / "long-read.json"), "derivation": PRE_NARROWING}
    assert build._load_evidence(out / "long-read" / "image-shapes.json") == (
        {"https://cdn.example/a.png": [1200, 800]},
        None,
    ), "the adopted store is one this pass reads"


def test_a_build_keeps_the_record_that_a_store_was_adopted(monkeypatch, tmp_path):
    """Class 1 and 8: the next writer carries the adoption forward, as it carries a reason.

    `record_shapes` rewrites the store after every probe. If it dropped the provenance, the file
    would read as freshly measured — the one claim an adoption may not make (Q53 point 5). The
    falsifier is a writer with no measurement of its own: it must not erase the record, and it must
    not erase the shapes either.
    """
    build = load_build()
    out = tmp_path / "out"
    monkeypatch.setattr(build, "OUT", out)
    url = "https://cdn.example/a.png"
    path = archive(tmp_path, **{"long-read": archived(**{url: [1200, 800]})})
    assert build.main(["--shapes-adopt", str(path)]) == 0
    adopted = json.loads((out / "long-read" / "image-shapes.json").read_text())["adopted"]

    carried = one_picture(url)
    build.record_shapes("long-read", carried, measured={}, failed={}, searched=("dom-1440.json",))

    store = json.loads((out / "long-read" / "image-shapes.json").read_text())
    assert store["adopted"] == adopted, "the record still says this was adopted, not measured"
    assert store["shapes"] == {url: [1200, 800]}, "and the adopted shape still answers"
    assert store["searched"] == ["dom-1440.json"], "the sources are this pass's, not the archive's"


def test_a_pass_never_adopts_an_archive_it_finds(monkeypatch, tmp_path):
    """Class 8: the freeze stays blocked instead of being papered over with an archive.

    Adopting is a person's decision about one archive. A build that finds a store it cannot read
    must record the pictures as unmeasured and leave the gate red: a 404 is the honest result, and
    an automatic adoption would turn a missing witness into a green freeze.
    """
    build = load_build()
    out = tmp_path / "out"
    monkeypatch.setattr(build, "OUT", out)
    url = "https://cdn.example/a.png"
    carried = one_picture(url)
    monkeypatch.setattr(build, "material_for", lambda name: (carried, "test"))
    store = out / "shapes" / "image-shapes.json"
    store.parent.mkdir(parents=True)
    store.write_text(json.dumps(archived(**{url: [1200, 800]})))
    before = store.read_bytes()

    assert build.main(["--shapes-check", "shapes"]) == 1, "an unread store blocks the freeze"
    assert store.read_bytes() == before, "nothing was re-stamped by a check"
    assert build.main(["shapes"]) == 0
    after = json.loads(store.read_text())
    assert "adopted" not in after, "a build rewrites the store; it does not adopt one"
    assert after["verified"] is False, "and it says the picture is still unmeasured"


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
