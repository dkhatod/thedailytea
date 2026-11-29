"""FormRoute lane 1: the form routes are a style fragment beside `EndPanel.forms`.

The card's fifth red test. `EndPanel.forms` keeps its band/stack/back meaning; a
route is a separate, typed list in the same style. Neither may overwrite the other.
"""

from __future__ import annotations

import copy

import pytest
from pydantic import ValidationError

from app.curated.contracts.style import Style
from app.curated.styles import merge_fragment, style_document
from tests.curated_form_fixtures import ROUTE


def test_forms_fragment_merges_beside_end_panel_forms() -> None:
    """A style holds route records and the end panel's own forms at the same time."""
    document = style_document()
    end_forms = list(document["pages"]["end"]["forms"])
    document.pop("form_routes", None)  # the loaded style already ships the same card route
    merge_fragment(document, "forms", {"form_routes": [copy.deepcopy(ROUTE)]})
    assert document["form_routes"]
    try:
        style = Style.model_validate(document)
    except ValidationError as error:
        pytest.fail(f"Style refuses form_routes beside EndPanel.forms: {error.errors()[0]}")
    assert [route.route_id for route in style.form_routes] == ["anime.grid"]
    assert list(style.pages.end.forms) == end_forms
    assert end_forms, "the house style states end-panel forms"
