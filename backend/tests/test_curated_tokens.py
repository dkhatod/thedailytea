"""One source of truth: the token sheet, its generated CSS, and the mockups that read it.

These are the falsifiers of the mechanism (owner decisions 74 and 77). Each one fails on a
tree where the house style has two authors:

- **stale export** — the committed `tokens.generated.css` is not what `tokens.json` says;
- **a mockup's own copy** — a current mockup declares a value the generated file owns;
- **a record page rewritten** — a mockup that is a record of an earlier design is switched
  by accident, or a current mockup is silently exempted;
- **a colour literal in a style fragment** — the paper's colours have a second home;
- **an unknown reference** — a style fragment names a token that does not exist, and would
  otherwise print a default;
- **a role that is in the sheet but not wired** (or wired but not in the sheet).

The mockups' OWN check (`check.mjs`) still measures space and ink; this file is the sync.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from app.curated.contracts.tokens import NAMESPACES, REFERENCE, TokenError, TokenSheet
from app.curated.styles import load_style, style_document

ROOT = Path(__file__).resolve().parents[2]


def _exporter():
    """The exporter as a module: it lives in `scripts/`, which is a tool and not a package."""
    import importlib.util

    path = ROOT / "scripts" / "export_tokens.py"
    spec = importlib.util.spec_from_file_location("craft1_export_tokens", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.export
MOCKUPS = ROOT / "docs" / "mockups" / "curated-edition"
FRAGMENTS = ROOT / "backend" / "app" / "curated" / "styles" / "magazine"
GENERATED = MOCKUPS / "tokens.generated.css"
SHEET = FRAGMENTS / "tokens.json"

#: The mockups that ARE the house style today: each links the generated CSS and declares no
#: value the sheet owns. A design change reaches them by the sheet, not by a second copy.
CURRENT_MOCKUPS = (
    "mixed.html",
    "magazine.html",
    "edition.html",
    "specimens.html",
    "days.html",
    "phone-reader.html",
    "desks.html",
    "watching.html",
    "covers.html",
    "type-cover.html",
    "picture-shapes.html",
    "bold-moves.html",
    "back-more.html",
)

#: The mockups that keep their own `:root`, and WHY. Rewriting a record page to today's values
#: stops it being a record (evidence-discipline class 8): it is the page an earlier design was
#: judged on, or its subject IS a palette.
RECORD_MOCKUPS = {
    "desk-signatures.html": "the desk signatures are the Look palette itself, printed as values",
    "palette.html": "a swatch catalogue: its subject is the colours, so it prints them",
    "forms-catalogue.html": "a catalogue of colour forms: its subject is its own palette",
    "quiet.html": "a record: the Quiet Look's page as it was drawn (study/reader-notebook)",
    "vivid.html": "a record: the Vivid Look's page as it was drawn",
    "mixed-flatplan.html": "a record: the flat-plan drawing, before the Look system",
    "paged-feature.html": "a record: a paged feature study on its own faces",
    "paged-front.html": "a record: a paged front study on its own faces",
    "paged-notes.html": "a record: a paged notes study on its own faces",
    "paged-programme.html": "a record: a paged programme study on its own faces",
    "settings.html": "a record: the settings v1 sheet",
    "settings-v3.html": "a record: the settings v3 sheet",
    "settings-v4.html": "a record: the settings v4 sheet",
    "settings-v5.html": "a record: the settings v5 sheet",
}

#: A lane that still owns a copy, and the exact declarations it owns. The value is a mapping of
#: mockup -> the properties that lane must delete when it links the sheet. The test FAILS when a
#: file disappears from the list while its declarations are gone (the lane landed) or when a
#: declaration it no longer owns is listed: an exemption cannot outlive its reason.
PENDING: dict[str, dict[str, tuple[str, ...]]] = {}

#: A sheet role with no block: CRAFT3 wires the long read's own standfirst. The test fails the
#: moment a block prints it, so the wiring cannot land quietly.
PENDING_WIRING = {"longread-standfirst": "craft3"}

#: A role another lane wires and the sheet must NOT hold yet: CRAFT2's cover lead. The test
#: fails when the role appears, so the sheet and the plate cannot drift apart.
PENDING_ROLES = {"cover-lead": "craft2"}

COLOUR_LITERAL = re.compile(r"#[0-9a-fA-F]{6}\b")
ROOT_BLOCK = re.compile(r":root\s*\{([^}]*)\}", re.S)


export = _exporter()


def generated_properties() -> set[str]:
    """The custom properties the generated file declares: the names a mockup may not state."""
    body = re.search(r":root\s*\{(.*?)\n\}", GENERATED.read_text(), re.S)
    assert body is not None, "the generated CSS declares no :root"
    return set(re.findall(r"(--[a-z0-9-]+)\s*:", body.group(1)))


# --- 1. the export is not stale ----------------------------------------------------------


def test_the_committed_css_is_exactly_what_the_sheet_exports() -> None:
    """Class 8 (a stale record) and class 1 (two authors): the file is generated, or it is not."""
    sheet = TokenSheet.load(SHEET)
    expected = export(sheet)
    committed = GENERATED.read_text()
    if committed != expected:
        for index, (before, after) in enumerate(
            zip(committed.splitlines(), expected.splitlines(), strict=False), start=1
        ):
            if before != after:
                pytest.fail(
                    f"tokens.generated.css:{index} is stale\n"
                    f"  committed: {before}\n  sheet:     {after}\n"
                    "run `uv run python scripts/export_tokens.py`"
                )
        pytest.fail("tokens.generated.css is stale (a line count differs)")
    assert list(sheet.type), "the sheet names at least one role"


def test_a_hand_edit_of_the_sheet_fails_the_export() -> None:
    """The other direction: the CSS follows the sheet, so a value cannot be changed in one place."""
    sheet = TokenSheet.load(SHEET)
    changed = sheet.model_copy(
        update={
            "type": {
                **sheet.type,
                "body": sheet.type["body"].model_copy(
                    update={"a4": sheet.type["body"].a4.model_copy(update={"size_px": 19.0})}
                ),
            }
        }
    )
    assert export(changed) != GENERATED.read_text()
    assert "--type-body-size: 19px;" in export(changed)


# --- 2. no mockup states a value the generated file owns ----------------------------------


#: A print sheet is the PRINTER's ground, not the screen's: paper and ink on paper are the
#: sheet's own values, and no reader sees them. These blocks are exempt, and named here.
PRINT_GROUND = frozenset({"magazine.html", "edition.html", "specimens.html", "days.html"})


def _declared_in_root(text: str, name: str = "") -> list[tuple[str, int]]:
    """Every custom property a mockup's own `:root` declares, with its line number."""
    found: list[tuple[str, int]] = []
    # Everything from the print sheet's @media onward is the printer's ground: the sheet's own
    # :root there states paper and ink AS PRINTED, which no reader sees.
    print_at = text.find("@media print") if name in PRINT_GROUND else -1
    for block in ROOT_BLOCK.finditer(text):
        if print_at >= 0 and block.start() > print_at:
            continue
        line = text.count("\n", 0, block.start()) + 1
        for var in re.findall(r"(--[a-z0-9-]+)\s*:", block.group(1)):
            found.append((var, line))
    return found


