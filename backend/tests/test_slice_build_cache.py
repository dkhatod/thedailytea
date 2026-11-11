"""The keys `build.py` files evidence under: a picture's shape, and a page's height.

A picture's shape is keyed by its source URL. A page's height is keyed by
`folding.candidate_key` over the page's `PageIdentity`, because a fold looks up the page it would
print — but only while the plan speaks for the **material** it was cut from and the **page** the
browser drew. Both keys are stated here and nowhere else, and each has its own falsifier.

Five failure classes, named before the tests were written (`evidence-discipline`):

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
* **8, stale record** again, one level out (Q61) — a cost is a cost of *a material*. The plan and
  the DOM can both be untouched while a block's words change in memory, and the block keeps its
  index. The falsifier edits one block and asserts nothing at all is filed, heights included, with
  the reason naming the material.
* **2, unbound claim** on the page match — a matching block set is not a matching page. A page that
  split a paragraph at another line, or drew no pull quote, holds the same indices and another
  height. The falsifiers change one fragment and one device, and a third takes the field out of the
  snapshot entirely: that page is `unverified` **naming the field**, which is the difference
  between a refusal a reader can act on and a silent zero (class 9).
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

from app.composition.intent import build_intent, identity, surface_plan
from app.composition.intent.folding import PageIdentity, candidate_key, stated_pages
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


def consumer_pages(contract: Any, *, shape: str) -> dict[int, PageIdentity]:
    """The consumer's own statement of the plan's pages: `contract.py`'s inputs, one call.

    The pages and the continuation records come from the contract the consumer built, not from
    the plan file, so this is an independent derivation of the same identities. If it agrees with
    the producer, the plan file kept every field the key binds.
    """
    envelope = next(row for row in contract.source["items"] if row["id"] == contract.lead.item)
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
        body=envelope["body"],
        starts=frozenset(row.start for row in contract.segmentation.segments),
        box=box(shape),
        # What each page prints above its body, as the contract states it on the page: the fold's
        # key states the page's own head, and re-deriving it here would be the second author
        # Q103 §2 removed.
        heads={page.number: (page.opens, page.head) for page in contract.pages},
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


def drawn_head(page: dict[str, Any]) -> dict[str, Any]:
    """What the surface prints above a plan page's body, as `probe-dom.mjs` reads it off the page.

    `h2.head` prints wherever the plan states a title; `.deck` and `.byline` print only on the page
    that opens the piece (`region.continued` is false there), because a page that continues it
    already named the story at the top. `slice.js` decides that, and the probe records the result —
    so the snapshot a test writes here states its own head rather than copying the plan's.
    """
    regions = page.get("regions") or ()
    printed = {}
    for region in regions:
        blocks = region.get("blocks") or {}
        if blocks.get("title"):
            printed["head"] = blocks["title"]
            break
    opened = next((region for region in regions if not region.get("continued")), {})
    blocks = opened.get("blocks") or {}
    return {
        "head": printed.get("head"),
        "deck": blocks.get("deck"),
        "byline": blocks.get("byline"),
    }


def plan_pages(build: Any, plan: dict[str, Any]) -> list[dict[str, Any]]:
    """One DOM page per plan page: what it held, how it split it, what it printed, and its height.

    The drawn document states a fragment as `part` plus `split_after`, a display repeat as a
    `device` name, and the head as its `head`/`deck`/`byline` text — `probe-dom.mjs` reads them
    from `data-part` / `data-split-after` / `data-repeat` and from the page's own elements. This
    states the same fields, empty answers included, because a page that omits them cannot be
    compared with a plan page and the measurement is refused rather than filed.
    """
    return [
        {
            "id": f"page-{page['number']}",
            "height": 900.0 + page["number"],
            **drawn_head(page),
            "repeats": [{"device": name} for name, _cost in build._plan_repeats(page)],
            "blocks": [
                {
                    "block": row["block"],
                    "height": 20.0,
                    "part": (row.get("part") or {}).get("index"),
                    "parts": (row.get("part") or {}).get("of"),
                    "split_after": (row.get("part") or {}).get("split_after_lines"),
                }
                for region in page.get("regions") or ()
                for row in (region.get("blocks") or {}).get("body") or ()
            ],
        }
        for page in plan["pages"]
    ]


def edited(material: dict[str, Any], *, block: int = 0) -> dict[str, Any]:
    """The same material with one block's words changed in memory, leaving every index in place.

    This is the defect Q61 measured on `synthetic`: the plan and the DOM are untouched, the block
    keeps its index, and only the words that decide its height moved.
    """
    changed = json.loads(json.dumps(material))
    changed["items"][0]["body"][block]["text"] += " One more sentence, at the same index."
    return changed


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

    pages = list(reversed(plan_pages(build, plan)))
    drawn_dom(out, "synthetic", "a4", pages)

    measured = build.measured_from_dom("synthetic", material)
    stated = build.plan_identities(plan, material, "a4")

    assert set(measured["pages"]["a4"]) == {candidate_key(row) for row in stated.values()}
    assert not measured["unverified"].get("a4"), "every drawn page is a plan page"
    for page in pages:
        identity, disagreed = build._page_holding(stated, build.drawn_page(page))
        assert identity is not None, f"{page['id']} draws a plan page, not {disagreed}"
        assert measured["pages"]["a4"][candidate_key(identity)] == page["height"], (
            "the height measured for these blocks, whatever number the DOM gave the page"
        )


def test_a_page_no_plan_page_holds_is_not_filed(monkeypatch, tmp_path):
    """Class 2 and 9: a height for blocks the plan does not print is not evidence for any page.

    A measurement filed under a guessed identity is the defect this key exists to remove, so the
    unknown page contributes nothing — and the pass says so, naming the field that stopped the
    match, instead of leaving a page silently unmeasured.
    """
    build = load_build()
    material = fixture("synthetic")
    plans, out = written_plan(build, tmp_path, monkeypatch, material=material)
    pages = plan_pages(build, plans["a4"])
    pages.append(
        {
            "id": "page-extra",
            "height": 400.0,
            "head": None,
            "deck": None,
            "byline": None,
            "repeats": [],
            "blocks": [{"block": 999, "height": 20.0, "part": None, "split_after": None}],
        }
    )
    drawn_dom(out, "synthetic", "a4", pages)

    measured = build.measured_from_dom("synthetic", material)

    stated = build.plan_identities(plans["a4"], material, "a4")
    assert 400.0 not in measured["pages"]["a4"].values(), (
        "no key was invented for a page the plan cannot hold"
    )
    assert set(measured["pages"]["a4"]) == {candidate_key(row) for row in stated.values()}
    # `page`: the match is by page number, and this drawing has no plan page for its number.
    assert [(row["page"], row["field"]) for row in measured["unverified"]["a4"]] == [
        ("page-extra", "page")
    ]


def test_a_plan_edited_after_the_draw_files_nothing_at_all(monkeypatch, tmp_path):
    """Class 8: a cost is evidence for the material it was measured on, and no other.

    The falsifier rewrites the plan after the DOM recorded its digest. The block heights, the
    display repeats and the furniture are then costs of words that are not in this plan, so the
    shape contributes nothing and the reason names the artifact that moved — the plan here, since
    the material is the one the plan was cut from.
    """
    build = load_build()
    material = fixture("synthetic")
    plans, out = written_plan(build, tmp_path, monkeypatch, material=material)
    drawn_dom(out, "synthetic", "a4", plan_pages(build, plans["a4"]))
    (out / "synthetic" / "plan-a4.json").write_text("{}\n")

    measured = build.measured_from_dom("synthetic", material)

    assert measured["pages"].get("a4", {}) == {}, "a stale plan is not evidence"
    assert measured["heights"].get("a4", {}) == {}, "nor are the heights it was measured with"
    assert measured["furniture"].get("a4", {}) == {}
    assert {row["field"] for row in measured["unverified"]["a4"]} == {"plan"}


def test_each_shape_files_its_own_page_keys(monkeypatch, tmp_path):
    """The box is part of the identity, so the two formats cannot share a key.

    A page's height is the height of a page in a box, and `a4` and `phone` cut different pages. Two
    shapes filing one key would let the phone's measurement answer for the a4 page.
    """
    build = load_build()
    material = fixture("synthetic")
    plans, out = written_plan(build, tmp_path, monkeypatch, material=material)
    for shape in ("a4", "phone"):
        drawn_dom(out, "synthetic", shape, plan_pages(build, plans[shape]))

    measured = build.measured_from_dom("synthetic", material)

    assert measured["pages"]["a4"] and measured["pages"]["phone"]
    assert not set(measured["pages"]["a4"]) & set(measured["pages"]["phone"]), (
        "a page printed on a4 is not the same page printed on a phone"
    )


def test_a_plan_cut_from_other_material_files_nothing_at_all(monkeypatch, tmp_path):
    """Class 8, and Q61's narrower case: an edited block must not reach the next plan.

    The plan and the DOM are the ones the browser drew; only the material in memory moved, and the
    block kept its index. Every cost in the snapshot — the block heights, the display repeats, the
    furniture — is a cost of the words that moved, so none of it may enter the measured build. The
    reason names the **material** and not the plan: the plan still hashes to its own digest, and
    sending a reader to look at it would be the wrong answer.
    """
    build = load_build()
    material = fixture("synthetic")
    plans, out = written_plan(build, tmp_path, monkeypatch, material=material)
    drawn_dom(out, "synthetic", "a4", plan_pages(build, plans["a4"]))

    measured = build.measured_from_dom("synthetic", edited(material))

    assert build.plan_identities(plans["a4"], edited(material), "a4") == {}, (
        "no identity is derived from material the plan was not cut from"
    )
    assert measured["pages"].get("a4", {}) == {}, "a height is a height of these words"
    assert measured["heights"].get("a4", {}) == {}, "and a block cost is too"
    assert measured["devices"].get("a4", {}) == {}
    assert measured["furniture"].get("a4", {}) == {}
    assert [row["field"] for row in measured["unverified"]["a4"]] == ["material"], (
        "the reason names material, not plan"
    )


def test_a_page_that_split_a_paragraph_elsewhere_is_not_filed(monkeypatch, tmp_path):
    """Class 2 and 6: the same block indices, a different page.

    `continued_material` is long enough that the paginator continues a paragraph, so a plan page
    holds half a block and names the line it cuts at. A drawn page holding the same indices and
    another cut prints another height, so its height is not this plan page's evidence.
    """
    build = load_build()
    material = continued_material()
    plans, out = written_plan(build, tmp_path, monkeypatch, material=material, snapshot="continued")
    plan = plans["a4"]
    pages = plan_pages(build, plan)
    halves = [row for page in pages for row in page["blocks"] if row["part"] is not None]
    assert halves, "the case needs a continued paragraph: this plan must split one"
    halves[0]["split_after"] = int(halves[0]["split_after"] or 0) + 1
    drawn_dom(out, "continued", "a4", pages)

    measured = build.measured_from_dom("continued", material)
    stated = build.plan_identities(plan, material, "a4")

    assert any(identity.fragments for identity in stated.values()), "a fragment is stated"
    assert len(measured["pages"]["a4"]) == len(stated) - 1, (
        "the page that cut the paragraph elsewhere is lost, and only that page"
    )
    assert {row["field"] for row in measured["unverified"]["a4"]} == {"fragments"}, (
        "the refusal names the fragment, so the reader knows what to re-probe"
    )


def test_a_page_that_drew_other_devices_is_not_filed(monkeypatch, tmp_path):
    """Class 2: a dropped pull quote keeps the block set and changes the height.

    The plan page prints a display repeat; the drawn page holds the same blocks and printed none.
    The page is a different page, so nothing is filed under it.
    """
    build = load_build()
    material = fixture("synthetic")
    plans, out = written_plan(build, tmp_path, monkeypatch, material=material)
    pages = plan_pages(build, plans["a4"])
    quoted = next((page for page in pages if page["repeats"]), None)
    assert quoted is not None, "the case needs a page with a display repeat"
    quoted["repeats"] = []
    drawn_dom(out, "synthetic", "a4", pages)

    measured = build.measured_from_dom("synthetic", material)
    stated = build.plan_identities(plans["a4"], material, "a4")

    assert len(measured["pages"]["a4"]) == len(stated) - 1
    assert {row["field"] for row in measured["unverified"]["a4"]} == {"devices"}


def test_a_snapshot_that_cannot_state_its_fragments_is_unverified(monkeypatch, tmp_path):
    """Class 2: naming the missing field is not the same as skipping it.

    A snapshot taken before the probe read `data-split-after` has the piece index and no cut. The
    plan says where it cut and the page cannot answer, so the page is unverified with the field
    named — and only that page: a snapshot that cannot compare one field still measures the rest.
    """
    build = load_build()
    material = continued_material()
    plans, out = written_plan(build, tmp_path, monkeypatch, material=material, snapshot="continued")
    pages = plan_pages(build, plans["a4"])
    for page in pages:
        for row in page["blocks"]:
            if row["part"] is not None:
                del row["split_after"]
    drawn_dom(out, "continued", "a4", pages)

    measured = build.measured_from_dom("continued", material)

    stated = build.plan_identities(plans["a4"], material, "a4")
    continued = [number for number, row in stated.items() if row.fragments]
    assert continued, "the case needs a page with a fragment"
    assert len(measured["pages"]["a4"]) == len(stated) - len(continued)
    assert {row["field"] for row in measured["unverified"]["a4"]} == {"fragments.split_after_lines"}


def test_a_snapshot_that_cannot_state_its_devices_is_unverified(monkeypatch, tmp_path):
    """Class 2: `repeats: []` is an answer and an absent `repeats` is not.

    The first says the page printed no display repeat; the second says the snapshot cannot tell.
    Only the first may be compared with the plan.
    """
    build = load_build()
    material = fixture("synthetic")
    plans, out = written_plan(build, tmp_path, monkeypatch, material=material)
    pages = plan_pages(build, plans["a4"])
    for page in pages:
        del page["repeats"]
    drawn_dom(out, "synthetic", "a4", pages)

    measured = build.measured_from_dom("synthetic", material)

    assert measured["pages"].get("a4", {}) == {}
    assert {row["field"] for row in measured["unverified"]["a4"]} == {"devices"}


def test_the_plan_records_the_material_it_was_cut_from():
    """Class 8: the plan states which material it describes, so a later pass can refuse it.

    One function computes the digest and both ends call it (`intent.material_digest`), so the two
    values agree because the rule is the same, not because both sides promise to compute it alike.
    An edited block changes it; a re-read file does not.
    """
    build = load_build()
    material = fixture("synthetic")
    plan = surface_plan(build_intent(material, shape="a4"), shape="a4")

    assert plan["material_sha256"] == build.material_sha256(material)
    assert build.material_sha256(edited(material)) != plan["material_sha256"]
    assert build.material_sha256(json.loads(json.dumps(material))) == plan["material_sha256"], (
        "a re-read material is the same material: formatting is not the identity"
    )


def test_a_page_that_printed_another_head_is_not_filed(monkeypatch, tmp_path):
    """Class 2 and Q61 #3: the words above the body cost lines, so a page that printed others is
    another page.

    The plan states the head this material prints; the drawing printed a different title on the
    same blocks. The block set matches, the height does not.
    """
    build = load_build()
    material = fixture("synthetic")
    plans, out = written_plan(build, tmp_path, monkeypatch, material=material)
    pages = plan_pages(build, plans["a4"])
    titled = next((page for page in pages if page["head"]), None)
    assert titled is not None, "the case needs a page with a head"
    titled["head"] = "A title this material does not print"
    drawn_dom(out, "synthetic", "a4", pages)

    measured = build.measured_from_dom("synthetic", material)
    stated = build.plan_identities(plans["a4"], material, "a4")

    assert len(measured["pages"]["a4"]) == len(stated) - 1
    assert {row["field"] for row in measured["unverified"]["a4"]} == {"head"}


def test_a_plan_that_states_no_head_files_no_page_height(monkeypatch, tmp_path):
    """Q68: a head nobody could read is `unverified` naming the field, not three empty strings.

    The plan's lead region states the words the page prints above its body. Blanked, the plan
    cannot say what the head says, and a key that guessed would vouch for a page it never saw.
    """
    build = load_build()
    material = fixture("synthetic")
    plans, out = written_plan(build, tmp_path, monkeypatch, material=material)
    headless = json.loads(json.dumps(plans["a4"]))
    for name in ("title", "deck", "byline"):
        headless["pages"][0]["regions"][0]["blocks"][name] = ""
    (out / "synthetic" / "plan-a4.json").write_text(json.dumps(headless, indent=2) + "\n")
    drawn_dom(out, "synthetic", "a4", plan_pages(build, headless))

    measured = build.measured_from_dom("synthetic", material)

    assert build.plan_identities(headless, material, "a4") == {}, "no key without a head"
    assert measured["pages"].get("a4", {}) == {}
    assert {row["field"] for row in measured["unverified"]["a4"]} == {"head"}
