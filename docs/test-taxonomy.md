# The deletion queue, its denominator, and the ratchet over it

<!-- Ready for the manager to place. Linked from docs/README.md's task table. -->

[Test value](test-value.md) already owns the taxonomy and the rule: four measured signals — a
**unique kill**, a **defect catch**, a **refusal code** a reader is shown, and a `declare` reason —
sort every test into five classes. This page does not restate that model or add a sixth class. It
covers the three things the model cannot give itself: the queue as a reviewed file, the headline
read at its own denominator, and a ratchet over the queue.

```sh
make test-taxonomy                     # signals, classes, the headline, the queue, the controls
make test-taxonomy ARGS=--queue        # rewrite the committed queue (the only map-needing command)
make test-taxonomy ARGS=--check        # the ratchet alone; exit 1 on red
make test-taxonomy ARGS=--propose      # which modules to map next, with measured cost
```

**Nothing is deleted by any of this.** The queue is a list an owner rules on.

## The five classes, and what the deletion rule does with each

| class | what it means | deletion rule |
|---|---|---|
| `load-bearing` | a unique kill, a defect catch, a refusal code, or a declared reason earns it | **never queued** — something measured names what it protects |
| `redundant` | another test covers every break it notices (a strict-subset kill-set, or a twin whose costlier side is named) | **queued** — a named twin already holds the kill |
| `unproven` | inside a module a kill map covers, and no signal earned it | **queued** — this is the mirror of the code: it fails with the code, passes with the code, and no reader sees the difference |
| `declared` | exempted by a comment that states a reason | **never queued** — a declaration without a reason exempts nothing |
| `unmeasured` | no kill map reaches this file: the model is blind here, not exonerating | **never queued, and never pinned** — this class may fall only by measuring a module |

## The headline is `unmeasured`

The 14 Dec complete run read:

```
load-bearing 388 · redundant 9 · declared 0 · unproven 168 · unmeasured 6 602     of 7 167
```

Read alone, "9 redundant" suggests a lean suite. Read with its denominator it is the opposite: nine
known mirrors, and **92 % of the suite that no signal can judge at all** — because two of the app's
modules had a kill map. A value model's coverage is its bottleneck, not its arithmetic.

On this tip, after mapping one more module:

```
load-bearing 384 · redundant 15 · declared 0 · unproven 138 · unmeasured 8 322   of 8 859
```

Still **94 % blind**, with three modules mapped. That is the whole finding: the mirror count moved
from 22 to 34 because 30 more tests became *judgeable*, not because the suite got worse — and the
unmeasured share barely moved, which is what "the queue is an upper bound" means in practice.

`make test-taxonomy` therefore prints the mirror count and the unmeasured count together or not at
all, and a test pins that they cannot be separated. The queue is an *upper bound on known mirrors*,
never a measure of suite quality.

## The kill map is the bottleneck, and it is machine-local

**The map is reproducible, which is why its denominator can be quoted.** Two independent runs of
the `matte.py` probe — one at an older commit, one on this tree — produced identical verdicts and
identical killer lists for all twelve mutants (82.8 s and 88.7 s). Two of the twelve are excluded as
`invalid` because the mutant stops the module importing, so the denominator is **10 judged of 12
catalogued**. Every map records the sha256 of the file it measured, and a test asserts it still
matches: if `matte.py` changes and nobody re-probes, the queue's denominator becomes expired
evidence — which nothing else would notice, because the ratchet reads the queue without touching the
module.

`make test-value` exits 2 in a fresh worktree: no kill map was found. Mapping is deliberately not
automatic — `mutation_probe.py` writes files in place and restores them by sha — and the maps live
under `.cache/tdt-visibility/`, which git does not carry. The maps that *do* travel with the repo
are in `harness/report/sources/kill-map/`, and `make test-taxonomy` reads those by default so a
fresh clone measures something instead of refusing.

Today that is **three** modules (`matte.py`, `picture_scope.py`, `source_tag_report.py` — 30 judged
mutants between them). What the queue therefore cannot see, stated precisely:

