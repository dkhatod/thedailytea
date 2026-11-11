"""The two facts a stance carries that are not sizes: the head's face, the column's alignment.

`[type] title_italic` and `[measure] justify` exist because the direction sheets state them and no
number in the ten-step scale can: Field Notes' head is italic (sheet 4, line 86) and its body is set
left (line 87), while Broadside's is roman and justified (sheet 1). Both are read by the renderer,
so a file that says them wrongly prints the wrong paper — which is why each is a refused field and
not a loose read. `[type] feature_px` is checked here too: it is the one size a sheet contradicted
(every sheet sets 58, `typography.STUDY_PX` said 68).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.composition.stance.stance_file import (
    STANCE_DIR,
    dump_stance,
    load_stance,
    parse_stance,
)
from app.composition.stance.stances import StanceError

BROADSIDE = STANCE_DIR / "broadside.toml"
FIELD_NOTES = STANCE_DIR / "field-notes.toml"


def edited(path: Path, **replacements: str) -> str:
    """The stance's text with a key's line replaced, for the refusals below."""
    text = path.read_text(encoding="utf-8")
    for old, new in replacements.items():
        assert old in text, old
        text = text.replace(old, new, 1)
    return text


# --- What the two shipped voices say ------------------------------------------------------


@pytest.mark.parametrize("path", [BROADSIDE, FIELD_NOTES], ids=lambda p: p.stem)
def test_the_statistic_is_58_in_every_shipped_stance(path: Path) -> None:
    """Every sheet sets `.stat .v` at 58px (directions-scale.html line 30). 68 was STUDY_PX."""
    assert load_stance(path).scale.size("feature") == 58.0


def test_the_voices_differ_in_face_and_alignment() -> None:
    broadside = load_stance(BROADSIDE)
    field_notes = load_stance(FIELD_NOTES)
    assert (broadside.title_italic, broadside.justify) == (False, True)
    assert (field_notes.title_italic, field_notes.justify) == (True, False)
    # The sizes stay the paper's: the study harmonised them on purpose (lines 111-112).
    assert [step.px for step in broadside.scale.steps] == [
        step.px for step in field_notes.scale.steps
    ]


def test_the_two_keys_are_written_where_they_are_read() -> None:
    """A round trip that put `justify` under `[type]` would still parse, and mean nothing."""
    text = dump_stance(load_stance(FIELD_NOTES))
    type_block, rest = text.split("[measure]", 1)
    assert "title_italic = true" in type_block
    assert "justify = false" in rest.split("[pages]", 1)[0]
    assert dump_stance(parse_stance(text)) == text


# --- The refusals -------------------------------------------------------------------------


def test_a_face_that_is_not_a_boolean_is_refused_by_name() -> None:
    """`title_italic = "false"` is a string, and a truthy one: it would print italic."""
    text = edited(FIELD_NOTES, **{"title_italic = true": 'title_italic = "false"'})
    with pytest.raises(StanceError) as refused:
        parse_stance(text, source="field-notes.toml")
    reason = refused.value.reason
    assert reason["code"] == "bad_value"
    assert isinstance(reason["params"], dict)
    assert reason["params"]["key"] == "type.title_italic"
    assert reason["params"]["want"] == "a boolean"


def test_an_alignment_that_is_not_a_boolean_is_refused_by_name() -> None:
    text = edited(FIELD_NOTES, **{"justify = false": "justify = 0"})
    with pytest.raises(StanceError) as refused:
        parse_stance(text, source="field-notes.toml")
    reason = refused.value.reason
    assert reason["code"] == "bad_value"
    assert isinstance(reason["params"], dict)
    assert reason["params"]["key"] == "measure.justify"


@pytest.mark.parametrize("key", ["title_italic", "justify"])
def test_a_missing_key_is_refused_rather_than_defaulted(key: str) -> None:
    """A stance that does not say is not a stance that said the default: the file is closed.

    The line goes, comment and all: a stance that loses the key must not fall back to roman and
    justified, because the file would then describe a paper nobody chose.
    """
    lines = FIELD_NOTES.read_text(encoding="utf-8").splitlines(keepends=True)
    text = "".join(line for line in lines if not line.startswith(f"{key} ="))
    assert not any(line.startswith(f"{key} =") for line in text.splitlines())
    with pytest.raises(StanceError) as refused:
        parse_stance(text, source="field-notes.toml")
    reason = refused.value.reason
    assert reason["code"] == "missing_key"
    assert isinstance(reason["params"], dict)
    assert str(reason["params"]["key"]).endswith(key)
