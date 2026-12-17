# STATE — lane escape-at-landing

Worktree `/tmp/wt-eal`; branch `lane/escape-at-landing` off `origin/land/final5` = `c0ca5ef29`,
stacked on `lane/ci-calls-floor-pass2` and `lane/escape-line-semantics` (both merged `--no-ff`,
derived-only conflicts resolved to final5 and to be re-derived at the tip).

## Next command

Implement the observed `land-suite` truth run (`scripts/land_check.py`), the selection recorded at
the landing (`observe affected --record --base <tip> --pr <sha>`), `scripts/escape_rate.py` +
`make escape-rate`, and the `judged` stage rule in `escape_scoring._clean_runs_at`.

## Last thing that worked

Both stack merges committed (`7ee0cefff`, `cf61efa64`).

## Open question

Whether the observed run's lake row lands in the same lake from a linked worktree (study says yes
via `shared_checkout`; temp-lake test proves the row shape, the shared-lake read is code-read only).
