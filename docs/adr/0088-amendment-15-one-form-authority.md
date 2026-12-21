# ADR-0088 amendment 15: one form authority, five capabilities

- **Status:** Accepted (owner, 2026-11-28)
- **Date:** 2026-11-28
- **Deciders:** the owner
- **Related:** ADR-0088 and amendments 10–14 (amendment 11 owns art direction; amendment 13 owns
  the article cut); ADR-0097 (closed shape vocabulary and non-article facts); ADR-0100 (desks);
  ADR-0102 (long-read pacing); design
  `harness-local/agent-workflow/evidence/formroute-design/DESIGN.md` §0, §3, §4, §7, §8

**Merge order.** Amendments 13 → 14 → 15. Amendment 14 lives in the `events-plugin` worktree;
this draft lives in the `formroute` worktree. Neither may be merged out of number order without
an explicit owner deviation. Amendment 15 follows amendment 13's schema 5.

## Context

Watching, long reads and Programme need more than an article's title and body. An episode states
a series, an ordinal, a stated total, an instant and a picture; a programme states a band of
entries. A house style should be able to change the form of such a band without a Python edit to
each consumer. ADR-0097 already closes the shapes and admits typed non-article facts, but the
engine has no route from those facts to an art-led form.

The tempting design is a second art authority: a `grammar.json` fragment beside the style, with
its own selected elements and kickers. That would give the paper two places that decide the same
thing. Amendment 11 already put one art decision per edition in `ArtDirection`, built once by the
editor and read by flow. A second authority would disagree with it.

FormRoute must also stay outside amendment 13's cut rules. EditionLength owns `frame_body`;
FormRoute consumes the result. The zone an air instant prints in is another place where two
sources disagree today: the compose path reads a copy in `profile.schedule`, while the scoped
user row `users.timezone` is the authority.

The curated path is a gated doc tier. ADR-0097 declares a `spec` gate. This amendment must be
accepted before the contracts it names ship.

## Decision

### 1. One art authority

We will extend amendment 11's `ArtDirection` with `forms: tuple[FormDirection, ...]`, one record
per selected route per edition. The editor builds it once, in `editor/form_direction.py`, called
from `editor/direction.py::build_direction`; flow reads it and never re-decides. No
`styles/magazine/grammar.json` is added. A style token states a value (a floor, a fallback tone,
a contrast floor, a kicker vocabulary). It never names a selected element or a chosen kicker.
A critic rule `art.one_authority` refuses a token that tries to decide.

### 2. Five capabilities and one check contract

The grammar is five runtime capabilities plus one checking contract:

| capability | decision owned by `FormDirection` | compiled to existing plan primitives |
|---|---|---|
| plane | layer order and exactly one crossing | `plane` / `cross` marks on drawn parts |
| fill | a stated picture or colour, and an honest fallback | `fill_src`, `fill_colour`, `focal`, `credit` |
| scale | one monumental element and the small roles | a `monumental` mark and the `numeral` role |
| palette rule | a key from the hero's stated colour, tempered to the grounds | per-band `Primitive.tint`; one `Palette` per edition |
| kicker | one code from the style vocabulary, chosen by a typed predicate | the existing furniture word slot |

`Primitive.type` stays closed. No per-form reader primitive is added. Each capability names the
function it widens; a new per-form primitive type fails the closed-plan check.

`probe` is not a sixth runtime capability. It is a check contract: the dev renderer emits fixture
configs and the squint, mirror and greeked transforms; StudyCheck v1 checks them and StudyCheck
v2 owns the mechanical squint check. A contact sheet is an art-directed judgment until that
check lands, not a green result.

### 3. One typed route record

A form is a style-owned id. Several forms may share one shape. A `FormRoute` states its shape,
desk, form id, format, head block, ordered predicates, a density ladder of rungs, slot bindings
to stated facts, five `GrammarRefs` token ids and its body source. `Style.form_routes` is a new
fragment field, merged beside `EndPanel.forms`; that field keeps its band/stack/back meaning.

Paths resolve only through the closed `FACT_PATHS` allowlist of typed facts. No route reaches into
a payload with `getattr`. All predicates of the first matching route pass; the first rung whose
range holds the entry count wins. A shape with routes but no passing route falls to Story with a
`route.fallback` limit reason; a shape with no route keeps today's behaviour.

