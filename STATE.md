# STATE — lane/curated-129-contracts-1

- Worktree /private/tmp/wt-c129c, branch lane/curated-129-contracts-1, base land/land-79 9b62c56b7. Docs/ADR amendments only; no product code edits; skip OptMem; no merge/push.
- Owner final ballot (20 Dec): residual More, strict hidden winners, Option A. Added docs/adr/0101-amendment-01-every-eligible-item-keeps-one-home.md and docs/adr/0102-amendment-01-a-rest-stands-on-its-own-material.md; supersession/clarification notes in 0101, 0088 am10/am11/am19, 0110, 0138, 0092, 0100, 0102.
- Linked docs synced: curated-edition-design, curated-edition-page-kit, composition-engine, composition-engine-decisions, style-authoring, composition-engine-gaps (GAP-68/77 annotations), decisions.md historic example note.
- Baseline refs recorded: base 9b62c56b7, doc-map line refs at preview b3e8f25b0; do not freeze frames/expected sets here (manager confirmed; coverage/acceptance later).
- Routing sibling a9503e7dd5eb41958d6f9aaba02b4421 confirmed: explicit open assignment wins; explicit hidden assignment → More only (desk.hidden {desk, into:"more"}); hidden winning claim → fallback/More only never promoted; hidden loser no veto; unopened opt-in ≠ hidden; exclusions/mutes upstream.
- Generated: adr_index --write (243 ADRs); worklog then rederive; context_map --write last after staging tracked new files. Gate receipts: check_doc_citations/freshness/headings, adr_index --check, context_map --check, concepts --check, harness_docs, log-lint; verify-changed if run.
- Next: final gates at committed tip; report to manager; no merge/push.
