# STATE — dx-comments-gate-1-pass2 (comments gate review blockers)

- Worktree /private/tmp/wt-comments2; branch lane/dx-comments-gate-1-pass2; base lane/dx-comments-gate-1 cdbb46640; skip OptMem; headless only; no merge/push/PR.
- Fixed both review blockers red-first: `GENERATED_HEADER` now matches standalone `// @generated`/`# @generated` (boundary `(?<!\w)`, whitespace-tolerant generated-by/do-not-edit); why templates with angle-bracket tokens or quoted/backticked/bare placeholders rejected while real backticked/quoted prose passes; generic generated/vendor dir and header breadth documented in script docstring + HOWTO-tooling.
- Kept checks small: moved comment delimiter/prose/block helpers to scripts/comment_git.py; check_comments.py 691/700, comment_git.py 117 lines; tests 37 -> 41 passed.
- Gates: `make check-comments` whole tree green (pins unchanged, 21,074 unmarked); `make verify-static-changed BASE=898b9f10f` green at final tip; context map written last after this worklog and committed last; `make log-lint` green; sizes 0 over budget/ceiling.
- Limits: why owner/ADR existence and approval stay human review; generated/vendor directory and first-five-line header exclusions are documented conventions, not proof; no tracked vendor tree (scratch tested). Worklog evidence/worklogs/lanes/dx-comments-gate-1-pass2.md.
- Next: independent review of pass2 tip; no merge/push.