def test_no_current_mockup_declares_a_value_the_sheet_owns() -> None:
    """Owner decision 74's mechanism: a second copy in the mockup makes the check real."""
    owned = generated_properties()
    offenders: list[str] = []
    for name in CURRENT_MOCKUPS:
        path = MOCKUPS / name
        assert path.exists(), f"the current-mockup list names a file that is gone: {name}"
        text = path.read_text()
        assert "tokens.generated.css" in text, f"{name} does not link the generated CSS"
        for var, line in _declared_in_root(text, name):
            if var in owned:
                offenders.append(f"{name}:{line}: {var}")
    assert not offenders, "a mockup restates a token:\n" + "\n".join(offenders)


def test_every_record_and_pending_mockup_is_named() -> None:
    """Three lists, and no mockup outside them: a new page must state which one it belongs to."""
    present = {path.name for path in MOCKUPS.glob("*.html") if not path.name.startswith(".")}
    named = set(CURRENT_MOCKUPS) | set(RECORD_MOCKUPS) | set(PENDING)
    assert present - named == set(), f"unnamed mockups: {sorted(present - named)}"
    assert named - present == set(), f"named but missing: {sorted(named - present)}"
    for name, reason in RECORD_MOCKUPS.items():
        assert reason.strip(), f"{name} is a record with no reason"


def test_a_pending_lane_clears_itself() -> None:
    """An exemption states the declarations it owns, so it cannot outlive the lane."""
    for name, variables in PENDING.items():
        path = MOCKUPS / name
        assert path.exists(), f"PENDING:{name} is gone: delete the exemption"
        text = path.read_text()
        for var in variables:
            assert re.search(rf"{re.escape(var)}\s*:", text), (
                f"PENDING:{name} no longer states {var}: delete the exemption"
            )


#: The name spaces the sheet owns. A mockup's own drawing vars (`--a`, `--c1`, `--picw`) are
#: the mockup's geometry, not the house style, so they are not this test's business.
SHEET_PREFIXES = (
    "--type-",
    "--grid-",
    "--rule",
    "--space-",
    "--paper",
    "--ink",
    "--chalk",
    "--stock",
    "--gold-",
    "--daylight-",
    "--accent",
    "--soft",
    "--hair",
    "--display",
    "--light",
    "--mast",
    "--text",
    "--italic",
)


