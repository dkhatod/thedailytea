"""Every refusal code the product can state must have a test that asserts it (per-code census).

Why this file exists: the mutation probe found that `core/matte.py`'s three eligibility
refusals — the sentences a reader is told when their picture is refused — had **no covering
test at all**. That is not one oversight but a pattern: tests are written from successes. The
repo already makes refusals enumerable (`AGENTS.md`: a reason is `{kind, code, params}`, never
prose), so "we test refusals" is measurable per code. This file is that measure.

**What counts as a reason code.** A code the product can *state*: the value of `code` in a
`{kind, code, params}` reason, in a `code=` keyword (a `Reason`, a `Cut`, a `BreakReason`, a
`Violation`, an `InvalidConfigError` detail), the first argument of a `reason(...)` factory, or
the why of a `return None, "<why>"` (both branches, when it is a conditional) — plus every
member of a **declared** vocabulary (`type CutoutAbsent = Literal[...]`), because a vocabulary
member can be stated through a variable the scan cannot follow. A code written as a bare string
at its emission site is not excused by the absence of a declaration: it is measured the same
way, and the report marks each uncovered code `declared` or `bare` — a bare code is a finding
(a sentence whose vocabulary no one closed), not an excuse.

**What counts as covered.** A test *asserts* the code when the literal appears inside an
`assert`/comparison, in a `pytest.raises(match=...)`, or in the data of a name that an assert
compares (`expected = {...}; assert actual == expected`). A comment, a docstring, or a test that
merely calls the function does not cover anything: those are exactly the shapes that let the
matte refusals ship untested. Neither does **naming** the code in the data a test feeds the
product: `stated = FitCode(code="fit.more_last_page"); assert page(stated).codes("room") == []`
asserts the absence of a different code, so it is a mention, not an emission assertion.

**The ratchet.** `ALLOWLIST` is today's uncovered set, one line per code with the reason it is
uncovered, so the list can only shrink: `test_every_reason_code_has_a_test_that_asserts_it`
fails on a *new* uncovered code, and `test_the_allowlist_is_live` fails on an entry that has
since been covered, which deletes it. Same shape as the `subprocess.run` ratchet.

Run it as a report (the numbers this file's green means):

    uv run python backend/tests/test_reason_coverage.py     # table, exit 0
"""

from __future__ import annotations

import ast
import textwrap
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "backend" / "app"
TESTS = ROOT / "backend" / "tests"

#: This file names every allowlisted code as data, so it cannot be its own witness.
SELF = Path(__file__).resolve()

#: "Measured nothing" is never green: below these the scan has lost its subject, not found it.
MIN_CODES = 200
MIN_MODULES = 40

#: A declared vocabulary is a reason's own closed set. The four here are read by a reader, a
#: page or a route; each is scanned member by member. A vocabulary this table does not name
#: fails `test_every_reason_vocabulary_is_classified`, so a new one cannot slip past the scan.
REASON_VOCABULARIES: dict[str, str] = {
    "CutoutAbsent": "why a picture offers no cut-out (printed by the offer, stated to the page)",
    "PictureRefusal": "why a ranker or form refused a picture",
    "UnmeasuredReason": "why a picture states no measured number",
    "Why": "why the crop rules did not keep a subject's box",
    "ArtMoveCode": "the art moves the direction states, and refuses",
}

#: Literal aliases that look like a reason vocabulary and are not one: a kind, a provenance, a
#: classification. Named, so the exclusion is reviewable rather than silent.
NOT_REASON_VOCABULARIES: dict[str, str] = {
    "WidgetRule": "what chrome a body block was (clean.py); a classification, never stated",
    "BlockKind": "what a body block is; content shape, not a refusal",
    "PxSource": "where a pixel size came from; provenance, not a refusal",
}

#: The aliases the vocabulary scan looks for, by suffix. A `Literal` whose name ends in one of
#: these is either in the table above or in `NOT_REASON_VOCABULARIES`.
VOCABULARY_SUFFIXES = ("Absent", "Refusal", "Why", "Code", "Rule", "Reason")


@dataclass(frozen=True)
class Site:
    """One place a code is stated: the module, the line, and how it is written there."""

    module: str
    line: int
    how: str

    def __str__(self) -> str:
        return f"{self.module}:{self.line} ({self.how})"


