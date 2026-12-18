# The lane ritual, as a command — the thing we iterate *from*

Every cost we measured tonight is a cost paid **per lane**, so anything that shortens the ritual compounds across every
lane that follows. The ritual is currently prose a manager follows and lanes ignore; that is why six lanes ran `make
lanes` and zero ran `make find` (since retired). **Make it mechanical.**

## `make lane-start` — open, then `make lanes` — claim

**Two commands, because they are two things.** `lane-start` reads `LANE` only: it writes the `## LOG` header and its
opening row before the first probe, and it records no claim. The claim is the ledger `make lanes` writes.

```
make lane-start LANE=cover-register              # 1. open: the work log, its sidecar, the three rungs
make lanes CLAIM="a b c" LANE=cover-register     # 2. claim: 1-5 paths, their sha, and the TTL with its expiry
```

`lane-start` prints the work log, the sidecar, the stamp and the three rungs the trial scores. `make lanes CLAIM=`
prints the paths, their **sha** and the **TTL with the expiry time** (`#134` makes this sha the base `verdict` uses).

**What the print still has to grow — planned, nothing prints this yet:**

1. **the four discovery answers** for those paths — importers, tests that reach them, the gate that owns them, the
   nearest existing concept (the claim kit, already built);
2. **the recon topics to read** — routed from the paths, not from memory: a `styles/` path routes to `recon/art.md`,
   a `harness/bin` path to `recon/gates.md`, a test path to `recon/tests.md`;
3. **the brief skeleton** — HEAD block, the fact table with the *command* column, the six properties, the proof list,
   the pack fields from `LANDING.md` — written to `briefs/<lane>.md` with the numbers the lane must measure left blank.

## `make lane --close` (planned, not built)

```
# make lane --close LANE=… is planned, not built: git branch -d is the close today
```
- runs the **proof set** the brief named, in a detached tree at the commit (`make verify-commit` does the table);
- **scores the lane from artefacts** into `worklogs/<lane>/score.md` (claim, commits, runs, reds) before any narrative;
- **writes the landing pack** (`PATCH/COMMITS/NUMBERS/PROOF/TRAPS/LEFTOVER`) from those artefacts, with every number
  marked live or pinned;
- releases the claim and prints **what the next lane should know** (one line, required).

## Why this is the thing to iterate on

| measured tonight | before | after | who pays now |
|---|---|---|---|
"does this already exist?" | ~10 min of grepping, or an hour designing what existed (cover) | **0.4 s** (claim kit) | nobody |
"what does this page say?" | **651.8 s** per compose | **1.34 s** (`make cover`) | nobody |
"what would the critic say about this plan?" | 180 s compose | **0.58 s** (`make judge`) | nobody |
"is this red mine?" | re-run the suite to find out | `static_delta` 3 s | nobody |
"one commit's proofs" | 5 jobs + hand-assembled verdict | `make verify-commit` (one table) | nobody |
"read a fact we already proved" | a stub, then paging (39 KB) | one read ≤ 8 KB | nobody |
"who is editing this file" | collision discovered by losing work | claim + TTL + unclaimed-worktree join | nobody |

**The compounding claim, stated honestly:** these are **step changes per class of question**, not exponentials. The
exponent comes from the recon and the ritual: a fact proved once is *never re-derived*, and a lane that follows the
ritual costs its work plus one command, not its work plus rediscovery. Two artefacts make that measurable rather than
rhetorical — **`make board`** (planned; unlanded age, landing latency, slot budget) and the **scorecard** (`#36`: the harness's
own run cost, weekly).

## What would prove it, and when

- **Per-lane cost**, from the log the ritual creates: commands, wall, composes, and *re-derivations* (a recon file read
  versus a fact re-proved by hand). Baseline is tonight's five reinstated logs.
- **Landing latency** (lane reports → commit in the branch), today the manager's own queue.
- **Rework rate**: how often a lane's report contains a fact a recon file already held. Tonight: six times.
If those three fall across ten lanes, the ritual is the instrument. If they do not, it is ceremony — and the kill
criterion is written now, before the data, exactly like every study here.
