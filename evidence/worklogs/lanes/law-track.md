# law-track — work log

**Wall clock:** 2026-12-15T00:15:34-05:00 → 2026-12-15T01:35:00-05:00   **Commands:** 41   **Guarded seconds:** ~210
**Tip at start:** cdeefdeb0   **Tip at end:** (this branch)   **Files touched:** 8 (1 new tracked page, 3 code, 2 tests, 2 docs)
**Base:** `origin/land/final5 @ cdeefdeb0` · worktree `/tmp/wt-lawtr` · branch `lane/law-track` · proof worktree `/tmp/wt-lawtr-clean` (plain `--detach`, **no** `harness-local/`)

## LOG

```jsonl
{"t": "2026-12-15T00:15:34-05:00", "stamp": "observed", "why": "lane start", "cmd": "make lane-start LANE=law-track"}
{"t": "2026-12-15T00:24:10-05:00", "stamp": "observed", "why": "the move + resolver", "cmd": "git commit -m wip(lane/law-track)", "rc": 0}
{"t": "2026-12-15T00:41:02-05:00", "stamp": "observed", "why": "35 copies measured, archived, deleted", "cmd": "rm harness-local/agent-workflow/LAW-QUEUE.md (x35)", "count": 35, "distinct_versions": 13}
{"t": "2026-12-15T00:52:31-05:00", "stamp": "observed", "why": "clean worktree, no harness-local", "cmd": "make law-check", "rc": 0, "log_bytes": 2765}
{"t": "2026-12-15T00:58:44-05:00", "stamp": "observed", "why": "planted absent path", "cmd": "python scripts/law_check.py --allow-dirty", "rc": 1, "reds": 1}
{"t": "2026-12-15T01:12:20-05:00", "stamp": "observed", "why": "comma claim, red first", "cmd": "pytest scripts/tests/test_lanes.py -k comma", "rc": 1, "said": "claimed 1 path(s) … scripts/x.py,scripts/y.py"}
{"t": "2026-12-15T01:22:03-05:00", "stamp": "observed", "why": "gates", "cmd": "make selftest / make explain / ruff / static_delta", "rc": 0}
```

## 1. Where I started, and why there

At the caller: `make law-check` → `scripts/law_check.py:78` → one string. The brief's class was right and **understated**:
it says three copies in 40 minutes; I found **35 copies across the 64 worktrees of this clone, in 13 distinct versions**,
from **16 831 B / 23 numbered rules** to **39 834 B / 43**, plus the clone and a fresh clone with none. Each tree's gate
was green or red according to which copy it happened to hold. That is not a stale page; it is **thirteen different laws**.

## 2. The recon that paid, and the recon that did not

Paid: `git worktree list --porcelain` + a byte/section/sha census of every copy (one loop, 6 s) — it turned "three copies"
into a number, and it is the evidence that made the deletion the obviously right move rather than a hunch.
Paid: reading `scripts/harness_docs.py` end to end before writing the resolver — `CANONICAL` already existed, so the fix
was two lines and not a new mechanism. Its `PROMOTED` map was the second discovery: registering the page there converts an
**uncommittable deletion** into an **enforced invariant**, which is the only place this class can be closed (§74).
Did not pay: `make evidence` (absent at this base, `make lane-start` wrote the log instead), `harness/bin/harness.py selftest`
(the command is `python -m harness.core.selftest`, the `harness.py` CLI has four subcommands and none is `selftest`) — 20 s.
Did not pay: assuming `timeout` exists because `MANAGER.md` says so. It is **absent** (`command -v timeout` → rc 1); the page
lied and the first capped proof returned rc 127. Every later command uses the `perl` cap this lane fixed.

## 3. Decisions, and what decided them

- **Resolver, not a constant.** `LAW_PAGE = str(harness_docs.CANONICAL / "LAW-QUEUE.md")`, plus `CHANGELOG_PAGE` and
  `ARCHIVE_GLOB` through the same root. One literal for `docs/harness/` in one module; moving the standard again is one edit.
- **Register the page in `harness_docs.PROMOTED`.** The brief asked for a deletion that **no commit can carry**
  (`harness-local/` is gitignored). A deletion by hand is a habit, and §80(b) says a habit is not enforcement. Registered,
  `make harness-docs` prints `a copy of LAW-QUEUE is back at the path it moved from` on any tree that still has one, and
  `check_read_cut` gives the page its 5-line `TL;DR:` — which a 40 KB page over the 8 KB read cut needs anyway.