@dataclass(frozen=True)
class Vocabulary:
    """One declared `Literal` set: its own name, the module, and the members it closes."""

    name: str
    module: str
    line: int
    members: tuple[str, ...]


def _literal(node: ast.AST | None) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _module_constants(tree: ast.Module) -> dict[str, str]:
    """Module-level `NAME = "value"` (and annotated form), so `code=ABSENT` resolves."""
    out: dict[str, str] = {}
    for node in tree.body:
        targets: Sequence[ast.expr] = ()
        value: ast.expr | None = None
        if isinstance(node, ast.Assign):
            targets, value = list(node.targets), node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets, value = [node.target], node.value
        for target in targets:
            literal = _literal(value)
            if isinstance(target, ast.Name) and literal is not None:
                out[target.id] = literal
    return out


def _sites_in(path: Path, module: str) -> dict[str, list[Site]]:
    """Every code this module states, by the value it states."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    constants = _module_constants(tree)
    found: dict[str, list[Site]] = {}

    def record(node: ast.AST | None, line: int, how: str) -> None:
        literal = _literal(node)
        if literal is None and isinstance(node, ast.Name):
            literal = constants.get(node.id)
            how = f"constant {node.id}" if literal is not None else how
        if literal is not None:
            found.setdefault(literal, []).append(Site(module, line, how))
        elif isinstance(node, ast.IfExp):
            # `return None, "over_budget" if heavy else "model_absent"`: both are codes.
            record(node.body, line, how)
            record(node.orelse, line, how)

    for node in ast.walk(tree):
        if isinstance(node, ast.Dict):
            keys = [_literal(key) for key in node.keys]
            if "code" in keys:
                record(node.values[keys.index("code")], node.lineno, "dict code")
        elif isinstance(node, ast.keyword) and node.arg == "code":
            record(node.value, node.lineno, "code=")
        elif isinstance(node, ast.Call):
            name = (
                node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", "")
            )
            if "reason" in name.casefold() and node.args:
                record(node.args[0], node.lineno, f"{name}(...)")
        elif isinstance(node, ast.Return) and isinstance(node.value, ast.Tuple):
            elts = node.value.elts
            if len(elts) == 2 and _literal(elts[0]) is None:
                # `return None, "<why>"`: the refusal a helper states to its caller.
                record(elts[1], node.lineno, "return None, ...")
    return found


def reason_sites(app: Path = APP) -> dict[str, list[Site]]:
    """Every code stated under `app`, mapped to the sites that state it."""
    sites: dict[str, list[Site]] = {}
    for path in sorted(app.rglob("*.py")):
        module = str(path.relative_to(app)).removesuffix(".py").replace("/", ".")
        for code, found in _sites_in(path, module).items():
            sites.setdefault(code, []).extend(found)
    return sites


def reason_vocabularies(app: Path = APP) -> dict[str, Vocabulary]:
    """Every declared `Literal` set a reason could be drawn from, whether or not it is emitted."""
    out: dict[str, Vocabulary] = {}
    for path in sorted(app.rglob("*.py")):
        module = str(path.relative_to(app)).removesuffix(".py").replace("/", ".")
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            name: str | None = None
            value: ast.expr | None = None
            if isinstance(node, ast.TypeAlias):
                name, value = node.name.id, node.value
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                target = node.targets[0] if isinstance(node, ast.Assign) else node.target
                name = target.id if isinstance(target, ast.Name) else None
                value = node.value
            if name is None or not isinstance(value, ast.Subscript):
                continue
            base = value.value
            base_name = base.id if isinstance(base, ast.Name) else getattr(base, "attr", "")
            if base_name != "Literal":
                continue
            elts = value.slice.elts if isinstance(value.slice, ast.Tuple) else [value.slice]
            members = tuple(m for m in (_literal(one) for one in elts) if m is not None)
            out[name] = Vocabulary(name, module, getattr(node, "lineno", 0), members)
    return out


def _docstrings(tree: ast.Module) -> set[int]:
    """Ids of the bare string statements: a docstring is prose, not a witness."""
    return {
        id(node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
    }


#: Calls that only reshape the data an assert compares, so their arguments are still expected
#: data. Every other call inside an assert returns the product's own answer, and a name used as its
#: argument is the *input* the test handed it -- a mention, not a witness.
PLUMBING = ("set", "sorted", "list", "tuple", "frozenset", "enumerate", "reversed")


def _asserted_names(tree: ast.Module) -> set[str]:
    """The names an assert compares, so data an assert reads is a witness too.

    A test covers a code when it asserts the reason is *produced*: it walks each assert's own
    expression and never descends into the arguments of a call -- what a test hands the product is
    input, not expected data -- except for a pure data-plumbing call, whose arguments do reach the
    comparison.
    """
    names: set[str] = set()

    def collect(node: ast.AST) -> None:
        if isinstance(node, ast.Name):
            names.add(node.id)
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") not in PLUMBING:
            collect(node.func)  # `result.code`: read off a result this test compares
            return
        for child in ast.iter_child_nodes(node):
            collect(child)

    for node in ast.walk(tree):
        if isinstance(node, ast.Assert):
            collect(node.test)
    return names


def _covering_in(path: Path) -> set[str]:
    """The strings this test module asserts: in an assert, in `match=`, or in asserted data."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    docstrings = _docstrings(tree)
    asserted = _asserted_names(tree)
    covered: set[str] = set()

    def add(node: ast.AST | None) -> None:
        literal = _literal(node)
        if literal is not None and id(node) not in docstrings:
            covered.add(literal)

    for node in ast.walk(tree):
        if isinstance(node, (ast.Assert, ast.Compare)):
            for sub in ast.walk(node):
                add(sub)
        elif isinstance(node, ast.keyword) and node.arg == "match":
            add(node.value)
        elif isinstance(node, ast.Assign):
            names = {t.id for t in node.targets if isinstance(t, ast.Name)}
            if names & asserted:
                for sub in ast.walk(node.value):
                    add(sub)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if node.target.id in asserted and node.value is not None:
                for sub in ast.walk(node.value):
                    add(sub)
        elif isinstance(node, ast.Call):
            func = node.func
            name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
            if name == "parametrize" and len(node.args) >= 2:
                declared = _literal(node.args[0]) or ""
                if {one.strip() for one in declared.split(",")} & asserted:
                    for sub in ast.walk(node.args[1]):
                        add(sub)
    return covered


