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
