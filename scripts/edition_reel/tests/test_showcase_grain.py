"""The showcase's grain row: a second page states its own strength, no code.

Split from `test_showcase_vocabulary.py` (at its recorded budget) because this case runs fast
without the browser shots. Both definitions live under the untracked `harness-local/`, so the
module skips in a fresh clone instead of exiting inside `showcase_png.compose`.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(REPO / "backend"))

import showcase_png  # noqa: E402  # pyrefly: ignore[missing-import]

pytestmark = pytest.mark.skipif(
    not all((showcase_png.SHOWCASES / name).is_file() for name in ("cover-a.json", "atelier.json")),
    reason="the showcase definitions are not in this clone (harness-local/ is untracked)",
)


def test_second_consumer_a_second_page_states_its_own_grain() -> None:
    """Two pages, two strengths, no code: the atelier's plate keeps its own grain row.

    The cover's field states 0.10 (the photograph already carries its own screen); the atelier's
    profile panel states a light print grain on paper. Both compose through their own definitions
    and the plan carries each page's number, which is what makes the row a form rather than a
    constant with a name.
    """
    values = {}
    for name in ("cover-a", "atelier"):
        bundle, _day = showcase_png.compose(name, "a4")
        page = bundle["frames"][0]["plan"]["pages"][0]
        values[name] = _grain_alphas(page["primitives"])
    assert values["cover-a"] == [0.1], values["cover-a"]
    assert values["atelier"] and values["atelier"] != values["cover-a"], values["atelier"]


def _grain_alphas(rows: list[dict[str, object]]) -> list[float]:
    """Every stated grain strength on a page, in drawing order."""
    found: list[float] = []
    for one in rows:
        treatment = one.get("filter")
        if isinstance(treatment, dict) and treatment.get("kind") == "noise":
            found.append(float(treatment["alpha"]))
        children = one.get("children")
        if isinstance(children, list):
            found.extend(_grain_alphas(children))
    return found
