# Standard changelog — read the entry dated after you launched

**TL;DR:** the law changed while you were being briefed; this page is the delta, newest block first, and every entry is
numbered oldest-first so a lane can name one (`STANDARD-CHANGELOG.md` 33). If your brief predates the block below, read it
before your first command — it overrides the brief. The two 14 Dec blocks are archived beside this page; a lane that only
needs the delta reads this page alone.

**Why this file exists:** the standard changed eight times in one night while lanes were running. A lane that follows its
original brief is following a stale hypothesis; this is the delta, newest first. Read it before your first command if your brief
predates the date.

**The size rule, applied here.** Past the ~8 KB read cut a page is served as a stub that looks like an end of file, so this
page holds only the newest block; when that does not fit, it moves to a dated page and this one keeps the row.

## Where the rest of the record is

| block | entries | page |
|---|---|---|
| 15 Dec — the owner's product ruling, one home, and both judges | 32–37 | this page |
| 14 Dec, later — the claims gate, and the two rules inserted as `18a`/`19a` | 18–31 | `STANDARD-CHANGELOG-2026-12-14.md` |
| 14 Dec, late — testing, bases, durability, and two exit-code traps | 1–17 | `STANDARD-CHANGELOG-2026-12-14-early.md` |

## 15 Dec — the owner's product ruling, one home, and both judges

32. **PRODUCT RULING (owner, 15 Dec): no logos in the paper.** An institution or brand mark printed as a story's picture *reads
    like an ad* and breaks the immersion — so it is not a picture, and it is **not a beacon either**. `beacon-rule`'s decision
    (`docs/decisions.md` row 28, Provisional) framed the question as *"is a logo a tracking pixel?"* and concluded *"logo is a
    picture"*. **The owner's frame is the right one: is it editorial imagery or a promotional mark?** Promotional marks get a
    **distinct reason code** (`promotional_mark`, never `beacon`), are dropped from `picture`, and the block renders text-led.
    **The reversal trigger is no longer "42 of 1 293"** — it is the owner saying so, and that is what happened.

33. **One home, and the manager is not exempt.** `standard-sync` resolved the split the only way it can be resolved: the
    tracked `docs/harness/` is **canonical**, the untracked `harness-local/agent-workflow/briefs/` copies are **deleted**, and the
    manager edits the tracked copy (through a lane, like everyone else). Its evidence for why a blind copy would have failed:
    mtime was useless — every tracked page read `16:28`, which is `git checkout`'s write time, not authoring time — so it compared
    **content** and found the tracked copies **path-correct but older**, the untracked ones **newer but still citing `briefs/`**.
    **Four pages had to be merged, not copied.** A "which copy is newer" question answered by mtime is the same defect as a pin that
    never moved. **`one-home` finished it:** the 28 copies are gone from both roots, so `make harness-docs` has nothing left to
    red on, `HEAD.md` names `<clone>` instead of one machine's home directory, and this page is split so the newest block is under
    the read cut — a page past it is served as a stub that looks like an end of file.

34. **Run both judges, never one.** `reviews` had every scoped gate green — `explain`, `check_sizes`, `static_delta`, its own 20 tests —
    and **two real gates were red on its commit**: `test_no_file_under_scripts_gained_a_raw_runner` (its new script used raw
    `subprocess`) and `test_the_scan_reads_this_tree` (its `STATE.md` lost every committed heading). Both are **cheap tree-shape
    tests**, both were found only by running the wide pair (1 648 passed, 5 failed, 719 s). **The fix is not the 12-minute run**: it is
    that `make gate` has a *missing half* — the tree-shape tests belong in the 20 s path, not in the suite.
35. **`scripts/explain_targets.py` is at 535/537 — 2 lines.** Two census rows for a new target cost ~10, so **any new target now
    needs a row moved to `explain_non_gates.py` first.** A wall that recurs three times is a missing seam, not bad luck.

36. **Every lane prompt lives in a file, because an inline prompt dies with the context.** Pi froze twice tonight (the crash
    record says **`write EIO`**, with Tailscale up — an I/O fault, not CPU or RAM). Both times the *work* survived as branches and the
    *briefs* did not. So: launch from `briefs/<lane>.md`, and a relaunch after a freeze is a file read, not a memory. Same rule as
    "commit inside ten minutes", one layer up: **the manager's state must be on disk too.**
37. **`land/final` exists** (330aa53fd) — the converged head is a real branch, not a plan. A resume starts there, not from `queue7`.