- **The page had to be made true, not just moved.** Reading it at its new tracked path, the gate found **15 reds** in §68–§80:
  11 rules with **no status header** (they were added after 15 Dec enforcement began) and 4 claims of paths/targets a reader
  cannot find. I gave each rule the status it can defend: **3 `LANDED @ 0e903a5c1`** (the sha that added
  `harness/devx/worklog_lint.py`, true of §68's LOG lint, §71's tracked harness tier and §72's lint-not-grep) and **10 `PROSE`**
  (advice with no check in the tree). Two names that assert an **absence** are now struck (`~~harness-local/agent-workflow/tools/~~`,
  the generated `~~harness/report/report.md~~`), one proposed target is no longer written as a target (`probe-absent`, which
  does not exist — that absence *is* §76), and one placeholder left a code span (`check: <id>`).
  **The PROSE count is the honest measure of the gap, not a green**: 22 of 52 audited rules are self-certified, and §77 (itself
  PROSE) is the rule that would make each name one.
- **The comma claim splits, and is not refused.** A claim is advisory and `--check` takes one path with no split, so a comma
  cannot cost a writer the ability to name a path that contains one; splitting turns "one file named `a,b,c`" into the two
  files the writer meant.
- **`MANAGER.md`'s cap block was rewritten, not patched.** The page taught two false things: the cap spelling execs a program
  named `30`, and `timeout` "has been installed on this machine" (measured absent). Both are now measured lines.

## 4. Dead ends, with their price

- **Deleting the copies in trees that have no tracked page leaves them at `exit 2 NOT MEASURED`.** I did it anyway: a loud
  `2` naming the tracked path beat a quiet `0` over a 23-rule page, and the alternative (leaving the copies) is the class.
  Archived first — `/tmp/law-copies-2026-12-15` holds the **13 distinct versions** (404 KB) plus the manifest of the 35 paths,
  so the one irreversible-looking act in this lane is reversible for the session. Cost of the deliberation: ~4 min.
- **`make law-check` on a planted page returns 2, not 1.** `make` answers 2 for any failed recipe; the child's own code is in
  the log (`law-check: exit 1 - 1 defect(s)`). Prove a *code* with `python scripts/law_check.py`, not the target (§57, §79).
- **`harness-docs` is still red, and it is not mine.** 3 findings, all `harness/devx/worklog_lint.py:10,110,148`
  (`briefs/WORKLOG.md`, `briefs/HEAD.md`) — **identical on the base** (`/tmp/wt-law-base @ cdeefdeb0`, rc 1, same three lines).
  `make lanes --check harness/devx/worklog_lint.py` says **claimed by `devx-home`** (1h 6m), so I did not repoint another
  lane's docstrings. It is a 3-string fix for whoever holds that file.

## 5. What I could not find

- **A mechanical guard for the cap idiom.** §80(b) says no page may teach a command that does not run; after this lane no
  tracked page *teaches* the broken form, but the only thing that keeps it out is a lane reading the file. A `page-command`
  lint that executes each fenced command is the real instrument and is not in the tree; naming it as PROSE is all §80 can do.
- **Any check behind 22 of the 52 rules.** `make explain` lists 35 gates; none of them looks at a rule's *body* beyond the path
  and target existence `law-check` already does.

## 6. Where I waited

Nothing waited on a person. One wait on a tool: the empty `.venv` in the proof worktree (`uv run` built it in 176 ms — the
cache, not a download). Nothing exceeded 300 s; the longest single command was `make selftest` at 3.6 s.

## 7. What I would delete, and what I would keep

Deleted: **35 untracked copies of a law page** — 13 different laws wearing one name, in a directory no reviewer can see.
That is the one deletion I believe in, and it is the one no commit could carry. Kept: the page's **bodies**, verbatim, because
the rules were paid for by lanes that hit the defect; what changed is where they live and whether each says where it is true.

## 8. What I would tell the next lane, in three lines

1. **A gate that reads an untracked file is a gate over `rm`.** Before trusting a green, `git ls-files` the thing it read.
2. **`make law-check` is green now and means something**: 52 audited rules, 0 reds, and it is green in a clean clone with no
   `harness-local/` — proof that the law travels. If it reds on `a copy of LAW-QUEUE is back`, delete that file: it is a
   second home, not a backup.
3. **Cap with `perl -e 'alarm shift; exec @ARGV or die "cannot exec: $!\n"' N <cmd>`** and echo the child's rc; `timeout` is
   absent here, and a cap without `or die` reports a missing binary as `rc 0`.

## 9. Estimates, tagged

- (evidenced) The clean-worktree `make law-check` is exit 0 with the counts line, 2 765 B of log: `/tmp/wt-lawtr-clean`.
- (evidenced) A planted absent path reds: `scripts/law_check.py` rc 1, `RED … §81 path scripts/absent-probe-xyz.py is absent from the tree at HEAD`.
- (evidenced) 35 copies, 13 distinct versions, 16 831 B…39 834 B, 23…43 numbered rules; manifest at `/tmp/law-copies-2026-12-15/manifest.tsv`.
- (unevidenced) That no other lane is holding a *fourteenth* version outside the 64 worktrees I can see.

## 10. Tools I did not use, and why

- `make find` — not_needed: the subject was one literal at `scripts/law_check.py:78`, named by the brief and confirmed at the caller.
- `make explain` — not_used: every gate I ran was named by the brief, and the one question I had (does `law-check` classify
  itself?) is answered by its own counts line.
- `make cost` — not_needed: no command here approaches the 300 s rule (longest measured: 3.6 s, `make selftest`).
- `make verdict` — not_used: the base was clean for my files and `static_delta --base cdeefdeb0` settles it in 1 s.
- `make lanes` — not_used for coordination (I ran `--check` once, on `harness/devx/worklog_lint.py`, which is how I learned
  another lane holds it and left the file alone); no claim was contested in this lane.
