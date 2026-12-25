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

from app.curated.contracts.tokens import (
    NAMESPACES,
    REFERENCE,
    TokenError,
    TokenSheet,
    contrast_ratio,
)
from app.curated.styles import load_style, style_document

ROOT = Path(__file__).resolve().parents[2]


def _exporter_module():
    """The exporter as a module: it lives in `scripts/`, which is a tool and not a package."""
    import importlib.util

    path = ROOT / "scripts" / "export_tokens.py"
    spec = importlib.util.spec_from_file_location("craft1_export_tokens", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _exporter():
    """The exporter's `export` function, for a test that only writes the file."""
    return _exporter_module().export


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
    "method-and-wire.html",
    "back-more.html",
    "the-room.html",
    "the-wire.html",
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
    "settings-v6.html": "a record: the settings workspace mock (DK0558), on this paper's sections",
}

#: A lane that still owns a copy, and the exact declarations it owns. The value is a mapping of
#: mockup -> the properties that lane must delete when it links the sheet. The test FAILS when a
#: file disappears from the list while its declarations are gone (the lane landed) or when a
#: declaration it no longer owns is listed: an exemption cannot outlive its reason.
PENDING: dict[str, dict[str, tuple[str, ...]]] = {}

#: A role that left PENDING_WIRING when its block wired it (ADR 0115 am.01): the sheet and the
#: block must both keep it, so the wiring cannot un-happen quietly.
WIRED = {"longread-standfirst": "cover-opening-text"}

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


def test_every_token_named_as_a_text_colour_clears_the_text_floor_on_the_paper() -> None:
    """D225: the mockups' type prints in readable colour, and an ornament is never type.

    Read from the *committed* CSS, not from the exporter's own numbers: the file a designer
    copies is what must read. `--soft` is the deep gold at the lowest share that clears 4.5:1
    (the mockups' remembered 62 % measured 2.49:1, which is where G39 started); the lit gold
    is an ornament — a fill, a rule or a mark, never a word.
    """
    from app.curated.contracts.common import contrast_ratio, mix

    exporter = _exporter_module()
    css = GENERATED.read_text()

    def value(token: str) -> str:
        found = re.search(rf"^  {re.escape(token)}: (#[0-9a-f]{{6}}|var\(--[a-z-]+\));", css, re.M)
        assert found, f"{token} is not stated in the generated CSS"
        name = found.group(1)
        if name.startswith("var(--"):
            return value("--" + name[len("var(--") : -1])
        return name

    paper = value("--paper")
    resolved = {
        "--ink": value("--ink"),
        "--accent-paper": value("--accent-paper"),
    }
    soft = re.search(
        r"^  --soft: color-mix\(in srgb, var\(--gold-deep\) (\d+)%, var\(--paper\)\);",
        css,
        re.M,
    )
    assert soft, "--soft is not a measured mix of the deep gold into the paper"
    resolved["--soft"] = mix(paper, value("--gold-deep"), int(soft.group(1)) / 100)
    for token in exporter.TEXT_TOKENS:
        ratio = contrast_ratio(resolved[token], paper)
        assert ratio >= exporter.TEXT_FLOOR, (token, resolved[token], round(ratio, 2))

    assert "--accent-ornament:" in css and "ORNAMENT ONLY" in css
    # No mockup may print a word in the ornament colour (D225): it is for fills, rules and
    # marks, and a label that used it now prints `--soft` (on a dark stock, its own `--soft`).
    for mockup in MOCKUPS.glob("*.html"):
        text = mockup.read_text()
        assert "color:var(--accent-ornament)" not in text, mockup.name
        assert "color:var(--accent-soft)" not in text, mockup.name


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


def _text_roles_in_blocks(block: str) -> set[str]:
    """Every type role one named block's text parts print: the wiring the sheet must have."""
    document = style_document()
    roles: set[str] = set()

    def walk(part: dict) -> None:
        if part.get("type") == "text" and part.get("style"):
            roles.add(part["style"])
        for child in part.get("children", []):
            walk(child)

    for primitive in document["blocks"][block]["primitives"]:
        walk(primitive)
    return roles