def covering_literals(tests: Path = TESTS) -> set[str]:
    """Every code literal the suite asserts, the self-naming census file excluded."""
    covered: set[str] = set()
    for path in sorted(tests.rglob("test_*.py")):
        if path.resolve() == SELF:
            continue
        covered |= _covering_in(path)
    return covered


def universe(app: Path = APP, vocabularies: set[str] | None = None) -> dict[str, list[Site]]:
    """Every code the product can state: emitted sites, plus every declared reason member.

    `vocabularies` is the classified set the caller scans; the falsifiers pass their own tree's
    vocabulary, so the member scan can be shown to read a declaration it was not born with.
    """
    scanned = set(REASON_VOCABULARIES) if vocabularies is None else vocabularies
    codes = reason_sites(app)
    for vocabulary in reason_vocabularies(app).values():
        if vocabulary.name not in scanned:
            continue
        for member in vocabulary.members:
            codes.setdefault(member, []).append(
                Site(vocabulary.module, vocabulary.line, f"member of {vocabulary.name}")
            )
    return codes


def uncovered(
    app: Path = APP, tests: Path = TESTS, vocabularies: set[str] | None = None
) -> dict[str, list[Site]]:
    """The codes nothing asserts: the work list, by code."""
    covered = covering_literals(tests)
    return {
        code: sites for code, sites in universe(app, vocabularies).items() if code not in covered
    }


def area_of(module: str) -> str:
    """The area a stating module belongs to: `curated.flow`, `core`, `services`, ..."""
    parts = module.split(".")
    return ".".join(parts[:2]) if parts[0] == "curated" else parts[0]


def declared(sites: list[Site]) -> bool:
    """Whether this code has a declaration (a vocabulary member or a named constant)."""
    return any(site.how.startswith(("member of", "constant ")) for site in sites)


def by_area(sites: dict[str, list[Site]]) -> dict[str, list[str]]:
    """The codes grouped by area: the declaring module first, else the first stating module."""
    areas: dict[str, list[str]] = {}
    for code, found in sites.items():
        home = next(
            (site for site in found if site.how.startswith(("member of", "constant "))),
            found[0],
        )
        areas.setdefault(area_of(home.module), []).append(code)
    return {area: sorted(codes) for area, codes in sorted(areas.items())}


