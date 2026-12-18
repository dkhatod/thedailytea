# Rules waiting for the tracked changelog

**TL;DR:** 45 rules, each opening `LANDED @ <sha>`, `UNMERGED @ <branch>` or `PROSE`; `make law-check` enforces the header, the paths, the
`make` targets and the sha. **Tracked at `docs/harness/LAW-QUEUE.md` since 15 Dec** — this page has history, so it is committed rather than kept in a
lane's private tree, and a fresh clone reads the same law as the tree it was branched from. **Rules now arrive by a lane:** a new rule lands here in
a commit through a lane, never by hand in a gitignored copy.

> **Measured, 15 Dec (`rev-law-2`):** of §38–65 — **12 hold · 10 stale · 6 unverifiable**; **1 of 28 is mechanically enforced**
> (§54, by `test_ops.py:152` — *corrected 16 Dec: that line asserts `ops.py` composes no `"merge",`, and line 153 that `--ff-only` is
> absent; neither measures `git merge-tree` before a merge, so the test guards §54's **hazard**, not §54's rule. The 1 of 28 is the 15 Dec
> reading; its citation was wrong*), 2 more are named by a gate, **25 are prose**. The class: *the law is honest where a lane paid for it
> (§46 §48 §52 §54 §57 landed because someone made them red) and fiction where a lane planned it (§42 §45 §49 §53 §60 §62)* — and
> nothing distinguishes the two, because §63 had no enforcement and this file carried no sha. **Since 15 Dec that changed:**
> every rule opens with a status line and `make law-check` enforces it — the 38 defects the gate found were the measure of that.
>
> **Owner decisions on that report (15 Dec):**
> - **DELETE §42** (`make quick` — the artefact never landed; a rule whose command does not exist becomes a re-derived "fact").
> - **MERGE §62 into §60** (diagnosis + fixes; §62 restated them as accomplished, which they are not).
> - **MERGE §45 into `docs/harness/CAPACITY.md`** (a measured report + ruling, not a process rule; keep the wave formula).
> - **DELETE §53** (asks `check_sizes` for a headroom column it does not print; re-file when the artefact does).
> - **DELETE §65 from the law** (a machine fact — `NODE_OPTIONS` — not a tree fact; one line in `TOOLBELT.md`, rest in a setup page).
> - **KEEP §63 and give it teeth:** every rule below states `LANDED @ <sha>` or `UNMERGED @ <branch>`, and a gate reds any rule that
>   names a path or target absent from the tree (`lane/law-gate`). **Enforced since 15 Dec:** `make law-check`.
>
> **Status legend:** `LANDED @ sha` = true of the tree · `UNMERGED @ branch` = true only on a branch · `PROSE` = advice with no check.
`WITHDRAWN (owner, 15 Dec) — see <where>` and `MERGED into §NN (owner, 15 Dec)` are **terminal**, and the number stays because citations
exist. A retirement is **declared, not mentioned**: the gate reads the word only when it opens a line **at the true left margin**, or when it sits on the
status line outside quotation marks — never from mid-sentence prose (§69's "on the merged head" is a rule about a head, not a retirement) and
never from a quotation (changelog entry 39 reports that `git branch -d` refused "not fully merged", and a keyword match retired that live
entry). **Indented, bulleted, tabled, quoted or behind a nested quote, the word retires nothing — and the gate refuses it rather than reading it as the rule's status:** a `MERGED` four spaces in — or behind `-`, `|` or a
second `>`, where the gate used to retire nothing **and** red nothing — retired a live `LANDED` rule and
took its sha check with it (§107, one commit after §108 red), so the word now retires nothing there — and the gate **reds it out loud** rather
than ignoring it, because a status that hides is worse than one that is refused. A bullet (`-`, `*`, `+`), an ordered marker (`1.`, `1)`) or a task item (`- [x]`), a table
pipe or a nested quote is refused **whatever the status**: nothing can declare behind them, so the reader sees a retirement the gate does not. Two shapes are not a hiding: a **fenced** line is a
quotation and is never refused (the rule whose marker sits in a fence stays `LANDED` with its sha asked either way), and pure **indentation** is not
refused on a rule with no sha or branch to retire — a `PROSE` rule illustrating the syntax, or the dated record — because there the word buys nothing
back and the refusal would be a red about formatting with no claim behind it. **What a terminal rule still pays:** its status and its sha are not audited, and **every path, `make` target and absence sentence its
body keeps still is** — a body deleted by halves reds instead of passing as history, and the gate prints that cost beside the count, because
`5 terminal` read as a status is the free pass §63 exists to close. A **merged** rule keeps its heading and loses its body — content that
moved must not read as fact where it used to be — while a **withdrawn** rule keeps its body, because content retired is a record. A name a
rule asserts is **absent** is struck (`~~scripts/x.py~~`): the gate **resolves the strike like the path it names** — the repo-relative path, a
directory of it, or a **basename** in any directory, case folded, because this checkout folds case — prints the absence it verified, and reds
a struck name the tree has. Comparing the exact string alone is what certified a struck bare name as `ok … asserted absent` while
`scripts/quick.py` was at HEAD, and an assertion of absence needs the resolution a real path gets or it is a green over nothing.

> **`make law-check`** (`scripts/law_check.py`) reds a rule with **no status header**, a **path or `make` target absent from the tree at
> HEAD** (unless the rule says `UNMERGED @ <branch>` and the branch carries it — then the page says so), a **`LANDED @ <sha>` that is not an
> ancestor of HEAD**, a **`LANDED @ <sha>` whose own tree does not carry a path the rule names** (`NOT PRESENT AT <sha>: <path>` — the 16 Dec
> review found `6d503521b` certified 11 rules and held no `scripts/law_check.py`), a **struck name the tree does have**, a **body sentence
> that calls a named path absent while the tree has it** ("the file does not exist and … `scripts/quick.py` → **0**" was false one commit
> after the same rule's status line said `LANDED @ 972098f6d`), an **`UNMERGED` whose every path is already at HEAD** (an escape used for
> nothing), or a **TL;DR count that disagrees with the headings**; exit 2 on a dirty tree or when the law page is absent (NOT MEASURED, never
> green). It parses this file and the live `docs/harness/STANDARD-CHANGELOG.md`; the dated changelog pages are the **record** of what was true
> then, not audited against today. **Three limits it states rather than hides:** an absence is read from a **list** of present-tense phrases
> (`does not exist`, `did not land`, `no remote contains`, …) within **40 characters back and 120 forward** of the name — both numbers are a
> choice, not a measurement, and both are printed here and in the gate's own legend so the reach is not a secret; they are asymmetric because
> a claim's subject usually comes before its predicate, and the forward reach has to clear a command and an arrow. Right at the edge a false
> absence **two characters** out of reach passes (one did), so the next spelling **and** the next distance re-open the class (§75). A **time-scoped history**
> sentence is one placed at a **date** or at a **sha** (“`scripts/law_claims.py` was not in this tree at `4b98efb9e`”): it is about *then* and is
> **not read as a claim about today**. A sha is a place the gate can ask, so it excuses only the names that commit's tree does **not** carry —
> `` `law_check.py` was not in this tree at `4b98efb9e` `` is a red, because that commit has it. A **ref** the gate can resolve
> (`HEAD~12`, `origin/main`) names the same kind of place and is resolved to the commit it names first, so the same fact reads
> the same either way; bare `HEAD` is not a scope, because it is the tree the claim is checked against. A scope that does **not**
> resolve is not a scope: `abcdef1`, `1234567` and `20261215` matched the hex pattern and excused a sentence the tree contradicts,
> because `has_path` on a failing `cat-file` is `False` — a typo, a count or a date written without dashes buys no silence. A date
> is not resolved (date → commit is a second reader of `git log`), so it excuses the whole sentence and the price is stated with
> it: a false *dated* absence is never caught here. Each path a sentence names is asked **separately** against that place, because
> the question is (place, path) and not (sentence): one sentence can be false about one name and true about the next, and it reds
> for the one it is false about. The words `until`, `before`, `as of` are **not** a scope: “as of today X
> does not exist” is a claim about now, and keying the exemption on them silenced five false claims. And an absence
> asserted about a **pronoun** (“It does not exist at HEAD”) is unreachable — the
> name is in the sentence before, no window reaches it — so §76 names its artefact's target instead of pointing at it, and a test fails if a
> rule body ever writes the shape again.


**Why a queue, where it lives, and how a rule arrives (15 Dec, owner decision (A)).** The queue lived inside the gitignored
`harness-local/agent-workflow/` tree as `LAW-QUEUE.md` — **`.gitignore:12`** — and it was not one page: this lane found **35 copies across
the 64 worktrees of this clone, in 13 distinct versions**, from **16 831 B / 23 numbered rules** to **39 834 B / 43**, and a fresh clone had
**none**, so `make law-check` went **9 reds, exit 2 → 0 reds, exit 0** depending on which copy it read. **A history gate over an untracked
file is a gate over `rm`.** It is now tracked here, `law_check.py` resolves the path through `scripts/harness_docs.py` (`CANONICAL`, no literal), and
`harness-docs` names this page a second home if a copy reappears in `harness-local/`. **So a rule now arrives by a lane**, because the page has
history: the manager cannot append to a tracked page without one, and the commit is what makes a rule auditable (§74). Deleting the old copies is part
of the move and **no commit can carry that deletion** — `harness-docs` reds on the tree that still has one.

**Why a queue:** `one-home` deleted the untracked `STANDARD-CHANGELOG.md` in `briefs/`, so the changelog now exists only on branches
(it is **tracked** at `docs/harness/STANDARD-CHANGELOG.md` at this head, so the premise below expired; `git show land/final:…` is what the
queue believed on 14 Dec). The manager cannot append to a tracked file without a lane, so new rules
land here and the next law-touching lane prepends them. **A rule that is not in the queue is a rule that will be re-derived.**
## 38 · "Not present" is a claim like any other
**LANDED @ 6d503521b**

`age-sweep` reported *"`make life` … NOT PRESENT on this base"*; `git show land/final:Makefile | grep '^life:'` finds it at line 614.
It measured inside its worktree. **Prove absence against `git show <base>:Makefile`** — changelog 23's rule, third sighting.

## 39 · `git branch -d` tests ancestry; supersession is patch identity
**LANDED @ 6d503521b**

It refused **12 of 12** superseded branches ("not fully merged") because their patches are in the head by patch-id, not by ancestry.
**A superseded branch dies in the landing that superseded it**, not in a later sweep with `-d -f`.

## 40 · The "stale" mass is four append-only registries
**PROSE**

`size_budgets.json` 28 conflicts · `STATE.md` 27 · `Makefile` 20 · `scripts/explain_targets.py` 14 → 95 "stale" branches are mostly
**one-line conflicts in shared registries**. A registry every branch edits is a merge tax: generate the rows, don't resolve by hand.

## 41 · A correct refusal can hide a crash
**LANDED @ 6d503521b**

`make selftest` refuses a dirty tree (correct) and **a lane is always dirty**, so its `FileNotFoundError` on a missing `rg` sits behind
that refusal: the page cannot read its own failure. **A refusal must not mask another refusal** — and an instrument that cannot measure
must say `NOT MEASURED`, never a traceback (its own `grade_refusal` says so).

## 42 · `make quick` exists and costs ~10 s
**LANDED @ 9304307f9** — the owner's 15 Dec DELETE assumed the artefact was on no tree; `9304307f9` then added `make quick` and
`scripts/quick.py`, so the rule is true at that commit. This line is a correction of §42's status, not a new claim: the measurements
below are the numbers the body already attributes to the tree it measured.

`make quick` = **6.5 s** on the merged tree with one lake edge (shape 5.6, static 0.1, sizes 0.2, affected 0.4), **7.8–8.1 s**
when stage 4 falls back to the manifest, and **21.9–23.9 s** when the lake's edge really selects tests (345 selected, capped at
40, killed at the stage's own 15 s — measured on the clean tree at `e9517d8a1`) — the soft promise is 60 s and every run lands inside it. It runs tree-shape + changed static +
sizes + **tests the lake's measured edge reaches**, and prints `affected: unknown (<file> — no run executed it)` rather than
guessing; on the merged head that is 188 of 189 changed files, because nothing under `scripts/` or `harness/` can carry an edge.

**Three reds it had to learn to name before it could land** (each measured on `9304307f9`, each with a test that failed first):
the join handed `pytest` a deleted test file (~~scripts/tests/test_who.py~~) and the page printed `ERROR: file or directory
not found`; the static stage printed `make[1]: *** [verify-static] Error 1` and not the `F401` that caused it; and a killed run printed
`RED: affected - ` with nothing after the dash. **Use it before any gate that costs more than a minute** — and note that it does
*not* attribute: a red it names may already be on your base.

## 43 · Code reviews use the same five conditions and a different grid
**PROSE**

`REVIEW.md` covers instruments and pages. **Code** gets its own grid, per changed module: **bound** (every number
names its artefact and command) · **refusal** (malformed input, absent tool, empty result → `NOT MEASURED`/exit 2/named red; a
**traceback is a crash**) · **second reader** · **invoker** · **the revert test** (which test fails if this module is reverted? `none` is a
finding) · **the comment test** (delete the thing and watch the test red — changelog 24). Rate: one code review per **5 merges**, rotated
away from the author; **two reviewers on 1 in 10** so capture–recapture can say what one review missed. **A reviewer who edits is a
co-author** — findings become `reds.jsonl` rows, never a commit.

## 44 · Cheap miners until the visibility loop exists
**PROSE**

Until the event log and the verified-claims log plus lane attribution answer the questions directly (~~`events.jsonl`~~ and
~~`verified.jsonl`~~ **do not exist yet** — struck, because the loop that would write them is what this rule is waiting for), two **study
lanes** stand in: a **code reviewer**
(five merged modules, adversarial) and a **test miner** (10 files × 3 mutants to find tests that survive their own code being broken).
Both are read-only, both leave a **method** a later lane can re-run, and both write rows a real loop can consume. **A miner's finding is a
hypothesis with a command attached, not a verdict.**

## 45 · Capacity: the target was wrong, not the budget — waves, not a ratio
**MERGED into `docs/harness/CAPACITY.md` (owner, 15 Dec) — the ruling and the wave formula live there**
## 46 · A gate must validate its own registry against the tree, and scan the whole tree
**LANDED @ 6d503521b**

`blind-code-review` found `harness/selftest.toml` carrying a **`who`** instrument row naming ~~`scripts/who.py`~~ **and** ~~`make who`~~ —
**neither existed** (and `who` was not in `[[unlanded]]`, where three other absent targets are honestly listed). The struck names are
assertions of absence, so `make law-check` resolves them against the tree and prints the absence it verified rather than calling this rule a
fiction for naming them — and reds one the tree has, which is the only reason the print is worth reading. At the same time
`discover_entry_points` globs **`harness/*/*.py` only**, so the gates that landed that night (`scripts/reviews.py`, `facts.py`, `life.py`) are
**structurally invisible** to it — as is the `quick` gate, which `make law-check` reddened this rule for naming before its file existed and
which landed at `9304307f9` (§42 owns that fact and its path; this rule cannot, because its own tree is `6d503521b`). **Consequence: "selftest: 4 instruments · all green" measured three real instruments and
one phantom, and could not see four of the seven.** A registry row must be validated (target exists, file exists) or moved to `[[unlanded]]`;
the scanner's scope is a **decision** to be recorded, not an accident of a glob. **And the strike that stood here is why a struck name is now
resolved by basename:** a strike written as a bare name printed `ok … asserted absent` for two weeks against the file §42 names, because the
probe compared the exact repo-relative string — forgery (c) of the blind review at `184b510e3`, on the page that defines it.

## 47 · An absent-tool defect is invisible on the machine that has the tool
**LANDED @ 6d503521b**

`rg` sits at `~/.pi/agent/bin/rg` here, so `make selftest`'s canonical invocation **passes** and the `FileNotFoundError` crash only
appears off that PATH. **Any instrument that shells out must be tested with the tool removed** — `PATH=/usr/bin:/bin` — or its refusal
contract is unproven on the machine that wrote it.

## 48 · Shape crashes where syntax refuses
**LANDED @ 6d503521b**

`scripts/reviews.py` refuses malformed JSON (`exit 2` with position) and **crashes on a JSON `null` row** (`AttributeError`, exit 1) — the
same class as `scorecard`'s `null` study. **Every reader must test three inputs: valid, malformed *syntax*, malformed *shape*.** `null`, `[]`
and `{}` are the shape cases; a reader that survives a comma error and dies on `null` has half a contract.

## 49 · §28 was wrong about its own mechanism — the false zero was in the caller
**UNMERGED @ lane/rg-fallback** — the resolver is on that branch, not in the tree at HEAD

`rg` §28 said `--no-messages` produced the false zero. Measured: `--no-messages` still exits **2** on an unreadable file. The false zero came
from the caller's `if returncode == 0 and stdout.strip()` — **exit 2 ("could not read") was read as "no hits"**. Now one resolver
(`harness/core/search.py`, **unmerged** — it is on `lane/rg-fallback`, not in this tree) with three branches — `rg` → `git grep --untracked` → a bounded Python walk — and the rule is **each tool's exit
code means something specific, and that meaning is code, not data**: rg 1 = zero, rg 2 = *unreadable* (fall through), git grep 1 = zero,
a bounded walk that skipped a file = **`NOT MEASURED (a zero would be a guess)`**. Proven three ways: `PATH` without `rg` → `make selftest`
**exit 0, `search: git grep`**; with `rg` → one added line, same page; unreadable file → **`NOT MEASURED`**, never `0`.

**And the general lesson, which cost a changelog entry its credibility:** *a rule written from the symptom can be wrong about the cause.*
When a lane disproves a rule's mechanism, the rule is corrected, not just the code.

## 50 · Mutation says our tests are not too many, they are too weak — and pruning is a decoy
**PROSE**

`miner-tests` ran **10 files × 3 mutants**: **20 of 30 killed**; the 7 survivors probed came back **`DIFFERS`** — real holes.
**Ranked by seconds the prune queue is empty**: the worst file saves **0.63 s**, under three process starts at the measured **~0.27 s**
floor. The cost is not 57 files (47 green-and-fast, 51 s); it is **8 files over 5 s (114 s)**.

**The three findings worth acting on, in order:**
1. **`test_seam_impact.py` — 3 tests, 0 of 3 mutants killed.** It guards nothing measurable; rewrite or retire.
2. **`test_visibility_report_stability.py` — 59 tests, stays green when `_fmt_cell` returns `""`.** The hole is the **assertion shape**
   (*render vs render — both sides move together*), not the call graph. One survivor shape, three files.
3. **8 of 57 `harness/tests` files are red on a clean `land/final`** — they cannot serve as mutation controls, and that is a base-red
   problem before it is a test-quality problem.

**Rule:** prune only when the saved seconds exceed `n × 0.27`; otherwise **strengthen**. A test that survives its own code being broken is
worth 0 s saved and a silent regression shipped.

## 51 · An A/B compose must prove it did not hit the cache — and the key must not hash the worktree
**PROSE**

`no-logos` ran a fake A/B first: `engine_key()` hashes `backend/app/curated` **in the worktree** whichever code `sys.path` loads, so the
"change" run **reused the base run's bundle** (`composes 0, cache_hit True`) and reported "0 pages moved" — which proved nothing. Worse, the
base run had written base output into the **shipped cache under the change's key**; the lane deleted that entry.

**The honest pair** (`j374`): both halves `cache_hit False`, **221 composes each, 76.2 s / 73.3 s**, apps from two paths →
**37 pages, 0 moved, 41 picture primitives identical in box and `src`, no logo drawn.**

**Rules:** (a) a paired compose must print `cache_hit` per side and **abort on a hit**; (b) a private cache per side, or the second run
measures the first; (c) if the corpus never printed the affected item, say so — *a ruling can rename a refusal without moving a page*; (d) a
stale entry in the shared cache is a red, not a nuisance: another lane will read it as someone's paper.

## 52 · A check must not write — and `reds` is 97 % of the battery
**LANDED @ 6d503521b**

`battery-batch` measured the whole eleven-gate battery at **322 s**, of which **`make reds` is 314 s (97 %)** — two suites for a
twelve-row ledger. Every other gate is ≤ 4 s. **`reds` must default to reading the newest junit/ledger and offer `--run` for the full
sweep**, or the battery will keep costing five minutes to produce four numbers.

**And two instruments defeated themselves:** (a) **`facts --check` writes the tracked ledger** (42 insertions/42 deletions) and then refuses
its own next run as a *dirty tree* — *a check with a writer's name*; (b) **`lanes CLAIM` refuses an empty directory**, so a lane must create
its deliverable before claiming where it goes. **Rule: a `--check` never writes. A write needs a verb that says so (`--write`).**

## 53 · Slack is the number to publish, not the budget
**WITHDRAWN (owner, 15 Dec) — see `scripts/check_sizes.py`; re-file when the instrument prints headroom**

`check_sizes` at the head: **`pieces.py` −7 (701/694)**, and **four files at +0** (`blocks`, `breaks`, `common`, `page_plan`) — the next
edit to any of them is a red with no warning. Publish **headroom** (`budget − lines`) beside every size row, and treat `+0` as "split
before you touch".

## 54 · `git diff base...branch` lies about supersession — ask what the *merge* would change
**LANDED @ 6d503521b**

`land-batch-2` measured it: `cover-register` and `deletions` report **357 insertions / 270 deletions** by `base...branch`, and **their merges
change one `.md` each** (7 of 9 and 10 of 13 files byte-identical, patches already on the head). Worse, merging `cover-register` would have
been a **regression**: it deletes the base's `"scripts/report.py": 507` budget row and swaps measured ADR prose (`gaps 399, 37, 461 → 426,
177, 294 px`) for an older draft.

**Rule:** before any merge, `git merge-tree --write-tree <base> <branch> | head -1` then `git diff --numstat <base> <tree>`. A branch whose
merge changes only a `.md` (or only `STATE.md`) is a **content-empty** branch: an owner decision to delete, never a merge.

## 55 · `check_sizes --changed` measures your *claim*, not the merge base
**PROSE**

Without a claim it scopes to the merge base, so **your growth and the base's are indistinguishable** — which is how `selftest-env`'s red looked
inherited and `no-logos-wip`'s 97 → 110 looked like noise. Claim the paths before measuring sizes, or read the number as unattributed.

## 56 · A test that reads the ambient environment is not a test — it is a coin
**PROSE**

`test-strength` censused the **8 red `harness/tests` files** and found **6 are environment, not tree**: `observe` spawns an ambient `python3`
that lacks `duckdb` (`lake ingest skipped … No module named 'duckdb'`, exit 2), and **two `test_selftest` rows are PATH-dependent inside one
pytest process** — green alone, red in the full run, because `selftest.py:355` invoked `["rg", …]` with no `shutil.which` (`rg` exists here
only as a shim at `~/.pi/agent/bin/rg`). The other two are **tree reds owned by other landers** (raw `subprocess.run` in
`scripts/{facts,upkeep}.py` + two test files; `harness/bin/claims.py` has an entry point and no `[[instrument]]` row).

**Rules:** (a) a spawned interpreter must be given what it needs or refused — `NOT MEASURED (spawned python lacks duckdb)` beats a red;
(b) an external binary is resolved **once, in-process** (`shutil.which`), never re-looked-up per call and never assumed on `PATH`;
(c) an ordering-dependent red is a fixture defect: a test that passes alone and fails in the suite has state it did not declare.

## 57 · A loop must classify by the page's verdict line, not the process exit code
**LANDED @ 6d503521b**

`make ops`'s halt proof **did not halt**: it broke `explain` and the loop ran the whole night. Cause: **`selftest` exits 2 ("cannot vouch: dirty
tree") on a run that had already printed `3 red(s)`** — so classification by exit code alone makes the hard stop unfireable. Same for `reds`
and `scorecard`: exit 2 means *"could not vouch"*, not *"red"* and not *"green"*.

**Rule:** a supervisor reads **(page line, exit code)** as a pair — `red` + any exit → halt; `NOT MEASURED` → record, continue; `green` + 2 →
the tree is dirty, fix the order. Anything that classifies by exit code alone will mistake a refusal for a failure or a pass.

**Enforced by** `scripts/ops_types.py` (`step_line`, `words_state`, `status_of`) with its own verdict tests, and the rule holds for
**every** step, not only for `quick` — the first fix knew one line shape (`quick: exit N — …`) and left the other eight on `tail(4)[:300]` plus
the code. Measured on the real lines each producer prints, read with `code=2`: **14 of 15 read `NOT MEASURED`** (only `quick: exit 1` was
understood), including
`claims: exit 0 — register sound` and every `scorecard`/`report --check` drift (their pages print no verdict line of their own, so the recipe's
`NAME: exit N — <legend>` is the only carrier of the child's code). A step's line is keyed by the step's own name, and a step that prints
**no** line at all crashed: `broken`, which halts (§41). Measured end to end with a module-level raise in `scripts/reds.py` and a real
`make reds`: before, `reds` read `NOT MEASURED` and `claims` ran behind a ledger that never opened (exit 2); after, `reds` is `broken`,
`claims` never runs, exit 1.

**One step may print several lines, and the page still gets one answer** (enforced at `lane/verdict-holes`, unmerged). A recipe echoes
`NAME: exit $$rc — <legend>` after the page, so a line that *names a state* outranks a legend, which never competes; of several verdict
lines the worst decides — `broken` > `red` > `NOT MEASURED` > `ok` — and the detail says `· 2 verdict lines, worst taken`, because a page
that contradicts itself cannot be believed and `ok` is the one answer that cannot be argued. And a page that says `ok` beside a non-zero
process keeps the state and prints `· but the process exited N`: the third clause above, prose until then.

## 58 · Order: gates that refuse a dirty tree run *before* the steps that dirty it
**PROSE**

`reds` and `scorecard` refuse a dirty tree, and `report`/`life`/`scorecard` regeneration **dirties** it — so a loop that regenerates first gets
`NOT MEASURED` for the two gates that matter most. **Run the dirty-refusing gates first, then the writers, then the checks.** And a five-minute
command (`make reds` at 301 s) never belongs in a loop without a cap; a timeout is `NOT MEASURED`, never red.

## 59 · No single command over 300 s, and a full-suite proof is never the proof
**PROSE**

`selftest-truth` committed its fix (`6bfd64cd2` — *"the registry is checked against the tree, and the scan …"*) and was then **killed by the
watchdog after 45 m 18 s in one `bash` call**. That is the second 45-minute death tonight on a long test run. The rule already existed in
prose; make it mechanical:

- **every** `pytest` invocation runs under a cap (`perl -e 'alarm shift; exec @ARGV' 300 …` or `timeout 300`) — **not** `exec @ARGV` without the `shift`: §66, which this rule
was itself the source of, and one that needs longer is
  **split by file**, not waited on;
- **a full `harness/tests` run is never a lane's proof** — name the files the change owns; the suite is a supervisor's job with its own cap
  (`status_of` in `scripts/ops_types.py` keeps a killed child `NOT MEASURED`, never red: the cap is the loop's own decision and says nothing about the tree);
- a lane that finds itself waiting > 5 min on one command **stops it, records why, and reports** — *the clock is part of the contract*.

## 60 · Direct `pytest` bypasses the capacity guard — and a dead lane's children keep running
**LANDED @ f55025664** — the clamp and `make reap` are on the tree since this commit (`land/protect` was the branch that carried them)

Two mechanisms explain a machine that dies while CPU/RAM look "fine" at a glance:
1. **`-n auto` × lanes**: the per-run clamp (`max_njobs`, weights) lives in `scripts/memguard.sh`; a lane that types `uv run pytest` **directly**
   gets `-n auto` = one worker per core, per lane. Nine lanes × 18 workers is a machine-wide fork bomb that no single `ps` view shows.
2. **Orphans outlive their lane**: background jobs were observed **still running after the agent that started it ended** (`j362`, `j383` ran
   past their lane), and a killed agent leaves its `pytest` tree reparented to `launchd`. Repeated freezes × relaunches therefore **accumulate**
   orphaned test trees.

**Fixes, in order:** (a) a `conftest.py` hook clamps xdist workers from the **capacity profile** (`laptop-shared` → 2) so a direct `pytest` cannot
exceed the rung; (b) `make reap` finds processes whose parent is gone or whose owning lane has no live claim and kills them **with a receipt**;
(c) `make ops` runs `reap` first and reports what it killed; (d) receipts gain `workers` and `children_peak`, so the next capacity table prices
the fleet's real width.

**What `cap-children` built (merged here from §62, 15 Dec).** The mechanism landed at `f55025664`:
a `pytest` hook clamps xdist **by profile** (`ci` 18 · `laptop-shared` **2** · `laptop-solo` 4), hooking `pytest_xdist_auto_num_workers` **and** a
`pytest_configure` backstop so an explicit `-n 18` is clamped too (`xdist workers clamped 18 -> 2 by profile laptop-shared`), and `make reap`
ends test trees whose **parent is gone** (`ppid 1`), keeping any process under a **live claim** (`1 process(es) under a live claim, kept`), with
`--execute` required and a receipt line. Receipts there carry `workers`, `njobs`, `children_peak`, and `capacity-report` prints `kids p95` with a
footnote that a row predating the field **measured no width** — `0` would read as a run that held nothing. **§62 stated all of this as
accomplished; it was a plan.** It is at HEAD since `f55025664`, so this rule is `LANDED @ f55025664` and §62 is merged into it.

**The design rule this earns:** a guard must clamp at the point of *creation* (the hook), not at the point of *launch* (the wrapper), because a
lane can always bypass a wrapper and never knows it did.

## 61 · `static_delta --only pyrefly` is not reproducible in a worktree — do not use it as a lane's gate
**LANDED @ 6d503521b**

`cap-children` measured two worktrees of **one clone** disagreeing about **byte-identical** files: `--only pyrefly` printed **5 introduced**
in one and **PASS (0 introduced, 14 fixed)** in a detached worktree of the same base, while `pyrefly check` on the named files said **0 errors**
in both. Until that is fixed, a lane's answer is **`--only format --only ruff`**, and a pyrefly delta must be reproduced in a **detached
worktree at the base** before it is called anyone's.

## 62 · The fleet's width is now guarded at the source
**MERGED into §60 (owner, 15 Dec)** — §60 states the diagnosis *and* what is still unlanded — its diagnosis, the two mechanisms and the design rule now live in §60, which states what is
**unlanded** instead of what is accomplished. The body was removed rather than kept: it asserted a landed
state §60 must not assert, and a merged stub that still reads as fact is the failure §63 exists to stop.
(Withdrawn rules keep their body — content retired is a record; content moved is a pointer.)
## 63 · A rule about code carries the sha where it is TRUE — or it is not yet a rule
**LANDED @ da600705a**

`rev-code` checked §62 (*"the fleet's width is now guarded at the source"*) against `771f3ffac`: the `reap` and `capacity_profile` scripts and
the `quick` stage **did not exist there** — they arrived on `fcf6fdd28` / `f55025664` / `c8d2b572c`, now all ancestors of HEAD, and at the time
no remote carried them. So the law asserted a landed state the tree did not have, which is the exact failure a versioned rule exists to
prevent. The first repair (striking the three names) was itself false once they landed: a struck name asserts an **absence**, and this gate
now reds one the tree has — which is how the sixteen names above were audited instead of printed.

**Rule:** every entry in this queue states **`LANDED @ <sha>`** or **`UNMERGED @ <branch>`**, and a rule whose code is unmerged says so in its first
line. **Enforced since 15 Dec** by `make law-check` (`scripts/law_check.py`): the header must be the rule's first line, a `LANDED @ <sha>` must be an
ancestor of HEAD **whose own tree carries every path the rule names** (`git cat-file -e <sha>:<path>`; the red reads `NOT PRESENT AT <sha>: <path>`), and every path and `make` target the rule names must exist — at HEAD, or on the branch the rule declares. A reader must be able to tell what is true *now* from what is true *on a branch* — the same distinction `life` makes between
`covered_by_gate` and `covered_by_lake`.

## 64 · Six defects the code review found, with owners
**PROSE**

1. **`facts --check` tracebacks** on `null`/`[]`/`{}` and on syntax, **exit 1** — the same code as "a fact is stale"; its 10 tests never call `check()`.
2. **`life_sources.read_claims` passes a `null` into `cover()`** while `read_events` guards the same shape 250 lines away.
3. **An absent `git` is a `FileNotFoundError`** out of `proc.run`, which catches only timeouts.
4. **`make ops ARGS=--check` writes the page** — a check with a writer's name (§52, second sighting).
5. **`ops`' plan puts `reds` after three writers** — §58 inverted, so its `reds` row is **structurally NOT MEASURED**.
6. **A malformed `max_njobs` silently disables the clamp** — 18 workers, no line. A bad config must refuse, not widen.

## 65 · Instrument the harness *and* the process that runs it — pi's heap is a dependency
**WITHDRAWN (owner, 15 Dec) — see `docs/harness/TOOLBELT.md`; the machine setup is not a rule about the tree**

Four freezes, two causes, and only one of them was ours. The fourth was **pi itself**: `pi --resume` died with **V8 `JavaScript heap out of
memory`** inside a TLS stream callback (`TLSWrap::ClearOut` → `StreamBase::CallJSOnreadMethod` → `CallApiCallback`), **1329 heap entries**, on a
**48 GB** machine with **`NODE_OPTIONS` unset** — i.e. a **4.2 GB** old-space cap.

**Applied (2026-12-15, `~/.zshenv` + `~/.zshrc`):**
```sh
export NODE_OPTIONS="--max-old-space-size=8192"     # 4 192 MB → 8 288 MB, verified
export CTX_REPLACE_TRIGGER_BYTES=8000               # truncate big tool payloads earlier
```

**Process rules, same lesson as `-n auto`:** (a) **≤ 4 concurrent lanes** — nine subagent streams in one Node process is the substrate the
crash needs; (b) **every tool output bounded** (`| tail -30`, `-n` limits, no full `git log`, no `ps -Ao` dump) — the payload lands in memory
*and* in the session jsonl; (c) **rotate the session every ~2 h** with ~~`STATE-OF-PLAY.md`~~ as the relay — a 12 k-turn session is a monotonic
baseline; (d) **a restart is required for `NODE_OPTIONS` to take effect** — the running process keeps its old cap.

**The rule:** a guard must instrument the thing that kills it. We instrumented tests and found `-n auto`; we instrumented the editor and found
the editor; **nobody instrumented the process that runs the harness** — and it was the one that froze the machine.

## 66 · **The cap idiom in §59 was a no-op — my instruction, silently doing nothing**
**PROSE**

`land-protect2` caught it: `perl -e 'alarm 300; exec @ARGV' 300 <cmd>` **runs nothing**. `@ARGV` begins at the literal `"300"`, so
`exec @ARGV` tries to exec a program named `300`, fails, and **perl exits 0 with no output**. It "proved" the xdist clamp three times
against **0-byte logs** before `wc -l` caught it.

**Correct spelling:** `perl -e 'alarm shift; exec @ARGV' 300 <cmd>` — or simply `timeout 300 <cmd>` where it exists.
**And the rule that generalises:** *a capped command's receipt must be non-empty output.* A cap that swallows the command is worse than
no cap, because it produces a green with nothing behind it — the same class as `rg` absent returning a false zero (§28/§49).

**Blast radius:** every brief that prescribed the broken spelling since §59 was written. A lane that used it and reported numbers has
`UNVERIFIED (cap idiom)` on those numbers until re-run.

## 67 · Every published figure was re-derived, and the corrections all went one way: **worse**
**PROSE**

`rev-data-2` re-ran the instruments on `land/reviews @ 6d503521b` and every stale number was stale in the *better-looking* direction:

| published | true at the head |
|---|---|
change-failure **1/15 = 7 % (unknown 3)** | **1/40 = 2 %** (gate 6 · lake 34 · **unknown 0**) |
lead time **excluded 36** | **excluded 49** (no claim 34 · no green 15) |
**56** unattributed merges | **57 of 124** |
`value` 16 lands (7/4/5) | **~~`make value`~~ and ~~`evidence/value.jsonl`~~ do not exist** — ~~`value.py`~~ is a `wip` on `lane/value-ledger`, no remote |
`children_peak` / `kids p95` | **0 code hits** — §62's claim again, at the head |

**Two instruments print a perfect score for no data with exit 0** — `make reviews --check` on an empty ledger says `0 problem(s)`, and
`make claims --score` on an empty register says `Brier 0.0000 (0 = perfect)`. **An empty input must refuse**, like every other absent source.

**And the cut can prove the wrong thing:** `make life` printed the **same `sha256` (44 799 B)** with `1/40 · unknown 0` and then
`1/47 · unknown 7`, one `--no-append` apart — it derives fresh and **cuts the appended cache file it never read** (`life.py:409`).
**A cut proves the bytes, not the number.** Print the cut of the file the number came from, or do not print a cut.

**Refusal is stderr-only in `life`** (0-byte stdout, `make` masks it as 2) — so a lane that greps stdout for `NOT MEASURED` sees nothing and
assumes the command never ran. **Refusals go to stdout AND stderr, with a non-zero exit** (§48's sibling).

## 68 · The trial's own instrument decayed — the `## LOG` block reached **0 of 10** logs
**LANDED @ 0e903a5c1**
`trial-score` scored the treatment arm honestly and the strict rung was **empty**: `grep -c '## LOG' evidence/worklogs/lanes/*.md` → **0 in all ten**,
and `grep -n 'next  make'` → **0 hits**. Two causes, both ours:
1. **Recent briefs stopped asking for `## LOG`** once the post-reload template changed; the work log's own shape (WORKLOG.md) still lists it.
2. **`make evidence` writes a sidecar**, so a lane can satisfy "evidence" without a LOG block and never notice the rung it starves.
And the timestamps that survive are `"t": null` — including this lane's own — because the sidecar is opened *after* the first probe.

**Rules:** (a) a lane's **first** command opens the log (`make lane-start LANE=<x>` → the sidecar path + a `## LOG` header), so stamps are
observed, never remembered; (b) a work log without `## LOG` is **red** (worklog-lint), not merely thin; (c) the trial's strict rung reads the
LOG only — `prose` is a separate, labelled column, never merged.

## 69 · A generated page is merge-hostile — re-derive it at your head, never take the branch's copy
**PROSE**
`land-final` measured it: `lane/reds-close` *fixes* staleness by re-rendering the generated page (`harness/report/report.md` — generated, and tracked since 14 Dec) and `docs/concepts.md` — and on a
newer base those renders are stale **by construction**. Taking them as content turned `reds`' own `STILL RED` line from **1 → 2** on the merged
head while the branch reported `1 → 0`. The page's truth is the tree it was rendered on, so **the landing lane runs the generator** (`make report`,
`concepts.py --write`) and keeps only the *data* the branch brought (ledger rows, code, docs). Two independent instruments then agree: `make lanes`
printed `2525 concept(s) indexed` and the regenerated page said `1160 shared concepts from 2525`.

