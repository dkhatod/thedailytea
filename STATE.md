# STATE — lane/comment-gate-pass2

**Next command:** implement the two blocker fixes in `scripts/check_comments.py` (refusals exit
2; newline counting across skipped strings/templates/regexes) and the three edge fixes (`# ruff:
noqa` pragma, line-leading regex, `.svelte <style>` as CSS); then `--report` and lower pins.

**Open question:** none. Base = `lane/comment-gate` @ `124f73cb0` (not in `origin/land/final5`).

**Last thing that worked:** red tests written first — `uv run pytest
scripts/tests/test_check_comments.py -q` → 8 failed, 17 passed at a pristine
`scripts/check_comments.py` (refusals exit 1, multi-line template shifts the JS line count,
`# ruff: noqa` counted, style block JS-scanned, bogus block comment on a line-leading regex).