def test_a_wired_role_is_printed_by_its_block() -> None:
    """WIRED: the named block prints the role and the sheet holds it; a stale row fails."""
    style = load_style()
    for role, block in WIRED.items():
        assert role in style.types, f"{role} left the sheet; WIRED:{block} is stale"
        assert role in _text_roles_in_blocks(block), (
            f"{block} no longer prints {role}: WIRED is stale or the block was reverted"
        )


def test_a_role_another_lane_owns_is_absent_until_that_lane_lands() -> None:
    """PENDING_ROLES: the sheet must not hold a role the plate cannot use yet."""
    style = load_style()
    for role, lane in PENDING_ROLES.items():
        assert role not in style.types, (
            f"{role} appeared on the sheet: {lane} landed, so delete PENDING_ROLES[{role!r}] "
            "and wire it"
        )


# --- 5. the poster cover and the motion set are the sheet's too (decisions 91, 95) --------


def test_the_poster_is_the_mockups_own_measurements() -> None:
    """Decision 91: the poster's stylization is data, and every role it names is on the sheet.

    The values are the mockup's browser-computed cells (`signature.html` `#poster-a4`, measured by
    `tools/craft1c/poster.mjs`), so a hand reading of the CSS cannot drift from the sheet.
    """
    sheet = TokenSheet.load(SHEET)
    poster = sheet.poster
    assert poster.masthead.role == "masthead"
    assert poster.masthead.contrast_floor == 4.5
    assert poster.masthead.measure == "picture.top_band"
    assert poster.masthead.fallback == "strip"
    assert poster.masthead.ink == "#ffffff"
    assert poster.strip.ground == "#121614", "the mockup's deep strip, not the house stock"
    named = poster.strip.roles()
    assert set(named) == {"date", "cast", "cast_index", "kicker", "lead", "deck", "byline"}
    for part, role in named.items():
        assert role in sheet.type, f"poster.strip.type.{part} names no role: {role}"
    # The strip's own type: the measured cells, once, and no second copy of a house role.
    cast = sheet.cell(named["cast"], "a4")
    assert (cast.size_px, cast.line_px) == (19, 22)
    lead = sheet.cell(named["lead"], "a4")
    assert (lead.size_px, lead.line_px, lead.tracking_px) == (56, 55, -0.78)
    assert named["deck"] == "deck", "the strip's deck is the house deck: one owner"
    assert named["byline"] == "folio", "the strip's byline is the house folio cell: one owner"
    assert named["date"] == named["kicker"], "the date line and the kicker are one cell"


def test_the_strip_prints_light_type() -> None:
    """The strip is dark by decision 91; light type on it must still clear the poster's floor."""
    sheet = TokenSheet.load(SHEET)
    ratio = contrast_ratio(sheet.poster.strip.ink, sheet.poster.strip.ground)
    assert ratio >= sheet.poster.masthead.contrast_floor, (
        f"the strip's {sheet.poster.strip.ink} on {sheet.poster.strip.ground} is {ratio:.2f}:1"
    )
    document = sheet.model_dump(by_alias=True)
    document["poster"]["strip"]["ground"] = "#f7f4ec"
    # A model validator raises through pydantic, which is a ValueError; the message is the proof.
    with pytest.raises(ValueError, match="strip"):
        TokenSheet.model_validate(document)


def test_motion_is_two_durations_one_curve_and_stillness() -> None:
    """Decision 95, minimal: a short beat, a medium beat, one curve, and a still setting.

    The numbers are the reader's own shipped beats (`frontend/src/lib/reader/motion.ts`), so the
    sheet names the beats the paper already rides instead of inventing a second set.
    """
    sheet = TokenSheet.load(SHEET)
    motion = sheet.motion
    assert 0 < motion.duration.short_ms < motion.duration.medium_ms
    assert motion.easing.standard.startswith("cubic-bezier(")
    assert motion.reduced.duration_ms == 0
    document = sheet.model_dump(by_alias=True)
    document["motion"]["reduced"]["duration_ms"] = 100
    with pytest.raises(ValueError, match="duration_ms"):
        TokenSheet.model_validate(document)
    document = sheet.model_dump(by_alias=True)
    document["motion"]["duration"]["third_ms"] = 600
    with pytest.raises(ValueError):
        TokenSheet.model_validate(document)