## 70 · A cap hides a missing executable — the receipt must contain the command's own rc
**PROSE**
Second sighting of the cap class (after §66's `exec @ARGV`): `perl -e 'alarm shift; exec @ARGV' 20 <absent-binary>` exits **0 with no output**, so
a missing tool looks like a clean run; and `ruff check .` under a stripped PATH returned **rc 0 with a 0-byte log** while `ruff` was absent.
**Rule: `command -v <tool>` first, echo the child's own rc inside the cap, and `wc -c` the log.** A receipt that cannot show its rc is not a receipt.

## 71 · Harness tooling in a gitignored directory is unreviewable **and** unmeasured — give it a tracked home
**LANDED @ 0e903a5c1**
`log-instrument` surfaced it: `git ls-files ~~harness-local/agent-workflow/tools/~~` → **0**, so its lint and **33 tests cannot be committed** — the
red is live for every lane and **nobody can review it**, and `check_sizes` never measured it (`worklog_lint.py` was **718 lines** against a 700
ceiling, caught by hand). The same is true of the lane-start writer and the §10 baseline.

**Rule:** harness-tier tooling lives in a **tracked** directory that the repo's own gates measure — `harness/devx/` — not in `scripts/` (which
`PLACEMENT.md` reserves for product-facing work) and not in gitignored `harness-local/`. Tracked means reviewable, sized, and lintable; harness
tier means it is never imported by a product gate.

