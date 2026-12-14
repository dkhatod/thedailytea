# STATE — lane/template-leak

**Defect.** `backend/tests/test_curated_style_fixture.py::test_no_editorial_copy_prints_in_the_furniture_colour`
fails at base `1084f1eaa` with four offenders, all `cover-lead-type*` + `longread-standfirst` + `{item.deck}`.

**Diagnosis so far (evidence, not reading).**
- Reproduced: `1 failed, 33 deselected` at `1084f1eaa`, assertion at `test_curated_style_fixture.py:395`.
- The literal never prints: `blocks.fill` (`flow/blocks.py:383-392`) drops an unfilled `{slot}` and
  records reason `fit.block_slot_unfilled`. Probe: six renders (cover-lead-type, lead-head,
  article-head × deck / no deck) → `braces=0`.
- Empty deck is omitted, not printed: `omit_empty_deck_gap` (`branch_layout.py:151`) → 4 parts → 3.
- Real defect: `longread-standfirst` has **no row** in `blocks.ROLE_BY_TYPE`, so the type lead's
  standfirst is silently typed `body` (`UNKNOWN_ROLE`, `blocks.py:147`) while `lead-head`'s and
  `article-head`'s decks are typed `deck`. Ink today only because round 5 moved `UNKNOWN_ROLE`
  from `label` to `body`.
- The test states the *old* fallback (`ROLE_BY_TYPE.get(..., "label")`), so it reports four
  phantom gold offenders and cannot see the real condition (an editorial slot coloured by the
  fallback).

**Next command.**
```sh
cd /tmp/wt-leak && perl -e 'alarm 300; exec @ARGV' uv run pytest \
  backend/tests/test_curated_style_fixture.py -q
```
(red before the fix, green after; then the cover files that pin `cover-lead-type`.)

**Open question.** Is `deck` the right row for a standfirst (yes: `lead-head`/`article-head`
decks are `deck`; tokens.json sets `longread-standfirst` at 20/29 px, a deck's size), or should
the four blocks state `tone: ink` instead? Row chosen — it removes the dependence on the
fallback that the codebase's own comment says should not exist.
