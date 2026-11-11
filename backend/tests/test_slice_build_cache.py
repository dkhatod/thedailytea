"""The picture-shape cache: what its key hashes, and what a refusal can actually recover.

Two failure classes, named before the tests were written (`evidence-discipline`):

* **8, stale record** — `image-shapes.json` is keyed by `asset_identity`, so a cache written under
  another derivation answers for keys that now mean something else. The falsifier changes the
  normalisation and asserts the store is refused, not merely that a schema number moved.
* **1, two authors** (or **2, unbound claim**) — the refusal message used to say "re-derived from
  the DOM" while reading the very DOM the refusal was about: a picture excluded during that render
  is absent from it, so its shape cannot come back. The falsifier is a cache refusal whose only
  DOM omits a picture; the record must say the evidence is incomplete and name what is missing.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

from app.composition.intent import identity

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