## 72 · The trial's own grep is foolable — use the lint, not `grep -c '## LOG'`
**LANDED @ 0e903a5c1**
A work log that *discusses* the `## LOG` block scores **4** under `grep -c '## LOG'`, because prose lines count. **The rung reads the lint**
(`worklog_lint.py`, which requires the heading alone on its line and a fenced block beneath), never a grep over prose.

## 73 · Every lane worktree carries **32 GB** of `harness-local/` — the include is too wide
**PROSE**
`claim-arm-fix` measured it: `git coworktree add` into a **2-file lane** copied **32 GB** of `harness-local/`. APFS makes the disk cheap, but the
copy is not free: it is metadata, mtime, and — worse — **a private snapshot** that every lane then reads and edits, which is exactly the
invisibility class (§33/§71) we keep paying for.

**Rule:** `.worktreeinclude` carries **`briefs/`, `recon/`, the workflow `*.md` and the tools** — never `evidence/` (per-lane, write-to-clone by
absolute path) and never the archives. A lane writes evidence to the **clone** through `make evidence REL=…` (the resolver that already exists),
and a worktree that needs the lake points `VISIBILITY_HOME` at the clone's runs dir.

**And the second-order finding:** §68's rule (a) prescribed `make lane-start` **before the target existed** — a rule naming an absent target, the
class `law-check` exists to catch. It was caught by the lane that needed it, which is the gate working one step late.

