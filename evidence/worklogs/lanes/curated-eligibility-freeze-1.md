# curated-eligibility-freeze-1 — work log

**Wall clock:** 2026-12-20T02:50:33-0500 → end of lane   **Base:** 898b9f10f   **Branch:** lane/curated-eligibility-freeze-1   **Worktree:** /private/tmp/wt-eligfreeze
**Files added:** backend/tests/curated_eligibility_oracle.py, backend/tests/test_curated_eligibility_oracle.py, backend/tests/fixtures/curated_eligibility_freeze.json, this worklog. No product behavior changes.

## LOG

```jsonl
{"t": "2026-12-20T02:50:33-0500", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add /private/tmp/wt-eligfreeze 898b9f10f -b lane/curated-eligibility-freeze-1; read brief, AGENTS.md, AGENT-SKILLS, HANDOFF §9, SWARM-BOARD, review-1/roadmap-1/doc-map-1/owner-decisions-final, astra-plan-gap-review", "exit": 0, "why": "base and owner rules confirmed; Astra correction adopted: allowed destinations + mandatory exceptions, not selector-derived allocation"}
{"t": null, "stamp": "none", "cmd": "derived six captured days via app.curated.probes.review._real_pool + editor.desks.desk_for with style and no stated source_desks", "exit": 0, "why": "412 intake identities; 0 mismatches against stored preview editorial desk_reasons; live 15 URL collision groups/45 identities"}
{"t": null, "stamp": "none", "cmd": "extracted stored preview b3e8f25b0 frame observations, bundle/frame sha256, per-page PNG sha256, timings", "exit": 0, "why": "12 frames frozen; live 322 input keys with 100/109 primitive attributions; nopictures 12 with 9/6; watching 13 with 13/13 and 4/9 rows-only; quiet 2/2; fullstory 39/39; heavy 24/24"}
{"t": null, "stamp": "none", "cmd": "uv run python gen_freeze.py", "exit": 0, "why": "tracked fixture 357336 bytes; opaque keyed digests only, zero UUID/URL/http/private title occurrences; reader_name excluded"}
{"t": null, "stamp": "none", "cmd": "tampered artifact copy (allowed=[more], count 321) then pytest -m 'not slow' -k controls/identities", "exit": 1, "why": "red-first proof: 2 failed on frozen control/count invariants; restored artifact sha256 matched and suite green"}
{"t": null, "stamp": "none", "cmd": "uv run pytest tests/test_curated_eligibility_oracle.py -q -m 'not slow'", "exit": 0, "why": "18 passed 1.26 s"}
{"t": null, "stamp": "none", "cmd": "uv run pytest tests/test_curated_eligibility_oracle.py -q -m slow", "exit": 0, "why": "1 passed 16.05 s: artifact identities/collisions/declarations re-derive from private intake"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=898b9f10f", "exit": 0, "why": "green for 2 python files: ruff/format/pyrefly 0, sizes 0 over, comments 0 unmarked, context-map green"}
{"t": null, "stamp": "none", "cmd": "make verify-static-delta BASE=898b9f10f; make check-sizes-delta BASE=898b9f10f; make log-lint; make friction", "exit": 0, "why": "final checks after worklog commit; see checks section"}
```

## Reframe + Ambition

Reframe term: this is a **conservation oracle with allowed destinations**, not a second page selector. The problem could be confused with "dump the old plan's body/More split" (selector replay), "assert counts match" (attribution totals), or "inventory reconciliation" (one primary home per eligible identity plus mandatory exceptions). I picked inventory reconciliation because the review's 322/100/109 numbers are attributions, not a declaration of eligibility or homes; the real defect is an eligible identity lost, double-homed or falsely targeted. Altitude: give coverage a frozen, independent reference so a final issue can be reconciled against intake on both frames without trusting the engine's own findings. Depth: canonical identity is (item_id, version_id) opaque keyed digest; URL is a separate target digest (live has 15 collision groups across 45 distinct identities); source assignment is re-derived upstream from facts + style; observations and before-render hashes/timing are preserved per day × frame, not as expected totals. Range: double-entry accounting for identity/multiplicity, conservation plus mandatory exceptions for hidden/excluded/muted, and compiler-style separation of expected oracle from observed extraction; skipped a second DAG/runner or new framework. Outside judge: independent DeepSeek review and the coverage lane's mutation probes (hidden band leak, duplicate masked by missing home, decorative-only ID, swapped same-URL targets rejected while pure page shift passes). Rewritten brief: "Freeze what each candidate may legally become and what it must resolve to; let coverage measure what the paper actually did."

