"""The shape pass: every picture the material carries gets a shape, or the reason it has none.

A plan excludes a picture, so the page never draws it, so the DOM never reports its size. That is
why `image-shapes.json` is a *separate* pass over the material's own URLs, and why the pass is the
only source that can see an advertisement it is meant to exclude.

Failure classes at risk, named before the tests were written (`evidence-discipline`):

* **9, silent omission** — a picture the browser could not load must stay in the store with its
  reason and be counted. A store that merely lacks it is the defect that let a sponsor banner
  print (`image-heavy` went 14 -> 17 pages). Three falsifiers: the pass's own record, the store
  that `build.py` re-writes from the DOM afterwards (the second writer must not erase why), and the
  freeze gate, which must fail rather than be talked about.
* **8, stale record** — the pass is written under the derivation `build.py` computes, so the
  existing refusal still protects it. The falsifier changes how a size is *read* and asserts the
  pass's own output is refused, by the same check the cache already uses; an identity change must
  not refuse it, because the store is keyed by URL (Q53).
* **2, unbound claim** — `verified: true` must mean *every source picture* has a shape. Completeness
  is claimed per source URL, not per collapsed identity: two URLs that one asset-identity covers
  must each be measured, and an identity-keyed claim lets one picture answer for another. No host
  is known to size by query, so the collapsing pair is made by an entry the test injects (Q52);
  the falsifier measures one of the two and asserts the other is unmeasured.
* **1, two authors** — the pass must not re-derive identity or the derivation in JavaScript. The
  falsifier gives one asset two wrapper URLs and asserts one identity and two occurrences, and
  asserts the derivation the work order carries is the one `build.py` computes.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

from app.composition.intent import identity

ROOT = Path(__file__).resolve().parents[2]

#: Two URLs for one asset: the Substack fetch wrapper differs only in its resize width, and the
#: wrapper is the one transformation that is trusted, because it states the asset it serves. The
#: pass must measure both — an occurrence is a URL, and a resize token is where a collision is most
#: likely (Q52, Q53).
WRAPPED = (
    "https://substackcdn.com/image/fetch/w_1456,c_limit,f_auto/https%3A%2F%2Fcdn.example%2Fa.png",
    "https://substackcdn.com/image/fetch/w_800,c_limit,f_auto/https%3A%2F%2Fcdn.example%2Fa.png",
)


def load_build() -> Any:
    """`scripts/slice/build.py` is a script, not a package module: load it by path, once."""
    spec = importlib.util.spec_from_file_location(
        "slice_build_shape_pass_under_test", ROOT / "scripts" / "slice" / "build.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def material(*urls: str) -> dict[str, Any]:
    """A material carrying one picture per URL, in source order."""
    return {
        "schema": 1,
        "name": "shapes",
        "items": [
            {
                "id": "item-00",
                "body": [{"kind": "image", "url": url} for url in urls]
                + [{"kind": "paragraph", "text": "A sentence the surface can draw."}],
            }
        ],
    }


def store_of(tmp_path: Path, snapshot: str = "shapes") -> dict[str, Any]:
    return json.loads((tmp_path / snapshot / "image-shapes.json").read_text())


def test_a_measured_store_verifies_and_leaves_nothing_missing(monkeypatch, tmp_path):
    """Class 2: the claim `verified` is only worth the pictures it covers.

    Asserted at the consumer, not only at the file: the reason this pass exists is that
    `picture_shapes` reports a shape for every block, so a store that verifies must leave the
    material with no source URL unmeasured and no identity unusable.
    """
    build = load_build()
    monkeypatch.setattr(build, "OUT", tmp_path)
    one, two = "https://cdn.example/one.png", "https://cdn.example/two.jpg"
    carried = material(one, two)

    summary = build.record_shapes(
        "shapes",
        carried,
        measured={one: [1230, 296], two: [2000, 1333]},
        failed={},
        searched=("measure-shapes",),
    )

    record = store_of(tmp_path)
    assert record["verified"] is True
    assert record["missing"] == []
    assert record["unmeasured"] == {}
    assert record["conflicts"] == []
    assert record["shapes"] == {one: [1230, 296], two: [2000, 1333]}
    assert summary["verified"] is True
    assert (summary["measured_count"], summary["unmeasured_count"]) == (2, 0)

    found = build.picture_shapes(carried, "shapes")
    assert set(found.evidence) == {build.asset_identity(one), build.asset_identity(two)}
    assert found.conflicts == ()


def test_an_unmeasurable_picture_is_recorded_with_its_reason_and_counted(
    monkeypatch, tmp_path, capsys
):
    """Class 9: the picture the browser could not load stays visible in the store.

    The falsifier is the failure itself: a host that does not resolve. Dropping the entry would
    leave a store that verifies while a picture has no shape, which is exactly how the sponsor
    banner escaped.
    """
    build = load_build()
    monkeypatch.setattr(build, "OUT", tmp_path)
    good, gone = "https://cdn.example/banner.png", "https://offline.example/gone.png"
    carried = material(good, gone)

    summary = build.record_shapes(
        "shapes",
        carried,
        measured={good: [1500, 500]},
        failed={gone: "net::ERR_NAME_NOT_RESOLVED"},
        searched=("measure-shapes",),
    )

    record = store_of(tmp_path)
    assert record["verified"] is False
    assert record["missing"] == [gone]
    assert record["unmeasured"] == {gone: "net::ERR_NAME_NOT_RESOLVED"}
    assert summary["unmeasured_count"] == 1 and summary["measured_count"] == 1

    printed = capsys.readouterr().out
    assert gone in printed and "net::ERR_NAME_NOT_RESOLVED" in printed, (
        "the reason is printed, not only stored"
    )


def test_the_dom_rewrite_does_not_erase_why_a_picture_has_no_shape(monkeypatch, tmp_path):
    """Class 9 from the other end: `build.py` re-writes this store after every probe.

    A pass records the reason; the next build merges the DOM in and writes the store again. If
    that writer starts from an empty reason map, the loop erases the one fact the reader of the
    store needs. The falsifier records once with a failure and once without, as the build does.
    """
    build = load_build()
    monkeypatch.setattr(build, "OUT", tmp_path)
    gone = "https://offline.example/gone.png"
    carried = material(gone)

    build.record_shapes(
        "shapes",
        carried,
        measured={},
        failed={gone: "net::ERR_NAME_NOT_RESOLVED"},
        searched=("measure-shapes",),
    )
    build.record_shapes("shapes", carried, measured={}, failed={}, searched=("dom-1440.json",))

    record = store_of(tmp_path)
    assert record["missing"] == [gone]
    assert record["unmeasured"] == {gone: "net::ERR_NAME_NOT_RESOLVED"}, (
        "the reason survives the writer that has none of its own"
    )
    assert record["searched"] == ["dom-1440.json"], "the sources are this pass's, not the old one's"


def colliding(monkeypatch: Any) -> tuple[str, str]:
    """Two URLs for one asset, and the evidence entry that makes them one.

    No host is known to size by query, so `?w=cat` and `?w=dog` are **two pictures** today (Q52).
    The pair still collapses when a host has an entry, and the entry is made here rather than
    shipped: a host we cannot evidence is a false statement about somebody's CDN, and the same rule
    has to hold for the known and the unknown branch.
    """
    first, second = (
        "https://cdn.example/photo.png?w=cat",
        "https://cdn.example/photo.png?w=dog",
    )
    monkeypatch.setattr(
        identity,
        "RESIZE_EVIDENCE",
        {"cdn.example": identity.ResizeEvidence(query_parameters=frozenset({"w"}))},
    )
    return first, second


def test_a_picture_whose_own_url_was_measured_nowhere_is_unmeasured_whatever_shares_its_identity(
    monkeypatch, tmp_path, capsys
):
    """Class 2: completeness is claimed per source picture, not per collapsed identity.

    Two URLs of one asset collapse to one identity on a host that is known to size by `w`, so the
    first URL's shape could answer for the second. It must not: a picture nobody measured is
    unmeasured, the store is not verified, and the check stays red. The falsifier is the identity
    that is *known* to be one asset — the known-host branch — so a producer cannot hide behind
    "the identities differ anyway".
    """
    build = load_build()
    monkeypatch.setattr(build, "OUT", tmp_path)
    first, second = colliding(monkeypatch)
    assert build.asset_identity(first) == build.asset_identity(second), (
        "the fixture only bites while the two URLs really do collide"
    )
    carried = material(first, second)
    monkeypatch.setattr(build, "material_for", lambda name: (carried, "test"))

    summary = build.record_shapes(
        "shapes", carried, measured={first: [1230, 296]}, failed={}, searched=("measure-shapes",)
    )

    record = store_of(tmp_path)
    assert record["missing"] == [second], "the unmeasured picture is named by its own URL"
    assert record["verified"] is False
    assert summary["verified"] is False
    assert summary["unmeasured_count"] == 1
    assert build.main(["--shapes-check", "shapes"]) == 1
    assert second in capsys.readouterr().out, "the unmeasured picture is named by the gate too"


def test_the_check_fails_while_a_picture_has_no_measured_shape(monkeypatch, tmp_path, capsys):
    """Class 9: the freeze block is a command's exit code, not a sentence in a log.

    The falsifier is the policy for a picture that genuinely cannot be measured: it is named,
    counted and blocking. Then the same command is run on a complete store and must pass, so the
    exit code says which state the round is in rather than always failing.
    """
    build = load_build()
    monkeypatch.setattr(build, "OUT", tmp_path)
    good, gone = "https://cdn.example/banner.png", "https://offline.example/gone.png"
    carried = material(good, gone)
    monkeypatch.setattr(build, "material_for", lambda name: (carried, "test"))

    build.record_shapes(
        "shapes",
        carried,
        measured={good: [1500, 500]},
        failed={gone: "http 404"},
        searched=("measure-shapes",),
    )
    assert build.main(["--shapes-check", "shapes"]) == 1
    printed = capsys.readouterr().out
    assert gone in printed and "http 404" in printed, "an unmeasured picture is named with why"

    build.record_shapes(
        "shapes",
        carried,
        measured={good: [1500, 500], gone: [800, 600]},
        failed={},
        searched=("measure-shapes",),
    )
    assert build.main(["--shapes-check", "shapes"]) == 0


def test_the_check_fails_when_a_snapshot_has_no_store_at_all(monkeypatch, tmp_path):
    """Class 9: an absent store is the strongest form of "nobody measured this".

    A snapshot with pictures and no `image-shapes.json` must not read as complete because nothing
    contradicts it.
    """
    build = load_build()
    monkeypatch.setattr(build, "OUT", tmp_path)
    carried = material("https://cdn.example/one.png")
    monkeypatch.setattr(build, "material_for", lambda name: (carried, "test"))

    assert build.main(["--shapes-check", "shapes"]) == 1


def test_an_identity_two_different_shapes_share_is_not_given_to_the_plan(
    monkeypatch, tmp_path, capsys
):
    """Class 2: a collision may not be resolved by picking one picture's dimensions.

    Both URLs measured, both different, one identity — the plan asks by identity and cannot say
    which picture it means. Neither size may be used, the identity is named, and the freeze is
    blocked rather than quietly planned on a guess.
    """
    build = load_build()
    monkeypatch.setattr(build, "OUT", tmp_path)
    first, second = colliding(monkeypatch)
    carried = material(first, second)
    monkeypatch.setattr(build, "material_for", lambda name: (carried, "test"))

    build.record_shapes(
        "shapes",
        carried,
        measured={first: [1230, 296], second: [900, 1200]},
        failed={},
        searched=("measure-shapes",),
    )

    found = build.picture_shapes(carried, "shapes")
    assert found.conflicts == (build.asset_identity(first),)
    assert found.evidence == {}, "neither picture may borrow the other's dimensions"
    assert build.main(["--shapes-check", "shapes"]) == 1
    assert build.asset_identity(first) in capsys.readouterr().out


def test_a_failed_fetch_does_not_erase_the_shape_already_measured(monkeypatch, tmp_path):
    """A failed fetch and an unmeasured picture are different claims.

    The shape is a fact about the asset under this derivation; `net::ERR_BLOCKED_BY_ORB` this
    minute is a fact about one request. Starting the next write from `measured` instead of the
    store would throw away every shape a transient outage touched, and un-verify a round that had
    already measured it.
    """
    build = load_build()
    monkeypatch.setattr(build, "OUT", tmp_path)
    url = "https://cdn.example/banner.png"
    carried = material(url)

    build.record_shapes(
        "shapes", carried, measured={url: [2000, 182]}, failed={}, searched=("measure-shapes",)
    )
    build.record_shapes(
        "shapes",
        carried,
        measured={},
        failed={url: "net::ERR_BLOCKED_BY_ORB"},
        searched=("measure-shapes",),
    )

    record = store_of(tmp_path)
    assert record["shapes"] == {url: [2000, 182]}
    assert record["missing"] == [] and record["unmeasured"] == {}
    assert record["verified"] is True


def test_the_pass_output_is_refused_when_the_measurement_changes(monkeypatch, tmp_path):
    """Class 8 and class 1: one derivation, computed by `build.py`, checked by its own reader.

    The store the pass writes must be refused by `_load_evidence` after the way a size is read
    changes — the same check, not a second copy of it — and the derivation in the file must move
    with the reader, which is what proves the pass did not hard-code one. What it must **not** move
    for is the identity rule: the store is keyed by URL, so an identity change is not its business.
    """
    build = load_build()
    monkeypatch.setattr(build, "OUT", tmp_path)
    url = "https://cdn.example/one.png"
    path = tmp_path / "shapes" / "image-shapes.json"

    build.record_shapes(
        "shapes", material(url), measured={url: [4, 2]}, failed={}, searched=("measure-shapes",)
    )
    record = store_of(tmp_path)
    assert record["derivation"] == build._shape_derivation()
    assert record["schema"] == build.SHAPE_SCHEMA
    assert build._load_evidence(path) == ({url: [4, 2]}, None)

    monkeypatch.setattr(
        identity, "RESIZE_EVIDENCE", {"cdn.example": identity.ResizeEvidence(path_tokens=True)}
    )
    assert build._load_evidence(path) == ({url: [4, 2]}, None), (
        "an identity change does not invalidate a URL-keyed store"
    )

    reads = build.shape_evidence_from_dom

    def half(drawn: Any) -> dict[str, list[int]]:
        return {key: [size[0] // 2, size[1]] for key, size in reads(drawn).items()}

    monkeypatch.setattr(build, "shape_evidence_from_dom", half)
    assert build._load_evidence(path) == ({}, "another derivation")


def test_two_runs_write_identical_bytes(monkeypatch, tmp_path):
    """Class 8's cheap half: a pass run twice is a pass run once.

    Re-running the loop must not churn the store. The falsifier is a second write with the same
    measurements in the other order, which only survives if the writer sorts.
    """
    build = load_build()
    monkeypatch.setattr(build, "OUT", tmp_path)
    a, b = "https://cdn.example/a.png", "https://cdn.example/b.png"
    carried = material(a, b)
    path = tmp_path / "shapes" / "image-shapes.json"

    build.record_shapes(
        "shapes",
        carried,
        measured={a: [10, 20], b: [30, 40]},
        failed={},
        searched=("measure-shapes",),
    )
    first = path.read_bytes()
    build.record_shapes(
        "shapes",
        carried,
        measured={b: [30, 40], a: [10, 20]},
        failed={},
        searched=("measure-shapes",),
    )
    assert path.read_bytes() == first


def test_two_wrapper_urls_of_one_asset_are_two_occurrences_and_one_identity(monkeypatch, tmp_path):
    """Class 1: the pass is told the identity and the URL, and stores by the URL.

    The identity rule is `build.py`'s answer, never JavaScript's. The URL is what a measurement
    belongs to, so a store keyed by URL answers exactly for the picture it measured.
    """
    build = load_build()
    monkeypatch.setattr(build, "OUT", tmp_path)

    targets = build.shape_targets(material(*WRAPPED))

    assert targets == WRAPPED, "every source URL, in order, even when two share one identity"
    assert build.asset_identity(WRAPPED[0]) == build.asset_identity(WRAPPED[1])


def test_the_pass_is_told_the_column_width_and_the_derivation(monkeypatch, tmp_path):
    """The work order is `build.py`'s answer, so the script invents neither number.

    The column width is the picture's full-width height denominator (`content_w * h / w`), and the
    derivation is what makes the store refusable. Both are handed over, not re-typed.
    """
    build = load_build()
    monkeypatch.setattr(build, "OUT", tmp_path)
    url = "https://cdn.example/one.png"

    order = build.shape_work(material(url), "shapes")

    assert order["derivation"] == build._shape_derivation()
    assert order["width"] == build.box("a4").content_w
    assert order["pictures"] == [{"url": url, "identity": build.asset_identity(url)}]
    assert order["store"].endswith("shapes/image-shapes.json")