## 74 · The enforced set is the decision — a rule over a gitignored corpus has no reproducible number
**PROSE**
`devx-home` measured the class: `worklog_lint.main()` found its trees by **depth arithmetic valid only at
`<agent-workflow>/tools/`** and enforced the **gitignored** corpus, so the same commit said `enforced: 20 log(s), 19 red` in a worktree and
*"measured nothing"*, exit 2, in a clean checkout. **Reproducibility was an enforced-set problem, not packaging.**

**Rule:** a rule enforces what **git tracks** (`git ls-files`); the private corpus is **counted report-only**, and an absent corpus is a printed
state, not an exit code. Pinned exceptions are **dated blocks** in a file (a list is auditable later; an mtime is not). And when a rule's
home moves from `harness-local/` to a tracked path, the **old copy is a second home** — deleting it is part of the move, and because
`harness-local/` is gitignored, **no commit can carry that deletion** (the manager did it by hand tonight).

## 75 · Refusals are enumerative — the next malformation re-opens the class
**PROSE**
`rev2-reds` confirmed the three fixes hold (revert tests: 5 and 2 failures) **and found eight one shape past them**:
`facts --check` **tracebacks on a non-UTF-8 ledger with exit 1** — the code that means *"a fact is stale"*; `life.read_claims` with an absent `git`
falls back to `holder = Path()` and **globs the CWD**, ingesting `openapi.json` as three claims — a **silent lie**; `ops --check` refuses the page
but **not the plan's step writers** (witness 12 B); `make capacity-report` exits **0** on the same bad rung the clamp refuses; `ops`' own
`writes="evidence/reds.jsonl"` annotation is **false** (`reds.py` has 0 `write_text`); and the `facts` guard lives in **1 of 4 readers**.

