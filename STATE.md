# STATE — lane/curated-stale-tests-d59-1

- Worktree /tmp/wt-stale1; base lane/curated-oracles-repin-1 @ d04faa03d (corpus present).
- Pre-state: 6 failed in 279.36 s (`TDTOBS_TEST_TIMEOUT_SECONDS=0 TDTOBS_FAULTHANDLER_SECONDS=0 uv run pytest -q -p no:randomly -n 2 --timeout=0` on the six owning nodes), log /tmp/stale1-pre.log.
- Findings: phase2 live-day prints 0 ALSO lines (D59); reading_front kicker prints style label `News`, not fixture token `Reading / News · featured`; pairing reading page carries From More band + More repeats band teaser ids; drawing host B (src-astralcodexten, desk substack) has no route → route.fallback, art.forms (), host A (news desk) has form news.lead; stories 429 unlabelled grouped pairs all from the four room-wire-2026-12-02 captures.
- Next: rewrite the five test nodes to current contracts; dated decisions note for accepted From More band; real-desk form pin; worklog.
- Open question: More repeating a From More band id is a consequence of the accepted band (GAP-01 print-once not landed); rewrite per current contract, report if one-print should be an owner decision.
- Last worked: pre-state red on all six nodes at d04faa03d.
