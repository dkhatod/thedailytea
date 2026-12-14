# Standard changelog — 14 Dec, late (entries 1–17)

**TL;DR:** the archive for 14 Dec's first two blocks: test smart not wide, the base you measure against, durability, and the
exit-code traps. Read it only if your brief predates 15 Dec; the newest entries are in `STANDARD-CHANGELOG.md`.

Part of the standard changelog — the live page is `STANDARD-CHANGELOG.md`; the later block of this day is
`STANDARD-CHANGELOG-2026-12-14.md`.

## 14 Dec, late — testing, bases, and durability

1. **Test smart, not wide.** Use `check_sizes --changed`, `static_delta --base 1084f1eaa`, `make verdict`, and **only the test
   files your change owns**. **Never start `verify-fast` or `verify-full`** in a lane — it proves things about 300 other commits
   and costs minutes. Measured across 15 logs: `check_sizes` 22 mentions, `verdict` 20, `static_delta` 15, `verify-fast` 7 (almost
   all *skipped*). The lanes already vote with their commands.
2. **Base is `1084f1eaa`, never `origin/main`.** `origin/main` is 318 commits divergent, so it reports other people's work as
   "introduced" (16 findings in one lane, 829 in another, on trees identical to their own HEAD).
3. **`timeout` is not on every machine.** `command -v timeout` first; otherwise `perl -e 'alarm N; exec @ARGV' N <cmd>` (exit 142 =
   alarm). A "bounded" loop written with a missing `timeout` runs unbounded — that is how a lane died at 45 minutes.
4. **Durability:** commit inside the first 10 minutes (a `wip(lane):` commit is fine), `STATE.md` at every commit, and with ~15
   minutes of budget left stop building and write the work log + report.
5. **Never write to the shared checkout.** Edits go in your worktree; the lander owns the integration branch. One lane watched its
   `memguard.sh` edit revert mid-flight because another lane ran a `git checkout --`.
6. **Evidence goes where the manager can see it**: `harness-local/agent-workflow/evidence/<lane>/` in the **shared** checkout (the
   `make evidence REL=` target may be unlanded — use the absolute path and say so).
7. **A missing target is a finding, not a stop.** `make evidence`, `make scorecard`, `make reds` may not exist on your base: say
   `NOT PRESENT (unlanded, see <branch>)` and use the documented substitute.
8. **Length:** no byte cap on a report; the only mechanical cap is the **read cut ~8 KB** (a longer page gets a 5-line TL;DR and
   sections). Judge writing by `docs/harness/WRITING.md`'s substance tests, not word counts.
9. **Work log §10 is an enum**: `not_known | not_needed | blocked (error: …) | wrong_shape (ran, then I used …)`. `not_known` is a
   briefing defect with a location, and it is the most useful line you can write for the next lane.
10. **Claims take files, not directories or globs** (until the fix lands): `CLAIM="a.py b.py"`, max five.
11. **A killed or stopped background job is not a result.** If you must wait on one, write its id into `STATE.md` *before* ending the
    turn, and `bg_result` it after — a lane that ends while waiting loses the answer to the agent that started it.

## 14 Dec, late — two exit-code traps and a dead lane's lock

12. **`make` returns 2 for *any* failed recipe.** A gate's real code is on its **last stderr line** (`verdict: exit 1 — NOT SAFE …`).
    Two lanes spent hours "sitting at UNKNOWN (exit 2)" when the truth was **`NOT SAFE`, on a size budget, which no lake run can
    clear.** Read the tool's line, not make's.
13. **A dead lane leaves `index.lock`.** A 2 h 37 m old `index.lock` (326 727 B) made `git add` and `git commit` exit **128**; the
    fix is `mv` it aside with a name that says why (`index.lock.stale-from-dead-lane-<time>`), then commit. Check it before you
    conclude a tree is broken.
14. **One path for the lake, everywhere.** `TDT_VISIBILITY_HOME` must be set for the run *and* every reader, or each worktree
    consults its own empty lake and reports `no run` for a run that exists.

15. **A pytest hook is only as live as its loader.** `pytest-receipts` found the plugin was **never loaded** for a bare run —
    `binding.py`'s `-p` is used only by `observe run`. Before writing a hook, check `conftest.py` / `addopts` / `binding.py`.
16. **Never export `TDT_LANE` on the same command line as the suite**: `test_write_snapshot_probes` asserts the exact `TDT_*` set a
    snapshot records, so your own env var changes a pinned test. Use `monkeypatch.delenv("TDT_LANE", …)` in tests.
17. **The claim ledger caps a lane at 5 code paths.** When a change needs a sixth (e.g. `scripts/size_budgets.json`), make the
    smaller design — the cap is a ratchet, not an obstacle; say which path you left unclaimed.
