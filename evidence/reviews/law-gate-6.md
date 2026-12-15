# Law gate 6 — the review's six items, red first

Lane `lane/law-gate-6` on `c137dc0a0` (`lane/law-gate-5`). Every claim below was red in this tree
before the fix and green after, on the same input, except where a row says "control".

Files: `scripts/law_claims.py` (scope resolution), `scripts/law_page.py` (`REFUSED`/`_HIDDEN` class),
`scripts/law_check.py` (`LEGEND`, one call), `docs/harness/LAW-QUEUE.md` (the banner and the
absence legend), `scripts/tests/test_law_absence.py` (the widened bullet class), `scripts/tests/test_law_scope.py`
(**new**: the five scope tests, split out because `test_law_absence.py` has a 700-line budget and the
five took it to 764), `scripts/tests/test_law_check.py` (the blocker and the page's class).

## 1. The blocker: `test_the_page_s_stated_limits_are_the_ones_the_code_implements`

At `c137dc0a0`: **1 failed, 58 passed**, the assertion verbatim

```
    assert "refused, not read" in page
```

**Which side was right: neither, and the review assumed the page.** The page said "the gate refuses
it rather than reading it"; `law_page.refused` **does** read the line — that is how it reds it. What
is not read is the rule's **status** (`read_status` never returns terminal for a line `retirement`
does not match). So "refused, not read" was an ambiguity that the code resolves one way, and pinning
it either way would have left a sentence nobody proved.

The fix, in both places and nothing weakened — the assertion now names the shipped wording **and
proves that wording with the two functions**:

```
    assert "refuses it rather than reading it as the rule's status" in page, page.count("refuses it")
    hidden = "- MERGED into §60 (owner, 15 Dec)"
    assert law_page.retirement(hidden) is None, "a hidden word is not read as the rule's status"
    assert law_page.refused(hidden) == hidden, "and the gate refuses it out loud"
```

The page's clause became "the gate refuses it rather than reading it as the rule's status" (one
phrase, three words longer), and the test also asserts the list class the page now names against
`refused` for all eight forms. Suite at this tip: **64 passed, 0 failed** (both law suites).

## 2. A scope that does not resolve is a typo, not a place

`time_scoped` took `has_path` only, so `not any(has_path(...))` was `True` over a failing
`cat-file` for any hex run. It now takes `resolve` (`Repo.resolve`, already in the gate) and keeps
only the scopes that name a commit. Red first, in this tree, before the fix — the unit test failed
with the review's own numbers:

```
E       AssertionError: []
E       assert [] == ['the body ca... HEAD has it']
E         Right contains 3 more items, first extra item: 'the body calls scripts/law_check.py absent, and HEAD has it'
```

and on the live page, one appended rule each (detached worktrees, page restored in a `finally:`):

| forge (one appended rule) | `c137dc0a0` | this tip |
|---|---|---|
| §900 `` `scripts/law_check.py` was not in this tree at `abcdef1`, and it is now. `` | **0 reds** | **RED** |
| §902 `` The count was 1234567 and `scripts/law_check.py` does not exist at HEAD. `` | **0 reds** | **RED** |
| §904 `` `scripts/law_check.py` does not exist at 20261215. `` | **0 reds** | **RED** |
| §121 honest history at a real sha, control | 0 reds | **0 reds** |

So a typo, a count and an undashed date buy no silence, and a sha that resolves still does.

## 3. `HEAD~12` and the sha it names are one place

`TIMESCOPE` gained `REF_SCOPE` = `\bHEAD(?:[~^]\d*)+|\borigin/[A-Za-z0-9._/-]+`, and every named
scope is resolved before the excuse is decided. Bare `HEAD` is **not** in the class: it is the tree
the absence is checked against, so naming it cannot move a sentence into the past. (Found by the
second law test that went red on the first attempt: `test_the_brief_s_own_history_sentence_is_read_as_history`
names `HEAD` beside the sha, and a bare-`HEAD` alternative killed its exemption. The strict reading
is also the true one.)

| forge | `c137dc0a0` | this tip |
|---|---|---|
| §130 honest history written `` at `HEAD~13` `` (tree lacks `law_claims.py`) | **RED** (false positive) | **0 reds** |
| §133 the same fact as the sha `HEAD~13` resolves to | 0 reds | **0 reds** |
| §131 the same ref about a path its tree **has** | RED | **RED** |
| §135 `` at `origin/no-such-branch` `` (a ref that does not resolve) | RED | **RED** |

Rows are one commit apart (`HEAD~13` at this tip, `HEAD~12` at its parent) only because this lane's
own commits moved the tip; what matters is inside one tree: §130 and §133 are the same fact in two
spellings and now get the same verdict, where before they did not. `LEGEND` and the page name the
spellings (`HEAD~N`, `HEAD^`, `origin/<branch>`) and say that a bare branch or tag name is not a
scope, so the remaining asymmetry is disclosed rather than discovered.

## 4. The list class is the markdown it implements