**Lane 4 clarification — crossing role versus crossing instance.** A style token's
`cross.element` names the ROLE that may cross (`numeral`, `figure`, `title`): that is
vocabulary, and a token that names a selected instance is refused. The editor selects WHICH
entry's role crosses from typed facts — for `numeral`, the newest stated episode; when no entry
states one, the crossing falls to `title` and the reason says there is no instance. The emitted
`PlaneCross` carries both the stated role and the selected emitted element; `art.form_plane`
records the role, the selected `entry_id` and the element. One art authority remains with the
editor; the style only declares what it is allowed to choose from.

`validate_route(route, style, desk_ids)` is the one named entry point. It resolves paths, token
ids, desk and head block, checks rung order and reason codes, and raises `FormRouteError` with a
code and `JsonScalar` params. It never returns a partial route.

### 4. Reasons, and the schema version

Reasons stay `{kind, code, params}`, with no new kind. `kind="art"` and the `art.*` family remain
amendment 11's; editor decisions use `route.selected`, `route.rung`, `route.band_full`,
`route.band_index` and `route.frame_body`; fallbacks use `route.fallback`, `art.no_art`,
`art.fill_fallback` and `route.zone_default`. Each capability decision adds one of
`art.form_plane`, `art.form_fill`, `art.form_scale`, `art.form_palette` and `art.form_kicker`.
Every automated choice emits a reason; `route.reason_missing` refuses a choice without one.
Every code gains a sentence in `words.json` in the same change. Params are `JsonScalar` values;
a presence predicate's `None` is never copied into a reason.

The added contract shape raises the curated schema from 5 to 6. Stored editions and item versions
stay immutable: new fields are written with new plans, never updated in place.

### 5. Zone, body and settings

The printed air hour comes from one compose resolver. It reads `users.timezone` through the
already-scoped `ProfileRepository.owner_timezone()`, with the `user_id` the compose session
already knows. The resolver freezes the zone in the edition. The compose path's read of
`profile.schedule["timezone"]` is replaced; no repository method or setting is added, and no
reader choice changes this.

Story and long reads keep full bodies on A4/PDF. On phone, EditionLength supplies a `FrameBody`:
a scored `BodyCut` with amendment 13's verbatim keyed label. FormRoute consumes `Feature.cut` and
that result; it never edits `contracts/body_cut.py`, `editor/cut.py` or the cut reasons.

A separate font lane ships the trimmed Japanese face before renderer work. FormRoute names its
registered token; `font_face` refuses a native title while the face is missing. FormRoute adds
no CJK dependency of its own.

## Consequences

### Positive

- One editor decision, one record, one place for a reviewer to read what the art did.
- A house style can add a form, move a rung or change a floor in style data, not in engine code.
- A route or a fallback always names why it was chosen, in the paper's own reason vocabulary.
- The zone an edition prints is the owner's, from a scoped read, and cannot drift with a stale
  schedule copy.

### Negative

- Schema 5 records cannot claim to carry form routes; the version rises to 6 and old plans stay
  as they were written.
- Five capability fields and their plan payloads are paid once before any form uses them.
- The font lane and amendment 14 are dependencies outside this amendment's code.

### Neutral

- Programme becomes the third named department for the caller floor, beside Watching and long
  reads. Frozen study pages remain parity baselines, never templates.

## Alternatives considered

- **A parallel `grammar.json`:** rejected. It creates a second art authority with its own selected
  elements and kickers; the editor and flow could disagree about the same mark.
- **Flow parses the schedule line and picks a form:** rejected. Flow would own episode identity
  and zone conversion, and a second house style could not move a rung.
- **A frontend-only art component and static PNGs:** rejected. It has no typed facts, reasons or
  fixture matrix for the checker, so the engine stops being a study tool.
- **A plugin-authored layout DSL:** rejected for now. The closed shape vocabulary has two real
  departments and one third caller; the five typed records are the smallest shared surface they
  can exercise.

## References

- ADR-0088 amendment 11 (one art-direction record per edition), amendment 13 (one honest cut),
  amendment 14 (events plugin), ADR-0097 (non-article facts and forms), ADR-0100 (desks)
- `docs/composition-engine.md` (structured reasons), `docs/data-model.md` and `docs/auth-and-api.md`
  (user scoping, immutability)
- Accepted design revision 3 and ruling `RULING-DESIGN-R3.md` in the formroute-design evidence