#: Today's uncovered codes, one line each: the code, and what an asserting test would have to
#: reach. Nothing may be added here without a test asserting it; an entry that becomes covered
#: fails `test_the_allowlist_is_live`, so this list can only shrink. Each reason names the test
#: that would remove the line, because "uncovered" alone is not a plan.
ALLOWLIST: dict[str, str] = {
    # -- composition: the contract that refuses to publish an unprintable plan ----------
    "page_rows": "a snapshot below the contract's own minimum of rows per page",
    # -- curated.contracts ------------------------------------------------------------------
    "no_address": "a PictureRefusal member a form states through a variable",
    "style.furniture_role_in_a_block": "a furniture role inside a block; needs a block-rows case",
    "style.rule_tone_not_a_rule_tone": "the tone half of the same block-rows vocabulary",
    "unmeasured_past_ceiling": "PictureRefusal member only a file past the decode ceiling states",
    # -- curated.editor: the plan's own decisions --------------------------------------------
    "editor.cut_candidate": "a candidate the editor cut; needs a select test reading the cut list",
    "heavy_day": "a desk plan's shape word; needs a plan test on a heavy day",
    "quiet_day": "the same shape word on a quiet day",
    "route.desk": "the route the plan assigned a desk; needs an editor plan test",
    "story_coverage": "selection's coverage measure; needs a select test that measures coverage",
    # -- curated.flow: the composer's own fit notes -------------------------------------------
    "arrangement.chosen": "the composition a desk chose; no test reads the choice",
    "article.cut": (
        "2026-12-14 — fed as a More row's continuation input by test_curated_critic_membership; "
        "needs a cut-trace test asserting the plan states it"
    ),
    "art.crop.picked": "a crop the page kept; the crop tests assert boxes, not the reason",
    "art.crop.px_low": "a crop refused for pixels; needs a column with a low-px picture",
    "art.rendition.unstated_address": "a rendition with no address; needs a screen-picture case",
    "art.score_hue": "the hue bid's price; the art-bid test asserts code 'art', not this one",
    "art.score_hue_refused": "the hue bid refused; same art-bid gap",
    "art.sky.colour_field": "a colour field from the sky; needs a form-method case",
    "band_too_tall": "BARE (return None, ...) a band past its box; needs a band case",
    "beat.form.aspect": "a beat gate's aspect refusal; needs a beat test past that gate",
    "beat.form.floor": "a beat gate's floor refusal; same beat gap",
    "beat.scene.refusal": "a beat scene the page refused; same beat gap",
    "beat.scene.unmeasured": "a beat scene with no measure; same beat gap",
    "beat.unique.spent": "a beat's unique budget spent; same beat gap",
    "board.band": "the band the search chose; the board tests assert cells, never band reasons",
    "board.no_box": "a branch with no box; needs a branch-layout case",
    "board.cell": "BARE a cell shape the board chose; needs a board-shape case",
    "board.lead": "BARE the board lead cell; same board-shape case",
    "composition.count_unmet": "a composition's count band unmet; needs a desk-compositions test",
    "composition.needs_unmet": "a composition's needs unmet; same desk-compositions gap",
    "continuation.unplaced": "a desk's items past its list; needs an overfilled desk",
    "cover.inside": "the inside cover dropped; needs a cover with no room for it",
    "cover.family": "BARE the cover family the day chose; needs a covers test",
    "cover.opening_index": "BARE the cover opening index; needs a cover-promise case",
    "cover.opening_index_absent": "BARE the same index, absent; same case",
    "crop.gave_back": "a crop that returned the picture; needs a form-compose case",
    "desk.form_capped": "a desk's form hit its cap; needs a desk-forms test",
    "desk.form_unknown": "an unknown form id; same desk-forms gap",
    "feature.bleed_unearned": "a bleed a feature did not earn; needs a feature-page case",
    "feature.strip_fits": "a strip that fits; same feature-page gap",
    "feature.title_fit": "a headline stepped down; same feature-page gap",
    "feature.type_led": "a feature led by its type; same feature-page gap",
    "fit.colophon_page": "the colophon page's fit; needs a colophon test",
    "fit.cover_opening_cut": "the cover's opening cut; needs a narrow-frame cover case",
    "fit.cover_plate_cut": "the cover's plate cut; same narrow-frame gap",
    "fit.cover_row": "a cast row dropped for its lines; same narrow-frame gap",
    "fit.cover_short": "a quiet cover over its box; needs a quiet cover that overflows",
    "fit.end_panel_closes_the_page": "the closing panel closes the page; needs a closing test",
    "fit.end_panel_continues_on_next_page": "BARE a panel that continues; same closing case",
    "fit.grow_picture_in_head": "a head picture grown; needs a head-fit case",
    "fit.leave_slack_at_foot": "the foot's slack; needs a pour-page test",
    "fit.more_last_page": "More's last page; needs a More fit test",
    "fit.region_empty": "a shape region empty; needs a shape-layout case",
    "fit.share_gaps": "gaps shared between bands; needs a fits test",
    "fit.still_refused": "a still refused for its facts; needs a paging case with a refused still",
    "flow.section_dropped": "a section dropped: needs a composed desk whose page prints nothing",
    "form.next_best_shape_after_photo": "the shape after a photo; needs a form-compose case",
    "form.recipe_page": "a recipe page's form; same form-compose gap",
    "layout.cut.shortened": "a cut shortened; needs a cut-trace test",
    "layout.fill_needs_a_page": "a fill that needs another page; needs a pour-section test",
    "layout.koma.partition": "a koma's partition; needs a koma test",
    "layout.page_cap": "a read's page cap; needs a settle test on a capped desk",
    "layout.page_filled": "a page filled by a section; needs a pour-page test",
    "layout.page_shared": "a page shared by two sections; needs a pour-section test",
    "layout.reading_air": "a last page's reading air; needs a settle test",
    "layout.rundown_more_dropped": "a rundown's More dropped; needs a deskflow test",
    "layout.score_inactive": "a score term that scored nothing; needs a score test",
    "layout.score_loudness": "the loudness term; same score gap",
    "layout.score_order": "the order term; same score gap",
    "layout.score_turn": "the turn term; same score gap",
    "layout.settle_cycle": "a settle cycle; needs a compose-settle test",
    "main.ending.fit": "the main's ending fit; needs a main-article test",
    "main.opener": "the opener row chosen; needs a main-article test",
    "more.fact_missing": "a More row missing its fact; needs a more-entries test",
    "more.figure_narrow": "a narrow figure in More; needs a More fit test",
    "native.absent": (
        "UNREACHABLE from a block today: its only caller (`block_text._text`) returns before "
        "the spine branch, and `fill()` strips an all-whitespace title to ''. The surface that "
        "should state it is the block's own text part (see the canary below)."
    ),
    "page.composition": "the composition a page chose; needs a desk-compositions test",
    "page.template": "the template a page chose; needs a deskflow test",
    "page_end.band_unplaced": "a band unplaced at the page end; needs a band test",
    "page_end.coda_refused": "a coda past the foot; needs a page-end test",
    "page_end.floor_shortened": "a floor shortened; needs a settle test",
    "picture.band_art": "a picture banded as art; needs a composition-facts case",
    "pixels": "BARE (return None, ...) a frame refused for pixels; needs a frame case",
    "plate.box_absent": "a plate part with no box for the frame; needs a frameless part",
    "room.summary_dropped": "a room summary dropped; needs a room test",
    "route.closing": "a route's closing page; needs a route-pages test",
    "sheet.printed": "a proof sheet printed; needs a continuation test",
    "sheet.selected_from": "a sheet picked from a day; needs a proof-sheet test",
    "sheet.unplaced": "a sheet's frames unplaced; needs a continuation test",
    "type.contrast_fitted": "BARE a contrast fitted; needs a type-ink case",
    "type.contrast_low": "BARE a contrast too low; same type-ink case",
    "wall.air": "a wall's air; needs a wall test",
    "wall.caption_fit": "a wall caption's fit; needs a screen-furniture case",
    "wall.head": "a wall head; needs a wall test",
    "wall.reassigned": "a wall row reassigned; same wall gap",
    "wall.strip": "a wall strip; same wall gap",
    "yt.letterbox_trimmed": "a letterboxed still trimmed; needs a banded-frame sheet",
    # -- services: what the API and the composer state to a caller ---------------------------
    "invalid": "an API config error's field code; needs a connections test reading the detail",
    "placed_by_block": "the composer's 'placed by block' reason; needs a compose test reading it",
}


