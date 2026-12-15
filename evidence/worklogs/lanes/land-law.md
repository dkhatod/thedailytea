# land-law — the guard lands on the unified head, and the union reds come out of hiding

**Where this lane started.** `git coworktree add /tmp/wt-llaw -b land/ready fcae54886` from
`/Users/dkat/Documents/cs/tea-pgstack`, so the branch starts *at* `origin/land/unified` (verified:
`git rev-parse origin/land/unified` → `fcae54886863acdfc483cb620701cf3167764c61`) and the merge is
the branch's first act. The lane is `lane/law-gate @ 8dba4c0ae`, merge-base `6d503521b`. Every
command below ran under `perl -e 'alarm shift; exec @ARGV' <cap> …` (§59 as corrected by §66 — the
`… 300 <cmd>` spelling runs nothing) and every receipt is `wc -c`-checked.

**What the lane carries.** `scripts/law_check.py` (626 lines), its 18 tests, the `make law-check`
target, the catalogue entry in `scripts/explain_gate_audit.py`, and the queue's status headers plus
the struck names in the queue and the changelog. The gate is §63 given teeth: a rule's first line
says `LANDED @ <sha>` / `UNMERGED @ <branch>` / `PROSE`, every path and `make` target it names
exists at HEAD or on the branch it declares, a `LANDED` sha is an ancestor, and a struck name is
printed as an assertion of absence rather than read as a fiction.

## 1. Pre-flight (§54): what the merge would change, measured before merging

`git merge-tree --write-tree --name-only fcae54886 8dba4c0ae` → tree `1fe11b2a5`, **exit 0, zero
conflict lines**. Then the question §54 actually asks — not "does it apply" but "what does it
change":

```
19      0       Makefile                             (the law-check target + its legend)
20      0       docs/harness/CAPACITY.md
4       2       docs/harness/STANDARD-CHANGELOG.md
126     0       evidence/worklogs/lanes/law-gate.md
42      1       scripts/explain_gate_audit.py
626     0       scripts/law_check.py
416     0       scripts/tests/test_law_check.py
```

Seven files, **+1 253 / −3, zero file deleted**, so nothing on the head is removed and this is not a
§54 *content-empty* branch. The merge commit then reported *7 files changed, 1 253 insertions(+),
3 deletions(-)* — the prediction and the result are the same numbers, which is the only thing that
makes a pre-flight worth running.

**Which side is the queue on? Neither — and that is the answer.** `harness-local/` is gitignored
(`.gitignore:12`), `git ls-files` does not know `harness-local/agent-workflow/LAW-QUEUE.md`, and
`git check-ignore -v` names the rule. So the queue is a **copy per worktree**, carried by
`.worktreeinclude` (`harness-local/agent-workflow`), and the copy the gate reads is
`ROOT/LAW_PAGE` where `ROOT = Path(__file__).resolve().parents[1]` — **the worktree the command runs
in**, never the branch. Measured: the queue in `lane/law-gate`'s worktree, in this one and in the
main checkout is the same file — 356 lines, 28 764 B, `cmp` silent, sha
`c655851196597ba5c287dcbc53aba74e133835591be0ccf7a2b912e9685f4976`. So "on both sides" for the
queue means *the same bytes in every worktree*, which is why the merge had nothing to resolve.

The changelog **is** tracked and on both sides, and is the one file that could collide:
4 inserted / 2 deleted, and those two hunks are exactly the lane's struck names
(~~`harness-local/agent-workflow/briefs/`~~, ~~`make gate`~~). The base's entries 32–37 are intact
in the merged tree (`git diff fcae54886 1fe11b2a5 -- docs/harness/STANDARD-CHANGELOG.md` shows
nothing but those two hunks), so `ort` merged it additively and no resolution was needed.

Merge: `--no-ff`, `82a9e561e`, clean, committed inside the lane's first ten minutes.

## 2. The union red — and, in the same merge, a red the lane shipped itself

`make law-check` was green on the first run (`2 211 B`, exit 0), so the *gate* was fine. The reds
were in what the gate is a member of. Both found on the merged tree, and each for a different
reason:

**(a) The union-only red.** `make selftest ARGS=--allow-dirty` → exit 1,
`UNREGISTERED (new): scripts/law_check.py (entry point found, no manifest row)`. Neither parent
could see it, and both are green on that same command:

| head | `make selftest ARGS=--allow-dirty` | bytes |
|---|---|---|
| `origin/land/unified @ fcae54886` | `7 instruments · … · 32 registered, not judged` · **exit 0** | 2 453 |
| `lane/law-gate @ 8dba4c0ae` | `selftest: exit 0 — all green` | 982 |
| the merge `82a9e561e` | `UNREGISTERED (new): scripts/law_check.py` · **exit 1** | 2 561 |

The script arrives with the lane; the widened scan that demands a row for every entry point under
`scripts/` arrives with the base (it came in with the protect merge, `545a8a8eb`'s neighbourhood —
§46's rule). Fixed **additively**, the shape `merge-heads` established for `scripts/reap.py`: one
`[[registered]]` row, alphabetically between `lanes.py` and `mutation_probe.py`, `fa58e72d2`.
Registered rather than judged because `test_law_check.py` already holds its refusals (a planted
path, a sha that is not an ancestor, a dirty tree, an absent page) — a second `valid`/`invalid` pair
here would be a second opinion about one contract, and each probe costs a subprocess plus a git read
of every branch a rule declares. Nothing raised, nothing widened. After: **33 registered, not
judged**, `UNREGISTERED` absent, exit 0, `2 453 B`.

**(b) The red the lane shipped, which the merge merely carried.** `pytest
harness/tests/test_primitive_duplication.py` → `1 failed, 1 passed`, **1 716 B**, and the *same*
1 716 B on `lane/law-gate @ 8dba4c0ae`:

> `a raw subprocess.run under scripts/ (added: ['scripts/law_check.py',
> 'scripts/tests/test_law_check.py'], grown: {})`

The base is green on it (no `law_check.py` to add), so this is **not** the union's defect: the lane
measured its own file list and never ran the tree-shape test the base already had (§50's class,
"8 of 57 files are red and cannot serve as mutation controls" — here it is a red the lane could not
see). The allowlist behind it may only shrink (`test_the_allowlist_may_only_shrink` pins 19 files /
38 sites), so the answer is the primitive the assertion names and not an entry: `Repo.git()` is now
`proc.run([...], cwd=, timeout=60)` and the test's fixture `git()` the same, `.returncode` → `.code`,
`71424c0e4`. The failures went the right way on the same input — `2 passed` on the tree-shape file,
`18 passed` on `test_law_check.py`, whole-tree `ruff check .` green — and one behaviour is now
better than a crash: an absent `git` used to be a `FileNotFoundError` out of `subprocess.run`
(§64's third defect); `proc.run` answers `MISSING` 127 and every rule read against it comes back
red, so the gate fails closed rather than green on a tool the host does not have.

## 3. The five proofs, on the merged tree

All at the final revision `71424c0e4` unless marked, tree clean (`git status --porcelain` empty —
which matters, because the gate's exit 2 is *dirty tree*, and a tamper in a tracked file would have
proved the wrong code path. Every tamper below edits the **queue**, which is untracked, so the tree
stays clean and the gate is judged on the law, not on me).

| # | proof | receipt | bytes |
|---|---|---|---|
| 1 | `make law-check` | `39 rule(s) · 11 LANDED · 2 UNMERGED · 12 PROSE · 9 dated · 5 withdrawn/merged · 31 path(s) · 18 target(s) · 13 struck · 0 red(s) · record: 2 dated page(s) not audited` · **exit 0** · `law-check: exit 0 - every rule says where it is true, and its artefacts exist` | 2 211 |
| 2 | a planted fake path — *the gate reads* `scripts/law_gate_phantom.py`, appended to §67 | `RED …:336 §67 path scripts/law_gate_phantom.py is absent from the tree at HEAD` · **1 red(s)** · direct **exit 1**, `make` **exit 2** (make masks its child) | 1 864 |
| 3 | `LANDED @ 6d503521b` → `LANDED @ deadbeef0` in §38 | `RED …:36 §38 LANDED @ deadbeef0 is not an ancestor of HEAD (and is not a commit in this repository)` · **exit 1** / `make` **2** | 1 886 |
| 4 | both reverted | queue sha256 back to `c655851196…f4976` (`[same=yes]`) · **exit 0**, same counts line | 2 211 |
| 5 | a dirty tree (one newline in `Makefile`) | `law-check: exit 2 - tree is dirty, nothing measured` · **exit 2**, NOT MEASURED — never green, and the line is on stdout as well as stderr (§67) | 66 |

`make selftest ARGS=--allow-dirty` → `7 instruments · 7 answer · 7 refuse (2 manual, reasons
printed) · 5 invoked · 3.4 s · 33 registered, not judged`, `selftest: exit 0 — all green`,
**`UNREGISTERED` 0 lines** (2 453 B). A real `pytest -n auto` — not a fake one — printed
`xdist workers clamped 18 -> 2 by profile laptop-shared`, `20 passed in 2.19s`, exit 0 (197 B): the
clamp is a *hook*, not a wrapper, so a lane that types pytest directly still gets the rung (§60's
design rule). `make explain` → `34 gates catalogued; 75 make targets · 25 with an entry · 1 alias ·
49 declared non-gate · 0 unclassified`, exit 0, with the new `law-check` row named in it (11 857 B).

**One thing I got wrong, recorded because it is §66's class exactly.** My first `LANDED @ deadbeef0`
tamper used `sed -i '' '0,/LANDED @ 6d503521b/s//…/'` — a GNU `0,` address BSD sed does not
implement — and it **silently did nothing**: the gate then read exit 0 and looked like a hole in the
gate. Caught by comparing the queue's sha256 before and after (unchanged), redone with `awk`. *A
tamper test that does not tamper is a green with nothing behind it*, the same shape as
`perl -e 'alarm 300; exec @ARGV'`. Every tamper here carries the queue's sha before and after.

## 4. Gates

| gate | result | bytes |
|---|---|---|
| `check_sizes --changed 1084f1eaa` (**claim first**, §55: `lanes.py --claim … --lane land-law`) | `2 changed file(s) of yours · 0 over budget · 0 over ceiling`, **exit 0**. The branch line reads `179 changed · 1 over budget · 12 over ceiling — yours since fa58e72d2`, and the unclaimed run of the same command exits **1** with `1 over budget` in it, which is exactly the debt §55 says is not mine: claiming is what turns "the branch" into "my files". | 976 |
| `static_delta --base 1084f1eaa --only format --only ruff` | `ruff: 0 introduced, 0 pre-existing, 0 fixed (ruff check exit 0, base ruff check exit 0)` · `format: 0 introduced, 0 pre-existing, 0 fixed` · **PASS** (§61: pyrefly deliberately not this lane's gate) | 274 |
| **`ruff check .`** (what CI runs) | `All checks passed!`, exit 0 — run again after both my fixes, because the head `merge-heads` found was ruff-red *after* two green heads | 19 |
| tests, by file, one capped command each | 4 files this change owns, all green | 98–99 each |

| file | result |
|---|---|
| `scripts/tests/test_law_check.py` | 18 passed |
| `harness/tests/test_selftest.py` | 41 passed (the registry I added a row to) |
| `harness/tests/test_primitive_duplication.py` | 2 passed (**was 1 failed / 1 passed**) |
| `scripts/tests/test_explain_targets.py` | 13 passed (the census that a new `make` target could have reddened) |

**One red I did not fix, and its provenance.** `scripts/tests/test_explain.py::test_every_ci_step_is_either_a_gate_we_explain_or_a_declared_setup`
→ `1 failed, 26 passed`, `1 293 B`, `unclassified CI steps … ['nightly/guards/Instrument registry
(make selftest)']`. Reproduced at the base: the same command on `/private/tmp/wt-unified @ fcae54886`
gives the **identical** 1 293-byte log (the only difference is `0.81s` vs `0.76s`), and this merge
touches neither `.github/workflows/nightly.yml` nor `scripts/explain.py`. So the integration head is
red here before me. The smallest fix is one `StepRule` row in `scripts/explain_shapes.py` — and it
is **not** taken, because that row decides whether a nightly `make selftest` is the `selftest` gate
or declared `SETUP`, which is the CI map's owner's call, not a lander's. Named here so the next lane
does not pay for the diagnosis again; note that `make verify-fast` carries `$(SCRIPTS_TESTS)` in its
suite stage, so every lane starting from `fcae54886` inherits it.

**A cosmetic defect found in passing, at the base.** `check_sizes --changed` prints
`1 changed file(s) elsewhere on the branch are outside every scope, not yours: e, v, i, d, e, n, c,
e, /, t, i, e, r, /, …` — one character per column, because `check_sizes.py:464` does
`', '.join(names_of(theirs_unmeasured, 5))` and `names_of` already returns a string. `git show
fcae54886:scripts/check_sizes.py` has the same line; the merge never touches that file. Reported, not
fixed: it is another module's output, it changes no count and no exit code, and a drive-by edit here
would blur which lane owns the size gate.

## 5. The six properties

- **performance** — the merge adds no runtime path to anything that already ran. `make law-check` is
  **~2 s**: 39 rules, 18 target names, and one git read per *ref* (cached per ref in `Repo`), so the
  cost is proportional to the branches the law names, not to the number of rules. `make selftest`
  moved 2.0 s → 3.4 s between base and merge, and the one row I added is `registered`, not judged:
  it costs no probe. The measured item is the clamp, and it held at **2 workers** for a real
  `-n auto` where the profile would otherwise have asked for 18.
- **efficiency** — no cache, no thread, no new dependency. One `[[registered]]` row (13 lines), two
  files converted from `subprocess.run` to `proc.run` (+19/−19 in the gate and +13/−8 in its
  tests), one stale number deleted from a catalogue `cost`. Every command ran under one cap; the suite ran
  per file rather than once (§59: a full `harness/tests` run is a supervisor's proof, not a lane's),
  and `check_sizes` was claimed before it was read (§55) so 179 files did not become "mine".
- **extensibility** — the two reds are now impossible to reintroduce **silently**: a new script
  under `scripts/` without a manifest row reds `selftest`, and one with a raw `subprocess.run` reds
  the tree-shape test, both *on the merge that introduces it*. And the law gate itself is the
  extensible half: a new rule is a heading plus one status line, and a rule about unlanded work
  declares its branch instead of asking a reviewer to remember.
- **flexibility** — choice (data): each rule's status, the struck names, the `[[registered]]` vs
  `[[instrument]]` decision and its `why`, the capacity rung. Procedure (code): the four defect
  classes and the two escapes. A new rule, a new unlanded branch, or a new registered tool is a row;
  no gate code changes for any of them.
- **maintainability** — 3 commits of mine on top of a 7-file merge: `82a9e561e` (the merge),
  `fa58e72d2` (one registry row + a `cost` string that no longer counts), `71424c0e4` (two files
  through `proc.run`). `0 over budget, 0 over ceiling` for my files; `0 introduced` by
  `static_delta`; whole-tree ruff green. Owner left behind: the queue copy. It is untracked by
  design, so **the law is not in git** — the next lane gets it from `.worktreeinclude` and from
  wherever the main checkout's copy has got to, which is the one structural weakness this landing
  documents rather than fixes (making it tracked is an owner decision, not a lander's).
- **future-proofing** — nothing versioned, stored or migrated: no schema, no cache row, no
  `backend/` contract, no `openapi.json`. The gate's own limit is stated on its page rather than
  discovered later: it cannot see a **number** (that is why the `38 rules` in the catalogue `cost`
  is now a number-free sentence — a count in prose goes stale in the next merge and no gate can
  catch it), and it does not judge whether a rule is *true*, only that its artefacts exist. What
  would force a rewrite: a third union-only red of the same shape (an artefact on one branch, the
  rule demanding it on another) would say the registry should be **generated from the tree** instead
  of hand-listed — §50's "a defect seen twice signals a missing foundation", and this makes twice
  after `scripts/reap.py`.

## Handoff, one paragraph

`land/ready` is `fcae54886` + `lane/law-gate` (`--no-ff`, no conflicts, 7 files, +1 253/−3) +
`fa58e72d2` + `71424c0e4`, pushed. Start from it. Two facts to carry: **the queue is a copy, not a
branch** — `make law-check` reads the worktree it runs in, so a lane that wants the law to change
must edit *its own* worktree copy and the merge does nothing for it; and **both parents being green
proves nothing about the union** — here one red was only visible in the union (the manifest row) and
one was the lane's own (the raw runner, byte-identical on the lane head), and neither was findable
from inside a head. Run `make selftest`, the tree-shape tests and `make law-check` on the merged tree
before trusting either parent's green.