* every test in `scripts/tests` and `harness/tests` — no map covers a module those tests assert, so
  all of them are `unmeasured`, and none is queued;
* every `backend/tests` file that ran a mutant of `matte.py` but never **killed** one — those files
  are unmapped in the only sense that matters, and `detectors` keeps them out. Without that gate
  the queue would be a function of which module someone happened to map;
* any break in a mapped module that its own mutants do not express — `matte.py` has 12 catalogued
  of which 10 are judgeable, because two stop the module importing.

### The denominator breathes; the pin does not

Two things move the nodeid total, and neither is the suite changing. Both were measured here.

**A collection taken during a probe is short.** `mutation_probe` writes a residue marker, then
mutates a module **in place**, so a pytest collection running at that moment sees a repository that
is briefly not itself and the tests importing that module lose their cases. `scripts/tests` read
**1 488** and **1 507** while probes ran, against a clean **1 514** read four times — including once
with `.cache/` removed, to rule artefacts out. The marker is the only signal that says a collection
is untrustworthy in this way, so `make test-taxonomy` prints it as its own state and marks it
`ABSENT` while one stands.

**A per-root collection overwrites the whole-tree cache.** `value_signals.collect` writes one
`collected.json` per call with whatever roots it was given, and `read_collected` does not check
which. Collecting one directory — the cheap way to measure it — silently replaces the cache with a
partial one, and every reader after it judges a fraction of the suite without saying so. After three
per-root runs the cache held **1 514 of 8 885**. The roots are in the file, so the check is free:
the tool now marks a partial cache `ABSENT` and names the roots it is missing.

The queue count never moved through any of it — 34 at 8 859, at 8 885, and with the cache removed.
That is the right pair of properties, and it is why the pin is on the queue rather than on the suite:
`judged_tests` is recorded as context, and a number that moves with a cache or a running probe cannot
gate a commit.

## Absence is not a zero

* a row is queued only when its class is `unproven` or `redundant` — a kill map *reached* its file.
  `points == 0` alone would queue every test in the tree;
* each signal prints `MEASURED n` or `ABSENT` with the command that builds it, never `0`, and
  `--queue` refuses (exit 2) rather than writing a queue from a blind tree;
* the committed queue carries the map's own denominator beside the claim it supports, so "no unique
  kill among 10 judged mutants of one module" can never be read as "no unique kill".

The committed queue also records the sha256 of every map it was built from, and the ratchet compares
that against the maps that ship in `harness/report/sources/kill-map/`. Without it `--check` is green
on a stale file — it compares committed numbers with committed pins, and both stay put when a new map
lands. That is not hypothetical: `picture_scope.py` landed a second map, a fresh measurement read 34
mirrors against a pin of 22, and `--check` still said green until the audit was added.

## The ratchet, and what it refuses to pin

`PINNED` in `scripts/test_taxonomy.py` holds one number per test root for the **queue**, with the
reason it is that number. `scripts/tests/test_taxonomy.py` reads the committed queue, so it runs on
a fresh clone with no `.cache/`:

* **red when a root's queue grew** — a signal that used to rescue a test stopped rescuing it;
* **red when it shrank below the pin** — an entry healed, and the descent is a commit that lowers
  the pin and regenerates the file (and deletes the entry once it reaches 0);
* **red when the file and the code disagree about a pin**, so neither is treated as the measurement;
* **red on a queued row outside a pinned root**, or whose own evidence is not all four signals
  measured-absent — a hand-edit cannot smuggle a real test into the list;
* **never a pin on `unmeasured`**. A pin there would make blindness a budget, and the cheapest way
  to satisfy it would be deleting tests instead of mapping a module. `PINNED_UNMEASURED` names those
  roots and prints beside every pin, so a green ratchet is never read as a lean suite.

Five controls are pinned with it — one per rescue path (`unique`, `defect`, `code`, `unmeasured`)
plus a fifth that is `declared` when the tree declares anything and the detector gate otherwise —
and every one is asserted absent from the queue. A rule that cannot exclude is a delete-everything
button, and a queue of nine known mirrors is easiest to mistake for one.