def test_the_current_mockups_read_only_what_the_sheet_declares() -> None:
    """A house-style `var(--x)` a current mockup reads is declared by the generated file."""
    owned = generated_properties()
    offenders: list[str] = []
    for name in CURRENT_MOCKUPS:
        text = (MOCKUPS / name).read_text()
        read = {
            var
            for var in re.findall(r"var\((--[a-z0-9-]+)", text)
            if var.startswith(SHEET_PREFIXES)
        }
        declared = set(re.findall(r"(--[a-z0-9-]+)\s*:", text))
        offenders += [f"{name}: {var}" for var in sorted(read - owned - declared)]
    assert not offenders, (
        "a current mockup reads a house value the sheet does not declare:\n" + "\n".join(offenders)
    )


# --- 3. the style fragments state references, never values --------------------------------


def test_no_style_fragment_states_a_colour_literal() -> None:
    """The paper's colours live in the sheet. A hex in a fragment is a second author."""
    offenders = []
    for path in sorted(FRAGMENTS.glob("*.json")):
        if path.name == "tokens.json":
            continue
        for match in COLOUR_LITERAL.finditer(path.read_text()):
            line = path.read_text().count("\n", 0, match.start()) + 1
            offenders.append(f"{path.name}:{line}: {match.group(0)}")
    assert not offenders, "a style fragment states a colour:\n" + "\n".join(offenders)


def test_no_style_fragment_states_a_type_role_or_a_frame_s_geometry() -> None:
    """The sheet owns the type roles and each frame's grid: a fragment names the frame only."""
    paper = json.loads((FRAGMENTS / "paper.json").read_text())
    assert "types" not in paper, "paper.json states type roles: the sheet owns them"
    for frame in paper["frames"]:
        assert set(frame) == {"frame_id", "dpi"}, frame


def test_an_unknown_reference_is_a_load_error_not_a_default() -> None:
    """Class 9 (a silent omission): the loader names the path it could not resolve."""
    sheet = TokenSheet.load(SHEET)
    broken = sheet.resolve({"types": {"body": "{type.body.a4.size_px}"}})
    assert broken == {"types": {"body": 18.0}}
    with pytest.raises(TokenError, match=r"no token `type\.body\.a9\.size_px`"):
        sheet.resolve({"x": "{type.body.a9.size_px}"})
    with pytest.raises(TokenError, match=r"no token `colour\.teal`"):
        sheet.resolve({"x": "{colour.teal}"})


def test_a_phone_cell_is_a_setting_or_a_named_borrow() -> None:
    """No factor, no default: the sheet's own law for a device column."""
    sheet = TokenSheet.load(SHEET)
    body = sheet.cell("body", "phone")
    assert (body.size_px, body.line_px) == (17, 27)
    assert sheet.cell("heading", "phone") == sheet.cell("group", "phone")
    document = sheet.model_dump(by_alias=True)
    document["type"]["a"] = {**document["type"]["body"], "phone": {"as": "b"}}
    document["type"]["b"] = {**document["type"]["body"], "phone": {"as": "a"}}
    looped = TokenSheet.model_validate(document)
    with pytest.raises(TokenError, match="borrows loop"):
        looped.cell("a", "phone")


# --- 4. the roles other lanes own are named, and clear themselves ------------------------


def _text_roles_in_blocks() -> set[str]:
    """Every type role a block's text part names: the wiring the sheet must have."""
    document = style_document()
    roles: set[str] = set()

    def walk(part: dict) -> None:
        if part.get("type") == "text" and part.get("style"):
            roles.add(part["style"])
        for child in part.get("children", []):
            walk(child)

    for block in document["blocks"].values():
        for primitive in block["primitives"]:
            walk(primitive)
    return roles


def test_a_sheet_role_awaiting_a_wiring_has_no_block() -> None:
    """PENDING_WIRING: the role is on the sheet and no block prints it; fails when one does."""
    style = load_style()
    used = _text_roles_in_blocks()
    for role, lane in PENDING_WIRING.items():
        assert role in style.types, f"{role} left the sheet; PENDING_WIRING:{lane} is stale"
        assert role not in used, (
            f"{role} is wired now: delete PENDING_WIRING[{role!r}] ({lane}) and pin its block"
        )


def test_a_role_another_lane_owns_is_absent_until_that_lane_lands() -> None:
    """PENDING_ROLES: the sheet must not hold a role the plate cannot use yet."""
    style = load_style()
    for role, lane in PENDING_ROLES.items():
        assert role not in style.types, (
            f"{role} appeared on the sheet: {lane} landed, so delete PENDING_ROLES[{role!r}] "
            "and wire it"
        )


def test_every_reference_in_a_fragment_resolves() -> None:
    """The sweep: no fragment carries a token reference the sheet cannot answer."""
    sheet = TokenSheet.load(SHEET)
    for path in sorted(FRAGMENTS.glob("*.json")):
        if path.name == "tokens.json":
            continue
        document = json.loads(path.read_text())
        for match in re.finditer(r'"(\{[a-z0-9_.]+\})"', json.dumps(document)):
            reference = match.group(1)
            found = REFERENCE.match(reference)
            if found is None or found.group("path").split(".")[0] not in NAMESPACES:
                continue
            sheet.value(found.group("path"))  # raises TokenError with the path
