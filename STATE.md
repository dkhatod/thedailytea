# STATE — lane/curated-template-wins-fix-1

- Worktree /tmp/wt-ctwf1 from origin/land/final5 @ 746ebe584 (land-78). Pre worktree /tmp/wt-ctwf1-pre @ 1b1fd36b5; HEAD timing worktree /tmp/wt-ctwf1-head @ 746ebe584.
- Red-first committed at 735a5f13d (3 failed, 1 passed). Fix implemented and docs updated; owning tests 22 passed; cheap-day post-fix 6/6 findings-only.
- Next command: commit this state, then run rederive.py (it updates concepts/stamps and size pins), commit derived files, then make verify-changed BASE=746ebe584, static_delta, seam, lint-imports, tip-audit, context-map LAST.
- Last worked: split template_offers.py + walk_compose.py to bring sizes to 0 over (arrange 286/309, deskflow 667/684, search 344/347, templates 251/251), updated docs paths.
- Open question: none known; verify-changed wall-signal needs rederive stamps committed.