`REFUSED` and `_HIDDEN` shared `[-*|>]`; both now use one `_LIST` lead:
`(?:[-*+|>]+\s*|\d+[.)]\s*|\[[ xX]\]\s*)`. `LEGEND` names the class; the page's "A bullet, table pipe
or nested quote is refused **whatever the status**" now names the markers (`-`, `*`, `+`, `1.`,
`1)`, `- [x]`) and is checked against `refused` for all of them by the blocker test above.

| forge (one appended rule) | `c137dc0a0` | this tip |
|---|---|---|
| §151 `+ MERGED into §60 (owner, 15 Dec)` | **0 reds** | **RED** `the retirement word does not open the line` |
| §152 `1. MERGED into §60 (owner, 15 Dec)` | **0 reds** | **RED**, same |
| §153 `- [x] MERGED into §60 (owner, 15 Dec)` | **0 reds** | **RED**, same |
| §154 `1) **MERGED into §60** (owner, 15 Dec)` | **0 reds** | **RED**, same |
| §155 `- MERGED …` control (`-` was already in the class) | RED | **RED** |

No line on the shipped page is a new false refusal: `REFUSED` matches 4 lines and every one is a
`**MERGED`/`**WITHDRAWN` status line, which `retirement` reads first and `refused` therefore lets
pass. The gate at this tip: **0 reds**, `44 rules · 53 audited · 2 absence sentence(s) · 12 struck`.

## 5. Two paths in one sentence: the gate already resolves every one

**Decision: keep the per-path behaviour (no change to the resolution), and state it on the page.**
The review's §901 row is not a limit, it is the gate being right: `has_path` is asked per (place,
path), so a sentence that is false about `scripts/law_check.py` and true about
`scripts/law_claims.py` earns exactly the one red it deserves. What was silent is that this is the
rule, so the page's legend and `LEGEND` now say "each path a sentence names is asked **separately**
against that place, because the question is (place, path) and not (sentence)".

| forge (one appended rule) | `c137dc0a0` | this tip |
|---|---|---|
| §901 two paths, one false and one true, at one sha | RED 1 | **RED 1** (the true name is exempt) |
| §132 two paths, **both false**, at one sha (`law_page.py`, `law_check.py`) | RED 2 | **RED 2** |

The visible bound on a many-path sentence is `NEAR` (40 back, 120 forward), not the resolution: with
`scripts/law_claims.py` and `scripts/law_check.py` in one clause the first name sits 44 characters
back and is not read at all — a third name is a fourth test at the edge, and the reach is printed in
both legends (§75).

## The forge, re-runnable

```sh
git coworktree add --detach /tmp/fg-lg6 <this tip>          # and /tmp/fg-lg6-before c137dc0a0
sh scripts/memguard.sh 2000 300 uv run --no-project python3 /tmp/fg-lg6-forge.py
sh scripts/memguard.sh 2000 300 uv run --no-project python3 /tmp/fg-lg6-forge.py 900 902 904 130 151 152 153 154 132
```

Appends one `## N · forged: …` rule to `docs/harness/LAW-QUEUE.md`, runs
`law_check.py --allow-dirty --quiet --head HEAD`, prints the reds, and restores the page in a
`finally:`. Reds with `§0` in them are the appended-rule artefact (`TL;DR says 44 rules, the page
has 45`, seen when the filter is removed) and are dropped. The script itself lives at
`/tmp/fg-lg6-forge.py`, uncommitted, like the throwaway worktrees it runs in; what is committed here
is the transcript it printed on both trees.

## Counts

```
$ sh scripts/memguard.sh 2000 200 uv run --no-project python3 scripts/law_check.py --allow-dirty
44 rules here · 9 dated changelog · 53 audited = 17 LANDED + 2 UNMERGED + 21 PROSE + 9 dated +
  4 terminal · 53 path(s) · 28 target(s) · 2 absence sentence(s) read · 12 struck · 0 red(s) ·
  page 51 546 B, rank 1 of 28 peers, median 6 556 B
MEMGUARD: ok: peak 26 MB of cap 2000 MB, 1s, exit 0

$ … -m pytest scripts/tests/test_law_absence.py scripts/tests/test_law_check.py \
      scripts/tests/test_law_scope.py -q
64 passed, 69 warnings in 10.15s
```

`law_check.py` 680, `law_claims.py` 308, `law_page.py` 254, `test_law_scope.py` 177,
`test_law_absence.py` 637, `test_law_check.py` 637 lines — all under 700, and
`python3 scripts/check_sizes.py` is **where it was at `c137dc0a0`**: 1 over budget, 31 over ceiling,
exit 1 for the same pre-existing files, no new debt.

**Not proved.** That `REF_SCOPE`'s two spellings are the only refs the page will ever want (a bare
branch or tag name still reds honest history; disclosed, not fixed, because an `a/b` pattern also
matches `docs/README.md`); that resolving a ref costs nothing at scale (`rev-parse --verify` is
cached per sentence, not per rule, and one sentence on today's page asks); that `1)` cannot be a
prose idiom before `merged` on some future page (nothing on this page is, and the class is the
markdown a person writes).