**Rule:** a refusal must be written as **shape × reader**, not as a list of examples — every reader of a ledger gets the guard, and the malformation
set includes **bytes that cannot be decoded** and **a tool that cannot run**, not only JSON shapes.

## 76 · `PATH=/nonexistent` is the sharpest probe we have, and nothing in the tree exercises it
**PROSE**
One probe, four calls: **one correct refusal and three silent lies** (a CWD glob, a false annotation, an exit-0 on a bad rung). **Make it an
instrument**: one target, `probe-absent`, taking `PATH=/nonexistent`, that runs the readers claiming to refuse and reds any that answers
without naming the absence. **Nothing builds it yet** — that gap is what this rule is about, and `make law-check` cannot check a target that
nobody built.

## 77 · `PROSE` is a self-certification — make it require a check id
**UNMERGED @ lane/law-check-ids** — no branch carries the parser yet, so the `PROSE` word still certifies itself
`rev2-law` measured the coverage: **6 of 37 rules are backed by a test or a gate (16 %)**; 14 true · 7 stale · 3 unmerged · **9 `PROSE`** · 4 terminal.
Worse, a lane satisfies `law-check` by writing the **word**: 9 of 37 rules and 8 changelog entries pass by self-declaration, and `9 dated` entries
excuse themselves with a date that **audits nothing** (the live changelog still says the explain-targets script is 535/537; `git show HEAD:… | wc -l` → **336**).