## What is frozen

- **Canonical identity:** opaque keyed digest of `(item_id, version_id)`; `version_key`, `url_key` and `opening_target_key` are separate. No raw private item/version keys, titles or URLs in the tracked artifact or logs.
- **Eligibility:** captured days declare no exclusions, mutes, source_desks, desk rooms, hidden desks or order; stored bundles report `source_desks={}` stated=true against a capture with no source_desks key. Therefore every frozen identity is `candidate_unproved` with `proved=false` and the ordinary rule `["body","more"]` conditional on no declaration. Never treat bundle `.items` as proved eligibility.
- **Source assignment:** each identity freezes the expected desk and reason code re-derived from intake facts + style claims (0 mismatches vs stored editorial desk_reasons across all 412 identities). Reader declarations remain unproved.
- **Allowed destinations:** ordinary winner `["body","more"]`; hidden winner forced `["more"]`; excluded/muted forced `[]`; band counts as body; references/decorative/continuations are not homes; exactly one primary home occurrence per proved eligible identity, zero for excluded/muted.
- **Force-transfer controls:** public synthetic exemplars in `exemplars()` pin hidden winner/runner-up, explicit hidden assignment, hidden loser, explicit open assignment, excluded, muted, never-enabled opt-in, same-URL distinct versions, band-promoted transfer and continuation reference. These are the only proved controls; real captured days lack declarations.
- **Reader targets:** expected ultimate URL digest and opening target identity frozen separately; a matching URL alone is not a pass and two distinct identities may share one URL.
- **Before-render evidence:** stored preview commit `b3e8f25b0cf74e677e443e37dce5a5c5b141412b` inferred from `/private/tmp/vis-preview` HEAD and review-1.md (bundle JSON embeds no build SHA); intake sha256, bundle/frame sha256, per-page PNG sha256, composite digest, byte counts and original timings stored per day and frame. Provenance gaps are listed in `unavailability`.
- **Original observations preserved:** live Nov16 322 input keys, primitive attributions 100/109, curated_out 223/223 with overlap 4/12, missing outside curated_out 3/2 all grouped_source; nopictures 12 vs 9/6 (curated_out 7/7 overlap 4/1); watching 13 vs 13/13 with rows-only feats∪rids 4 A4/9 phone; quiet 2 vs 2/2; fullstory 39 vs 39/39; heavy 24 vs 24/24. Findings intersect printed IDs; `more.curated_out` and `printed.py` reservations are not receipts.

## Usage note for coverage lane