def test_the_motion_and_the_poster_reach_the_mockups_as_custom_properties() -> None:
    """The sheet is the one source only when the generated CSS carries it: check the file."""
    css = GENERATED.read_text()
    sheet = TokenSheet.load(SHEET)
    assert f"--motion-duration-short: {sheet.motion.duration.short_ms:g}ms;" in css
    assert f"--motion-duration-medium: {sheet.motion.duration.medium_ms:g}ms;" in css
    assert f"--motion-ease: {sheet.motion.easing.standard};" in css
    assert "@media (prefers-reduced-motion: reduce)" in css
    still = css.split("@media (prefers-reduced-motion: reduce)", 1)[1]
    assert "--motion-duration-short: 0ms;" in still
    assert "--motion-duration-medium: 0ms;" in still
    assert f"--poster-strip-ground: {sheet.poster.strip.ground};" in css
    assert "--poster-masthead-ink: #ffffff;" in css


def test_a_fragment_may_reference_the_poster_and_the_motion() -> None:
    """A namespace the sheet owns is referenceable, so a block states the role, not a value."""
    assert {"poster", "motion"} <= NAMESPACES
    sheet = TokenSheet.load(SHEET)
    assert sheet.resolve({"g": "{poster.strip.ground}"}) == {"g": "#121614"}
    assert sheet.resolve({"d": "{motion.duration.short_ms}"}) == {"d": 240}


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


def test_token_overrides_replace_only_existing_colour_type_space_leaves() -> None:
    base = TokenSheet.load(SHEET)
    sheet = TokenSheet.load(
        SHEET,
        overrides={
            "colour": {"paper": "#efe6d2", "look": {"paper": {"accent": "#8a3a1d"}}},
            "type": {"body": {"a4": {"size_px": 19}}},
            "space": {"scale_px": [6, 14, 26, 52], "read_floor_px": 12},
        },
    )
    assert sheet.colour.paper == "#efe6d2"
    assert sheet.colour.ink == base.colour.ink
    assert sheet.colour.look["paper"]["accent"] == "#8a3a1d"
    assert sheet.colour.look["paper"]["paper"] == base.colour.look["paper"]["paper"]
    body = sheet.type["body"]
    assert body.a4.size_px == 19
    assert body.a4.line_px == base.type["body"].a4.line_px
    assert body.phone == base.type["body"].phone
    assert sheet.space.scale_px == [6, 14, 26, 52]
    assert sheet.space.measure_ceil_chars == base.space.measure_ceil_chars


def test_token_overrides_refuse_unknown_refused_shape_and_invalid_values() -> None:
    cases = [
        (
            {"colour": {"teal": "#000000"}},
            "token_override_unknown",
            "no token",
        ),
        (
            {"grid": {"a4": {"gutter_px": 24}}},
            "token_override_refused",
            "outside colour, type and space",
        ),
        (
            {"colour": {"ink": "red"}},
            "token_override_shape",
            "#rrggbb",
        ),
        (
            {"space": {"scale_px": [6, 12]}},
            "token_override_shape",
            "entries",
        ),
        (
            {"type": {"body": {"a4": {"size_px": {"value": 19}}}}},
            "token_override_shape",
            "not an object",
        ),
        (
            {},
            "token_override_refused",
            "no leaf",
        ),
    ]
    for overrides, code, message in cases:
        with pytest.raises(TokenError) as raised:
            TokenSheet.load(SHEET, overrides=overrides, where="pack/tokens.json")
        assert raised.value.code == code
        assert message in str(raised.value)
        assert raised.value.fix
    with pytest.raises(TokenError) as raised:
        TokenSheet.load(SHEET, overrides={"colour": {"ink": "red"}})
    assert "tokens.json" in str(raised.value)


def test_token_overrides_refuse_a_sheet_model_invalid_value() -> None:
    with pytest.raises(TokenError) as raised:
        TokenSheet.load(SHEET, overrides={"space": {"read_floor_px": 0}}, where="pack/tokens.json")
    assert raised.value.code == "token_override_invalid"
    assert "read_floor_px" in str(raised.value)
    assert raised.value.fix