**Rule:** `PROSE` and `dated` must carry `check: <id>` — a make target or a test id; the gate reds when that id is absent from the tree. A rule nobody can
run is a sentence, and a sentence should not be able to certify itself.

## 78 · Two instruments read cleaner than the tree because they count decisions, not distance
**PROSE**
- `reds` prints **13 open · 25 accepted · 11 fixed** — *rows*, not the distance behind them.
- `facts --check` says **3 of 42 broken** — true, and **understated**: the same drift is **+8 Makefile targets, +89 test functions, +3 283 B**, one-directional, because the tree grew and no count was re-run.

**Rule:** a ledger row states the **distance** it hides (`stale by +8 targets / +89 tests / +3 283 B`) and a count row states the **age** of the number
it checks. A row count is a decision count; it is not a health measure.

## 79 · `UNMERGED` is one-directional — it forgives absence and never reds an under-claim
**PROSE**
§60 read `UNMERGED @ land/protect` while the clamp is at `conftest.py:152`, `capacity_profile.py`, `scripts/reap.py` and 8 tests were **on the
head** — an **under-claim**, which `law-check` passed because the escape only removed a red; since 16 Dec it reds an `UNMERGED` whose every
path is already at HEAD, and §60 is `LANDED @ f55025664`. And §48 reads `LANDED` while
`reviews.read(null)` still raises `AttributeError` — **a LANDED sha on a defect-report rule makes a live defect read as fixed.**