```text
from tests.curated_eligibility_oracle import (
    opaque_item_key, opaque_url_key, expected_day, placement_violations, target_violations,
)
day = expected_day("live-2026-11-16")
identities = day["identities"]  # opaque identity -> allowed_destinations, desk, url_key, opening_target_key
# Coverage observes with tests.curated_fixture.semantic.observe(plan, facts):
# - join Home(item_id, version_id, kind, primary=True) via opaque_item_key; ignore primary=False,
#   reference and decorative occurrences for primary-home multiplicity.
# - placement_violations(identities, primary_homes) rejects foreign, forbidden, duplicate and missing homes.
# - targets: opening_target_key must equal the item/version identity; url_key is the separate ultimate URL.
```
The coverage lane consumes this expected artifact plus curated-test-framework-1's observed extraction at commit `72062f2d35e424ae6a8dc2c297be434d23818f36` (branch lane/curated-test-framework-1, worktree /private/tmp/wt-testfx): `backend/tests/curated_fixture/semantic.py` with `observe(plan, facts=None) -> Observation(homes, references, targets, decorative)`, `Home(kind body|band|more, primary, page, page_n, desk, section, print_class, label)`, `Reference`, `Target(opening_target, opening_kind item|page, page_ref, target_page, url, ...)`, `Decorative`, plus `duplicate_primary_homes`, `observed_scopes`, `observation_opens`, `open_target_problems`, `reference_problems`; tiny tracked public inputs live in `curated_fixture/synthetic_nights.json` + `synthetic.py`. Coverage joins observed `Home` objects directly (raw item_id+version_id) through `opaque_item_key` and passes `obs.homes` to `placement_violations`; references/decorative are separate and never homes; `Target` maps opening identity and ultimate URL into separate `opening_target_key`/`url_key` checks. This lane implements no observed extractor and no second winner algorithm; it takes no dependency on `curated_fixture`. For real captured days, report unproved exclusions/mutes/hidden as a gap instead of asserting them away; mandatory exceptions are proven on public synthetic exemplars.

## Reader-target proof plan (what to run next, not run here)

1. Compose the assembled post-coverage issue for each of the 12 stored day/frame pairs headlessly and extract observed homes/references/targets with the fixture lane's semantic helper.
2. Check `Page.svelte` pressability gate (sheet interactive, `open_item_id ?? item_id` in edition items, page_ref) and `Text.svelte` open target (`open_item_id ?? heading item_id`); assert opening target identity and ultimate URL separately against the oracle digests, including the 15 live same-URL collision groups.
3. In a headless real Svelte reader, keyboard-open and return for body, More, moved band, continuation and repeated-title rows: focus a pressable primitive, Enter/Space opens the intended item/version, Escape/back returns to the same page/focus; machine-resolvable target for every row exists in the edition.
4. Verify references resolve to valid destinations without counting as homes; decorative-only IDs never satisfy a home; hidden band leak, duplicate masked by missing home and swapped same-URL targets fail while a pure page-number shift passes.
5. Check both A4 and phone independently; no visible Chrome, no owner-facing messages.

## What this lane could not check

- No reader exclusions/mutes/source_desks/desk_rooms/desk_hidden/desk_order declarations exist in the six captured day files, so real-day eligibility, hidden-winner and exclusion/mute exceptions are unproved; only public synthetic exemplars prove those rules.
- Stored preview bundles embed no build commit, font/asset or cache conditions; preview commit is inferred and hashes/timings are frozen from files, not re-rendered here.
- Actual Svelte reader keyboard open+return and post-coverage assembled issue were not run (no product changes in this lane; coverage implementation not yet present).
- Original stored frames are pre-coverage baseline with observed gaps (e.g. live 100/109 attributions for 322 input keys), not acceptance.

## Friction

Stored preview bundles carry no build SHA or intake digest, so provenance had to be inferred from the preview worktree HEAD and bundle hashes; smallest fix: write build SHA and input digest into bundle metadata at build time.

## Checks

- Red-first tampered artifact: 2 failed / 17 deselected (expected), artifact restored sha256 `dbf9db709ec9…`; green 18 passed 1.26 s.
- Slow intake re-derivation: 1 passed 16.05 s (corpus present).
- `make verify-static-changed BASE=898b9f10f`: green for 2 python files (ruff/format/pyrefly 0; sizes 2 changed 0 over budget/ceiling; comments 0 unmarked; context-map green).
- Delta/sizes-delta/log-lint/friction: recorded in final report after worklog commit.

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find` — not_used (paths named directly by brief, review and source layouts)
- `make explain` — not_used (gate contracts read from Makefile and scripts)
- `make cost` — not_used (bounded focused tests measured directly)
- `make verdict` — not_run (no merge/push; lander owns assembled-tip verdict)
- `make lanes` — not_used (single lane worktree, no shared checkout edits)
- `make verify-fast` — not_run (wide suite belongs to lander; focused + scoped checks run)
- `make verify-full` — not_run (wide suite belongs to lander)
