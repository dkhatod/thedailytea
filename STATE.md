# STATE — lane/base-reds-curated-2

## Done
- Reproduced both base-reds at floor `8b4a44baa` in `/tmp/wt-brc2` (corpus present):
  stories live-day 15.86 s pytest / 23 s wall; desk flow [a4] 57.79 s / 64 s; [phone] 78.89 s / 86 s.
- Stories red: stale expectation vs owner D59 (1 Dec; reading page owns only its article; ALSO members
  go to More). 969edc8e7 removed the only product also_items call; 981fb02c1 updated a sibling only.
  Rewrote live-day test to D59 (each declared member prints once on a More page with a ledger key,
  no overrun ALSO line, no undeclared member, no repeated story); moved fixture helpers out to keep
  the test file within its size budget.
- Desk flow red: real product/critic defects fixed at root (see worklog and commit messages):
  printed-id policy split to critic/printed_policy.py; More candidates allowed for foreign; read
  features excluded from desk rows; leftovers appended as rows for all formats; RecipePass fresh
  PageFiller (route_item_pages.fresh_sections); From More band excludes already printed pages;
  exhibit skipped when a page form already drew the suite; committed ALSO members rank first in
  More (more_held.py); breather/opener keep desk_id; historical route pages state batch item ids
  and replace_desk_pages keeps unrepresented desk items; deskflow helpers split to keep sizes 0 over.
- Verified passes: stories live-day (17.28 s / 28 s before split; split rerun in progress);
  desk flow [a4] 82.96 s pytest / 91 s wall; [phone] 190.43 s pytest / 202 s wall (user 167.9 s;
  default 300 s deadline; a loaded-machine attempt timed out at 305 s wall with 121 s user CPU
  while load avg was ~143, then passed alone at load ~44). critic membership+rundown 35 passed 0.27 s;
  More/cover pairing/pairing returns/desk forms 42 passed 13 s; opener fast 21 passed 0.45 s;
  ruff check/format clean; import contracts green; make log-lint green; sizes 0 over (19 changed files).

## Next command
- Wait for /tmp/brc2-deskrest.log (remaining desk flow tests incl sitting).
- Then final: update worklog/STATE, commit; run rederive.py; context_map --write; commit;
  verify-static-changed BASE=8b4a44baa; check-sizes-changed; verify-static-delta; seam check;
  rederive at final commit; report final sha.

## Last thing that worked
- desk flow [phone] 1 passed in 190.43 s (wall 202 s) after all product/route fixes, default deadline.