**Rule:** the status check runs **both ways** — `UNMERGED` reds when the named code is on the head, and `LANDED @ sha` reds when the rule's own
`check:` still fails. One more: `law-check` had **1 false positive in 12** (`rstrip("/.")` turns `report.{md,html}` into `report`), and it returns
**2** for a failing recipe, so rc-only classification reads “dirty tree” when the page said 12 defects (§57, third sighting).

## 80 · A "fixed" line names the artefact that enforces it — or says PROSE
**PROSE**
`rev2-process` audited the handoff's own nine fixes: **1 mechanical · 3 partial · 5 prose**, and **`MANAGER.md` taught the broken cap form**
(`'alarm 30; exec @ARGV' 30 git …` — perl execs a program named `30`) until `c3e23295a` replaced it with the spelling that runs, one this lane
measured (`command -v timeout` → rc 1, so the `perl` form is the only cap). The handoff claimed nine fixes; the tree had one.

**Rules:** (a) every "fixed"/"mechanical" claim names the **artefact** (`file:line`, a test id, a config) or is labelled **PROSE**; (b) **no page
may teach a command that does not run** — `MANAGER.md`'s example was the first of them, because it is the only page lanes are routed to, and it
now spells `perl -e 'alarm shift; exec @ARGV or die "cannot exec: $!\n"' <n> <cmd>`; (c) a fix whose
*invoker is a habit* (`make reap` at loop start) is not enforced by its test — the habit needs a caller, not a test.

