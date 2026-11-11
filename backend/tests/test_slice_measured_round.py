"""A measured round is a promise about its numbers, and it refuses rather than fall back silently.

Found at `1bd07a9` (`TASK-DK0292`): the DOM on disk named plan `f46ee5b8`, the code had moved, and
`build.py --measured` bound **zero** block heights and planned from estimates anyway. Every table
produced from such a run is estimate-pass data wearing a measured label, and page counts were quoted
from two of them.

So `--measured` is enforced here, not documented: the round refuses **before it writes anything**,
naming the snapshot, both plan digests, the surface it drew on, and the command that re-probes. The
estimate pass is untouched and says what it is.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from tests import test_slice_build_cache as cache

ROOT = Path(__file__).resolve().parents[2]


def _material() -> dict:
    """The frozen `sparse` material: real, tiny, and legal in both boxes.

    Invented prose is not enough here: the stance's measure has a floor, and a two-paragraph day
    is refused by it at 390px — a real question about the choice, not this round's subject.
    """
    path = ROOT / "harness-local" / "freeze" / "sparse" / "material.json"
    if not path.exists():
        from pytest import skip

        skip("harness-local/freeze/sparse is absent: the private corpus is git-ignored")
    return json.loads(path.read_text())


def _rigged(tmp_path: Path) -> tuple[Path, Path]:
    """A `ROOT`/`OUT` pair with a snapshot whose DOM names a plan that no longer stands."""
    root = tmp_path
    out = root / "harness-local" / "slice" / "out"
    snapshot = out / "probe"
    snapshot.mkdir(parents=True)
    for shape in ("a4", "phone"):
        (snapshot / f"plan-{shape}.json").write_text(json.dumps({"stands": shape}))
        (snapshot / f"dom-{'1440' if shape == 'a4' else '390'}.json").write_text(
            json.dumps(
                {
                    "plan_path": f"/harness-local/slice/out/probe/plan-{shape}.json",
                    "plan_sha256": "0" * 64,
                    "surface_sha256": "1" * 64,
                    "pages": [],
                }
            )
        )
    return root, out


def test_a_measured_round_refuses_and_names_both_digests(tmp_path, monkeypatch):
    """Falsifier 1: the refusal names the snapshot, both plan digests, and what to run."""
    build = cache.load_build()
    root, out = _rigged(tmp_path)
    monkeypatch.setattr(build, "ROOT", root)
    monkeypatch.setattr(build, "OUT", out)
    measured = {
        "heights": {},
        "devices": {},
        "furniture": {},
        "pages": {},
        "unverified": {
            "a4": [
                {
                    "page": None,
                    "field": "plan",
                    "why": "the DOM names no plan that still hashes to its digest",
                }
            ]
        },
    }
    rows = build.measured_refusals("probe", measured)
    assert len(rows) == 2, "both shapes are named, bound or not"
    drawn = "0" * 64
    stands = hashlib.sha256((out / "probe" / "plan-a4.json").read_bytes()).hexdigest()
    a4 = next(row for row in rows if "probe a4:" in row)
    assert drawn[:12] in a4, "the plan the DOM drew"
    assert stands[:12] in a4, "the plan that stands now"
    assert "1" * 12 in a4, "the surface it drew on"
    assert "probe-dom.mjs" in a4 and "1440" in a4, "the command that fixes it"
    assert "no block height was bound" in next(row for row in rows if "probe phone:" in row)


def test_a_round_that_can_bind_every_shape_does_not_refuse(tmp_path, monkeypatch):
    """The valid case: a DOM that binds is a measured round, with a count and not a claim."""
    build = cache.load_build()
    root, out = _rigged(tmp_path)
    monkeypatch.setattr(build, "ROOT", root)
    monkeypatch.setattr(build, "OUT", out)
    measured = {"heights": {"a4": {0: 41.0, 1: 68.0}, "phone": {0: 54.0}}, "unverified": {}}
    assert build.measured_refusals("probe", measured) == []
    label = build.pass_label("probe", measured, use_measured=True)
    assert "2 a4" in label and "1 phone" in label, label
    assert "measured pass" in label


def test_the_estimate_pass_still_runs_and_says_what_it_is(tmp_path, monkeypatch, capsys):
    """Falsifier 3: no `--measured`, a working build, and every number labelled an estimate."""
    build = cache.load_build()
    _root, out = _rigged(tmp_path)
    # `ROOT` stays the repository: the estimate pass reads the surface's own source to hash the
    # shape derivation, and only the artifacts belong in the temporary directory here.
    monkeypatch.setattr(build, "OUT", out)
    material = tmp_path / "material.json"
    material.write_text(json.dumps(_material()))
    code = build.main(["--material", str(material), "--snapshot-name", "probe"])
    printed = capsys.readouterr()
    assert "estimate pass" in printed.out, printed.out[-400:]
    assert code in (0, 1), "the estimate pass is a build, not a refusal"
    assert (out / "probe" / "plan-a4.json").is_file(), "it wrote the plan it planned"


def test_a_refused_round_writes_nothing(tmp_path, monkeypatch, capsys):
    """Falsifier 4: the exit is before the first write, so the directory is untouched."""
    build = cache.load_build()
    root, out = _rigged(tmp_path)
    monkeypatch.setattr(build, "ROOT", root)
    monkeypatch.setattr(build, "OUT", out)
    before = {path.name: path.stat().st_mtime_ns for path in (out / "probe").iterdir()}
    material = tmp_path / "material.json"
    material.write_text(json.dumps(_material()))
    code = build.main(["--measured", "--material", str(material), "--snapshot-name", "probe"])
    assert code == build.MEASURED_REFUSED
    after = {path.name: path.stat().st_mtime_ns for path in (out / "probe").iterdir()}
    assert after == before, "a refused round wrote something"
    assert set(after) == {"plan-a4.json", "plan-phone.json", "dom-1440.json", "dom-390.json"}
    printed = capsys.readouterr()
    assert "refused before writing" in printed.err
    assert "0" * 12 in printed.err and "probe-dom.mjs" in printed.err


def test_a_miss_names_the_page_the_field_and_both_values():
    """A refusal that says "these blocks, fragments and devices together" hides its own cause.

    The closest plan page is the one holding these blocks, so the miss names that page, the field
    it disagrees about, and the two values — the difference between re-probing and re-paginating
    (`TASK-DK0299`).
    """
    build = cache.load_build()
    from app.composition.intent.folding import PageIdentity, head_digests
    from app.composition.intent.geometry import box

    identity = PageIdentity(
        blocks=((0, "a"), (1, "b")),
        role="reading",
        box=box("a4").as_dict(),
        head=head_digests("Be outside for the sunrise", "A deck", "A byline"),
    )
    drawn = build.DrawnPage(
        blocks=(0, 1),
        fragments=(),
        devices=(),
        head=head_digests("Be outside for the sunrise", "", ""),
    )
    message = build._miss({9: identity}, drawn)
    assert message.startswith("head:"), message
    assert "plan page 9" in message, message
    assert "deck" in message and "byline" in message, "the differing lines are named"
    assert "title" not in message, "the line that agrees is not blamed"
    assert "blocks: no plan page holds" in build._miss({}, drawn), "an unheld page says so"