def test_every_reason_code_has_a_test_that_asserts_it() -> None:
    """A new reason code without an asserting test is a sentence nobody has read twice."""
    missing = {code: sites for code, sites in uncovered().items() if code not in ALLOWLIST}
    listed = "\n".join(f"  {code}  at {missing[code][0]}" for code in sorted(missing))
    assert not missing, (
        f"{len(missing)} reason code(s) nothing asserts:\n{listed}\n\n"
        "Write a test that asserts the code (and the params that make it true), or add the "
        "code to ALLOWLIST in backend/tests/test_reason_coverage.py with the reason it has "
        "none yet."
    )


def test_the_allowlist_is_live() -> None:
    """Every entry states a reason, and no entry survives the test that covers it."""
    empty = sorted(code for code, reason in ALLOWLIST.items() if not reason.strip())
    assert not empty, f"allowlist entries with no reason: {empty}"
    covered = covering_literals()
    gaps = uncovered()
    stale = sorted(code for code in ALLOWLIST if code not in gaps)
    assert not stale, (
        f"these codes now have an asserting test, so their allowlist line must go: {stale}"
    )
    assert covered, "the suite asserts no code literal at all — the scan lost its witnesses"


def test_every_reason_vocabulary_is_classified() -> None:
    """A new `Literal` reason vocabulary cannot slip past the census unclassified."""
    vocabularies = reason_vocabularies()
    named = {
        name for name, vocabulary in vocabularies.items() if name.endswith(VOCABULARY_SUFFIXES)
    }
    unknown = sorted(
        name
        for name in named
        if name not in REASON_VOCABULARIES and name not in NOT_REASON_VOCABULARIES
    )
    assert not unknown, (
        "Literal aliases that look like a reason vocabulary but are neither scanned nor "
        f"excused: {unknown}. Add each to REASON_VOCABULARIES or NOT_REASON_VOCABULARIES."
    )
    for name in REASON_VOCABULARIES:
        assert name in vocabularies, f"{name} is scanned but no longer declared"