## 81 · A cap must print its number at the altitude a lane reads — and a rule word must discriminate
**LANDED @ 972098f6d** — the renderer that prints `partial k/n`, `NOT MEASURED` and the sort's own word, and its test file
`scripts/tests/test_quick_row.py`, are in the tree at HEAD since that merge; the rule was written on `lane/quick-fixes` and landed with it
`rev2-quick` found the selector's sample row reading `affected 15.0 s of 15 s` **green** while the stage had killed its child and taken 40 of 346
nodes; the reader had no way to tell a full run from a capped one, or a cap cut by *count* from one cut by the *clock*. Two more sightings in the
same row: the state ladder printed `green` for a stage carrying `unmeasurable`, and a stage that ran **nothing** still counted a red against a tree
with no defect — a red that teaches a lane to skip the gate.

**Rules:** (a) every cap prints **`partial k/n`** (or `full n/n`) on the row a lane reads, and the *reason* when the cut is the clock — `partial 40/346`
and `partial 12/40 (time)` are different facts and must be distinguishable; (b) a sample that cannot fit is **`NOT MEASURED`**, never red, and its
cost is named; (c) the state ladder is **`RED` → `NOT MEASURED` → `skipped` → `green`**, and a stage that stopped measuring never paints green;
(d) an ordering claim names its rule **and the rule's word must discriminate** — `recent-red` only when a key actually reordered the sample,
`alphabetical` otherwise — because a stronger word for a weaker sort is the same lie one level up.

**Check, at HEAD:** `scripts/tests/test_quick_row.py::test_the_affected_row_says_how_much_of_the_selection_it_ran` and
`::test_the_sample_is_ordered_recent_red_then_owning_file_then_alphabetical`; the renderer's ladder (`unmeasurable` outranks `skipped`) and its
word (`ordered: recent-red` only when a key reordered the sample). **History, kept as history and scoped to the head it measured:** on
`lane/quick-fixes` the renderer had not yet been written, `grep -c 'partial\|recent-red' scripts/quick.py` → **0** on that head, and the rule
was `UNMERGED` under §63's escape. The merge at `972098f6d` brought the file, the same grep on this tree → **12**, and the status line says
`LANDED @ 972098f6d` because the tree now carries what the rule claims. The command is named so the next reader re-runs it rather than
believing this paragraph: `git cat-file -e HEAD:scripts/quick.py` and
`git show HEAD:scripts/quick.py | grep -c 'partial\|recent-red'`.

## 82 · A retired instrument leaves a struck name, not silence

**LANDED @ ad3bfc320**

The owner, having watched it work, retired the art director's morning loop: ~~`scripts/nightly_export.py`~~ and ~~`scripts/morning_review/`~~ — 13
files, 3 238 lines, judged good code and **unreachable**: no `make` target, no CI step and no page named it at `land/final5`. `make engine-ab`, the
engine-iteration A/B that ran beside it, was **not** retired, and the same tree proves it: the rig keeps its `[[registered]]` row in
`harness/selftest.toml` and its `scripts/tests/test_engine_ab.py` suite there, and its index re-printed with every page shot. The rig moved from the flat
scripts root into the probes role group in `ad3bfc320`, after this pin; the registered row moved with it. The two absences above are struck, so `make law-check` resolves them like the
paths they name: a checkout that grows back either one reds here, and the print is the point — a reader who remembers the 05:30 review finds out
that it was retired and why, instead of finding nothing (the `who` lesson, §46). **Half a removal is the default failure of this kind of edit:** the
files gone and their `size_budgets.json` rows, `stack_rules.json` rows, `GRANDFATHERED` entries and `evidence/tier/table.tsv` rows left behind is a
green tree describing a script nobody can run. So the check is a command a lane re-runs rather than a paragraph it believes:
`git grep -n 'nightly_export\|morning_review'` returns records only — this page, two ADRs, the review ledger and the tier table's struck row. The retirement itself landed at `9c0ab736f`; the engine-iteration rig moved into the probes folder at `ad3bfc320`, and the pin above follows the path the gate resolves in this tree.
