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
    """One invented item: enough to plan, so the estimate pass can be run without the corpus."""
    return {
        "schema": 1,
        "name": "probe",
        "blurb": "Invented text, so the case reproduces from the repository alone.",
        "sections": [],
        "items": [
            {
                "id": "item-00",
                "title": "A story about a clock",
                "source": "The Harbour Gazette",
                "byline": "A. Correspondent",
                "deck": "",
                "kind": "article",
                "url": "https://example.invalid/probe",
                "body": [
                    {"kind": "paragraph", "text": "The harbour clock is wrong on purpose."},
                    {"kind": "paragraph", "text": "We counted the chimes before dawn."},
                ],
                "image": None,
            }
        ],
    }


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