def test_the_scan_measures_something() -> None:
    """Green must require a measured tree, never an empty one."""
    codes = universe()
    modules = {sites[0].module for sites in codes.values()}
    covered = covering_literals()
    assert len(codes) >= MIN_CODES, f"only {len(codes)} reason codes found — scan broken?"
    assert len(modules) >= MIN_MODULES, f"only {len(modules)} stating modules — scan broken?"
    assert covered, "no test asserts a code literal — scan or suite is empty"
    assert not [code for code in ALLOWLIST if code not in codes], "allowlist names a ghost code"
    for name in REASON_VOCABULARIES:
        members = reason_vocabularies()[name].members
        assert members, f"{name} declares no members"


# --- the falsifiers (this guard's own red) -----------------------------------


def test_an_unreachable_refusal_is_named_in_the_allowlist() -> None:
    """A code the product can never state is a finding: this canary reds when it is reachable.

    `curated.flow.block_text._vertical` states `native.absent` for a spine whose words hold no
    glyph, but its only caller returns `None` before that branch when `fill()` leaves no words,
    and `fill()` ends with `" ".join(filled.split())`. So a reader is never shown this refusal —
    the page prints no spine and says nothing. This test pins the branch unreachable and the
    exception named in the allowlist; whoever makes it reachable deletes the line and rewrites
    this test, because the code will then be a sentence a reader can meet.
    """
    from app.curated.contracts.style import Primitive as StylePrimitive
    from app.curated.flow import cuts_for
    from app.curated.flow.block_layout import render_primitives
    from app.curated.flow.blocks import BlockContext
    from app.curated.styles import load_style

    spine = StylePrimitive.model_validate(
        {"type": "text", "style": "diptych.spine", "text": " ", "writing_mode": "vertical"}
    )
    result = render_primitives(
        load_style(),
        [spine],
        BlockContext(values={"entry.series_id": "195516"}),
        200,
        cuts_for(load_style()),
        box=(0, 0, 200, 600),
    )

    assert not [one for one in result.findings if one.code == "native.absent"], (
        "the absent-spine branch is reachable now: give it a real test and drop the allowlist "
        "line whose reason says UNREACHABLE"
    )
    assert result.parts == []
    assert "native.absent" in ALLOWLIST


