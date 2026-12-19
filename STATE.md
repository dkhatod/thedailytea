# STATE — lane/curated-template-wins-fix-1

- Worktree: /tmp/wt-ctwf1 (branch lane/curated-template-wins-fix-1) from origin/land/final5 @ 746ebe584 (floor land-78).
- Pre-d8a comparison worktree: /tmp/wt-ctwf1-pre (detached @ 1b1fd36b5 = d8aec9326^).
- Reproduced: pre-d8a cheap-day hashes 6/6 match (6.9 s); HEAD 6/6 moved (4.0 s), quiet-2026-11-10 phone news page.template briefing_lead (0.159, entry 1.0, prims 21) -> still_hero (0.384, entry 0.0, prims 19), reading_order 105 -> 103; watching-2026-11-15 a4 display_page (0.179, entry 0.5, pages 7) -> still_hero (0.474, entry 0.0, pages 8). Probe time 2 days/4 plans: pre 3.16 s, HEAD 1.09 s.
- Next: write corpus template-win oracle test red-first, then implement deskflow.template_offers gate + search.templates offers param + arrange.walked conditional call; update ADR-0088 am38 + docs/decisions + docs/composition-engine; add worklog; checks; no merge/push.
- Last worked: created worktree, pre worktree, ran hash check and probes.

- Red-first committed: 3 failed, 1 passed in 4.38 s (test_curated_template_wins 2 red on quiet/watching; wiring test red on missing search.template_offers; existing firewall green).