def _plant(tmp: Path, *, blaming: bool) -> tuple[Path, Path]:
    """A tree with one stated reason code, and a test that does (or does not) assert it."""
    app = tmp / "app"
    tests = tmp / "tests"
    (app / "pkg").mkdir(parents=True)
    (tests).mkdir(parents=True)
    (app / "pkg" / "__init__.py").write_text("", encoding="utf-8")
    (app / "pkg" / "excuses.py").write_text(
        textwrap.dedent(
            """
            from dataclasses import dataclass


            @dataclass
            class Reason:
                kind: str
                code: str
                params: dict


            def refuse() -> Reason:
                return Reason(kind="limit", code="probe.new_refusal", params={"held": 1})


            #: A declared vocabulary the scan must read member by member.
            type ProbeAbsent = Literal["probe.small", "probe.absent"]
            """
        ).lstrip(),
        encoding="utf-8",
    )
    (tests / "test_probe.py").write_text(
        textwrap.dedent(
            f"""
            from app.pkg.excuses import refuse


            def test_it_refuses() -> None:
                reason = refuse()
                {"assert reason.code == 'probe.new_refusal'" if blaming else "assert reason.code"}
            """
        ).lstrip(),
        encoding="utf-8",
    )
    return app, tests


def test_a_new_code_with_no_asserting_test_is_flagged(tmp_path: Path) -> None:
    """The red this ratchet must be able to produce, on a tree it did not come with."""
    app, tests = _plant(tmp_path, blaming=False)
    assert "probe.new_refusal" in uncovered(app, tests)
    assert "probe.new_refusal" in reason_sites(app)


def test_an_asserted_code_is_not_uncovered(tmp_path: Path) -> None:
    """The other half: the same tree with one assert is covered, so the measure can go green."""
    app, tests = _plant(tmp_path, blaming=True)
    assert "probe.new_refusal" not in uncovered(app, tests)


def test_a_vocabulary_member_nothing_emits_is_still_measured(tmp_path: Path) -> None:
    """A code stated through a variable is still a code: the declaration is the witness."""
    app, tests = _plant(tmp_path, blaming=True)
    measured = set(uncovered(app, tests, vocabularies={"ProbeAbsent"}))
    assert {"probe.small", "probe.absent"} <= measured, sorted(measured)
    assert not uncovered(app, tests, vocabularies=set()), "an unclassified set is not scanned"


def _report(app: Path = APP, tests: Path = TESTS) -> int:
    """Print the census and answer with a shell's exit code: 0 measured and clean, 2 blind."""
    codes = universe(app)
    covered = covering_literals(tests)
    gaps = uncovered(app, tests)
    modules = {sites[0].module for sites in codes.values()}
    if len(codes) < MIN_CODES or len(modules) < MIN_MODULES or not covered:
        print(
            f"reason-census: measured nothing ({len(codes)} codes in {len(modules)} modules, "
            f"{len(covered)} asserted) — the scan lost its subject, not found a clean tree",
        )
        return 2
    print(
        f"reason-census: {len(codes)} codes in {len(modules)} modules; "
        f"{len(covered & set(codes))} asserted; {len(gaps)} uncovered"
    )
    declared_areas = by_area(codes)
    gap_areas = by_area(gaps)
    print(f"\n{'area':24s} {'declared':>9s} {'asserted':>9s} {'uncovered':>10s}")
    for area, names in declared_areas.items():
        gap = len(gap_areas.get(area, []))
        print(f"{area:24s} {len(names):9d} {len(names) - gap:9d} {gap:10d}")
    bare = sorted(code for code, found in gaps.items() if not declared(found))
    print(
        f"\n{len(gaps)} uncovered codes: {len(gaps) - len(bare)} declared, {len(bare)} bare "
        "strings with no declaration (a finding, not an excuse)"
    )
    for area, names in gap_areas.items():
        print(f"\n{area}: {len(names)} uncovered")
        for code in names:
            site = gaps[code][0]
            mark = "" if code in ALLOWLIST else "  <-- NEW, fails the ratchet"
            kind = "declared" if declared(gaps[code]) else "bare"
            print(f"  {code:34s} {site!s:52s} {kind}{mark}")
    new = sorted(set(gaps) - set(ALLOWLIST))
    if new:
        print(f"\n{len(new)} code(s) asserted by no test and not allowlisted")
        return 1
    print(f"\nallowlist: {len(ALLOWLIST)} known-uncovered codes, reason stated for each")
    return 0


if __name__ == "__main__":
    raise SystemExit(_report())
