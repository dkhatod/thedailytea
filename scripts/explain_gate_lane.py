"""The lane-process gates: the ones a lane types before a commit, not a pull request.

`explain_gates.py` owns the product gates and `explain_gate_audit.py` the gate the harness audit
adds; this is the third table, and it exists for the reason changelog 35 measured: the product
catalogue sat **2 lines** under its recorded budget, so the next classified target could not be
added without raising a ceiling or compressing a row. A wall that recurs three times is a missing
seam, not bad luck - and the shape was already here twice (`explain_gate_shape.py` holds the
`Gate` dataclass, `explain_gate_audit.py` holds a second table spliced into the same tuple), so
this is the third splice and not a new mechanism.

The line between the tables is **who the red blocks**. A product gate's red stops a pull request;
a row here stops a commit, and its cost is measured in seconds because a gate a lane cannot afford
is a gate nobody runs. Nothing in this file is code: it is the declaration that
`explain_targets.census()` reads.
"""

from __future__ import annotations

from explain_gate_shape import Gate  # pyrefly: ignore[missing-import]

LANE_GATES: tuple[Gate, ...] = (
    Gate(
        id="search-selftest",
        kind="make",
        decision="trust a search that returned nothing, or find out it could not see",
        proves=(
            "both halves of a text search: a phrase known present is found, a phrase known absent "
            "is not, and the paths a default search refuses to walk are printed as data"
        ),
        cost="1 s warm, 22 MB (measured 15 Dec: 3 623 files walked, 442 of them prose in "
        "an ignored tree a bare worktree cannot see at all)",
        when="when a search returns nothing and you cannot tell absence from a blind read",
        sha="5d735ece5",
        prevents=(
            "`rg` answering 1 for absent and 127 for never-ran with identical empty stdout; a "
            "gitignored tree invisible to every worktree; a whitelisted parent walking 3.4 GB"
        ),
        causes=(
            "a phrase you know exists returns nothing: the file is gitignored and every worktree "
            "is blind to it, or the whitelist re-included a heavy parent",
            "`rg` exits 1 for absent and 127 for never-ran with the same empty stdout, so a "
            "missing tool reads as an answer",
        ),
        fix="commit the search-hygiene file so a worktree gets it, whitelist prose directories "
        "rather than their parents, and print the paths a search refuses to walk",
        reproduce="make search-selftest · exit 0, or the line naming the half that is blind",
        exits=(
            ("0", "every half held"),
            ("1", "a half is blind: a phrase present was not found, or one absent was"),
            ("2", "the search did not run — which is not an empty answer"),
        ),
    ),
    Gate(
        id="quick",
        kind="make",
        decision="commit now, or read the tree-shape red that the 700 s gate would have found",
        proves=(
            "four stages in under a minute: the whole-tree scans that cost seconds, the linters "
            "and the size budget on your files, and the tests the lake says your change can "
            "reach - each printed with its seconds and its skips"
        ),
        cost="9.7/10.6/11.5 s warm on this tree (best of 3); the soft promise is 60 s",
        when="before every commit, in place of verify-fast, which a lane must never start",
        sha="330aa53fd",
        prevents=(
            "changelog 34: every scoped gate green and two cheap tree-shape gates red on the "
            "commit - a raw `subprocess.run` in a new script and a `STATE.md` that lost its "
            "headings. Both were found only by a 719 s wide pair, so a lane that could not "
            "afford the 12 minutes shipped them"
        ),
        causes=(
            "a red already on your base: stage 1 names a red and never attributes it",
            "`affected: unknown (<file> - no run executed it)` is not 'untested': nothing under "
            "scripts/ or harness/ can carry a coverage edge",
            "a dirty tree is reported, not fatal: a green on one is about your working tree",
        ),
        fix=(
            "fix the red the stage names - tree-shape prints its node and line, a size breach "
            "means split the file, and `make verify-static FILES=<file>` isolates one"
        ),
        reproduce="make quick",
        exits=(
            ("0", "every stage green, on a clean tree"),
            ("1", "a stage red - any of the four"),
            (
                "2",
                "a stage could not measure: the shape budget ran out, or the lake and the "
                "manifest were both empty. `make` also reports 2 for any failed recipe",
            ),
        ),
    ),
    Gate(
        id="verify-contracts",
        kind="make",
        decision=(
            "fix a contract red alone, or re-run the full static stage when the row's answer "
            "is enough"
        ),
        proves=(
            "every broken contract row this diff introduces against BASE, named as "
            "`<contract>|<forbidden module from the full chain>` with the base's own breaks "
            "stated as pre-existing"
        ),
        cost=(
            "0.32 s skipping on a clean tree; 1.14 s selected and green here; 7.03 s when the "
            "base worktree is measured (18 Dec, this tree, `BASE=08386e4eb`)"
        ),
        when=(
            "inside `make verify-static-changed` and `make quick`'s static stage; run it alone "
            "to reproduce a contract red outside the full stage"
        ),
        sha="08386e4eb",
        prevents=(
            "a pyproject.toml-only contract edit skipping the row with "
            "`0 python file(s) selected`, "
            "and a new edge under an already-broken contract reading as pre-existing because "
            "the parser kept Rich's ANSI bold escapes"
        ),
        causes=(
            "a changed file outside `backend/app/` and not `pyproject.toml`: the selection "
            "skips the row",
            "a runtime import (`importlib`, a string fixture): import-linter's static graph "
            "cannot see it",
            "a new chain to an already-broken forbidden target under the same contract keeps "
            "the same signature",
        ),
        fix=(
            "remove the forbidden import or correct the contract block in pyproject.toml; the "
            "row names every introduced signature and the base's breaks"
        ),
        reproduce="make verify-contracts BASE=HEAD~3",
        exits=(
            ("0", "green or skipped, printed: no break this diff introduces"),
            ("1", "this diff breaks a contract the base keeps"),
            ("2", "NOT MEASURED: the base could not be diffed or its contracts could not run"),
        ),
    ),
    Gate(
        id="verify-changed",
        kind="make",
        decision=(
            "commit this branch now, or read what the scoped run selected out and what it "
            "refused to measure"
        ),
        proves=(
            "the static stage on the changed files is green and so are the tests those files "
            "reach through the reverse import closure; where the graph cannot attribute a change "
            "it names the reason and runs the whole suite instead, so a green never means fewer "
            "tests than the risk"
        ),
        cost=(
            "seconds scoped — measured 16 Dec at `7d95332c6` on `scripts/impact.py`: 4 of 817 "
            "test files, 47 passed, 28.5 s; the fallback is the whole suite, 639.5 s measured "
            "earlier"
        ),
        when=(
            "before a commit on a branch; nothing runs it automatically, and `make verdict` is "
            "the merge gate"
        ),
        sha="f55104748",
        prevents=(
            "the fast gate's whole-tree minutes for a one-line edit: its static half was scoped "
            "and its suite half was not, so a lane paid for the whole tree over a comment and "
            "nothing in between existed"
        ),
        causes=(
            "`fell back to the whole suite` is the honest answer, not a slow mode: a deletion, "
            "a conftest.py, a declared plugin load site or a file nothing imports is invisible "
            "to a static graph, and a scoped run there would be the lie this target replaced",
            "a doc-only branch exits 0 without running the suite and says so - the static stage "
            "carries the two doc sweeps and is the whole answer for a sentence",
            "the exit code is the child's - the static stage, the selected run or the fallback's "
            "- so make prints 2 for a red: read the receipt line for which stage failed",
            "`BASE` unset uses this lane's claim, else the upstream merge-base "
            "(`base_refusal.start_sha()`); a branch with no upstream refuses exit 2 and says "
            "pass BASE=<the sha your lane started from>, because the selection is the diff and "
            "the wrong diff is a green nobody measured",
        ),
        fix=(
            "read the receipt line first: a red in the static stage is `make verify-static-delta "
            "BASE=<ref>`'s answer, a red in the selection is the test it names, and a one-off "
            "fallback is the graph's known blind spot rather than a bug to silence"
        ),
        reproduce="make verify-changed BASE=<sha>",
        exits=(
            ("0", "green: the static stage and the selected tests, or the doc-only branch, passed"),
            (
                "child",
                "the child's own code - the static stage's, the selected run's or the whole-suite "
                "fallback's - never a summary's and never a pipeline's",
            ),
            ("2", "NOT MEASURED: no BASE, so there is no change to select"),
        ),
    ),
    Gate(
        id="ci-land-check",
        kind="make",
        decision="merge on the floor's nine stages, or read the one that reds against your base",
        proves=(
            "nine stages at one base, one line each with its exit code: the HEAD-stamp signal "
            "(tip_stamps --signal), the owner tests by the diff (verify-changed), the parity "
            "trio, check_sizes --changed <base> --base <base>, the static delta, the whole-tree "
            "unmarked-comment pins (check_comments.py, 2 s), the pins re-derived from this tree, "
            "tip-audit --require-tip and corpus-quality; exit 0 only when all nine are green"
        ),
        cost=(
            "310 s locally at this lane's final tip (38 test file(s) selected: 275 s of tests; "
            "static delta 7.0 s, parity trio 9.3 s, tip-audit 5.9 s); verify-changed alone was "
            "11.9 s on a doc-only diff, and CI adds setup-uv + uv sync (not measured)"
        ),
        when=(
            "in CI on every pull request and push (verify.yml's `Landing floor` step: PR base "
            "on a PR; bounded before sha or a recent landed receipt on a push), and as the "
            "CI/lander floor; locally before pushing use `make prepush [BASE=<sha>]` (the same "
            "floor with read-only pins; claim/upstream merge-base)"
        ),
        sha="9b6d5adb5",
        prevents=(
            "verify.yml re-spelling its own check list instead of calling the floor: it ran no "
            "scripts/tests, never ran the floor's stages, and called the whole-tree size gate "
            "only after three files had drifted over budget on green pull requests"
        ),
        causes=(
            "a missing or non-sha BASE is exit 2 NOT MEASURED, never a green: a brand-new branch "
            "push has `before` = 0000... and is refused by design",
            "a dirty tree reds the pins stage: rederive rewrites a stale pin and names the files "
            "to commit",
            "an unattributable diff falls back to the whole `make verify-fast` in the "
            "owner-tests stage and says so",
        ),
        fix=(
            "read the one line of the red stage: its own verb prints the refusal - commit the "
            "re-derivation it names, or pass the sha the lane started from"
        ),
        reproduce="make land-check BASE=9b6d5adb5",
        exits=(
            ("0", "green: measured green; any NOT MEASURED named"),
            ("1", "red: one or more stages red, each named with its own exit code"),
            ("2", "NOT MEASURED: no BASE, or a BASE that is not a commit in this repo"),
        ),
    ),
    Gate(
        id="ci-import-linter",
        kind="ci",
        decision="trust the backend layering contract, or read which import broke it",
        proves=(
            "`uv run lint-imports` holds the import-linter contracts in pyproject.toml: no "
            "`backend/app` layering violation, no plugin importing the product, no cycle"
        ),
        cost="1.9 s warm on this tree",
        when=(
            "in CI on every pull request and push (verify.yml's static job); locally inside "
            "`make verify-fast` and on demand"
        ),
        sha="9b6d5adb5",
        prevents=(
            "a static contract check run by no workflow: verify.yml spelled the command out, the "
            "floor does not own it, and deleting the spelled-out block without this caller would "
            "leave `docs/ARCHITECTURE.md`'s 'enforced by import-linter in CI' false"
        ),
        causes=(
            "a new module in `backend/app` importing a layer its contract forbids",
            "a plugin importing `backend.app` instead of the SDK",
            "the contract list in `pyproject.toml` changed without the module it names",
        ),
        fix=(
            "read import-linter's line: it names the contract, the module and the forbidden "
            "import; move the import behind the layer's seam or fix the contract row"
        ),
        reproduce="uv run lint-imports",
        exits=(("0", "every contract held"), ("1", "a contract was broken (named)")),
    ),
    Gate(
        id="ci-layout-invariants",
        kind="ci",
        decision=(
            "trust the canonical layout-invariant calibration, or read which code/page/frame "
            "drifted"
        ),
        proves=(
            "scripts/layout_invariants.py --fixtures passes the synthetic clean corpus, every "
            "known-defect witness fires its expected code, and a4/phone frame parity holds"
        ),
        cost="under 1 s, no database, network or compose",
        when=(
            "in CI verify.yml static job; locally when a curated/style file changes via the "
            "pre-review capsule"
        ),
        sha="60e4e20d7",
        prevents=(
            "a layout invariant class silently ceasing to fire or a clean plan starting to fail "
            "because the judge changed and no calibration gate ran"
        ),
        causes=(
            "an invariant rule stopped emitting its canonical code",
            "a clean fixture started earning a finding",
            "a declared frame went unmeasured",
        ),
        fix=(
            "read the layout-invariants report code/page/frame/value/threshold and fix the judge "
            "or the page"
        ),
        reproduce="uv run python scripts/layout_invariants.py --fixtures",
        exits=(
            ("0", "green: every clean fixture passes and every witness fires"),
            ("1", "a blocker or calibration drift"),
            ("2", "unmeasured/bad input"),
        ),
    ),
    Gate(
        id="ci-land-suite",
        kind="make",
        decision=(
            "spend ~18 min on a manual whole-suite truth run, or trust verify-changed for landing"
        ),
        proves=(
            "the whole Python suite (`scripts/tests backend/tests harness/tests`) passed on a "
            "clean tree at this content and wrote `evidence/suite_green.json` with `scope` naming "
            "those dirs: the digest over `git ls-files -s` minus the receipt itself; `suite_green` "
            "refuses a narrower scope"
        ),
        cost=(
            "~18 min of pytest at 4 workers in a fresh clone at floor 8b4a44baa (scripts 718 s, "
            "backend/harness fast 239 s with TEST_DATABASE_URL, slow 117 s); optional/manual only, "
            "never on pull requests or pushes"
        ),
        when=(
            "on demand only (manual `workflow_dispatch` in verify.yml), and locally with the "
            "Makefile whole-suite truth target; never on pull requests or pushes"
        ),
        sha="23033a3bd",
        prevents=(
            "mistaking a committed receipt for a landing gate: the landing gate is "
            "`make verify-changed BASE=<sha>` and no local floor or by-push workflow reads it"
        ),
        causes=(
            "a dirty tree is refused exit 2 before pytest starts and writes no receipt",
            "a failing suite writes no receipt at all, so a red never leaves a green behind",
            "a corpus-present skip refuses the receipt rather than hiding the skip",
        ),
        fix=(
            "commit your change first, run `make land-suite` on the clean tree, then read the "
            "optional receipt it writes"
        ),
        reproduce="make land-suite",
        exits=(
            ("0", "green: the suite passed and the receipt was written"),
            ("1", "pytest red: no receipt written"),
            ("2", "NOT MEASURED: the tree is dirty, or pytest wrote no junit report"),
        ),
    ),
    Gate(
        id="check-perf",
        kind="make",
        decision=(
            "fix the row the red names, or lower the pin with `make check-perf ARGS=--write`"
        ),
        proves=(
            "the committed eval snapshot (harness/perf/eval.json) is within the pinned baseline: "
            "no family share above its pin, no journey p50/p95 above pin x tolerance, per-frame "
            "rss_mb within pin and target, same pool_sha; it does not measure"
        ),
        cost="about 0.05 s (JSON vs JSON, no database)",
        when="inside `make verify-static`; after `make eval ARGS=--record` (snapshot pin)",
        sha="54b552d83",
        prevents=(
            "the 10x programme had no visible baseline or regression gate: a 47 s compose was "
            "one number in prose and a family share could drift with no red"
        ),
        causes=(
            "NOT COMPARABLE (exit 2) means pool_sha changed: re-freeze the pool, then re-baseline",
            "NOT MEASURED (exit 2) means eval.json, its bench section, or a p95/rss_mb field is "
            "missing or null (never a zero; a stale snapshot is not green)",
            "a raise needs {reason, owner, expiry} in scripts/perf_raise_reasons.json;"
            " expired is red",
            "only-falls: --write records lower values, never a raise without a row",
        ),
        fix=(
            "fix the top row on `make eval`'s leaderboard, then `make eval ARGS=--record` and "
            "`make check-perf ARGS=--write`; or add an unexpired raise reason"
        ),
        reproduce="make check-perf",
    ),
    Gate(
        id="check-comments",
        kind="make",
        decision=(
            "delete the prose comment, mark the constraint `# why: <reason> · <owner or ADR>`, "
            "or lower the area's pin after a sweep"
        ),
        proves=(
            "every area's unmarked prose comment count is at or below its committed pin, and no "
            "line this change added carries an unmarked comment"
        ),
        cost="about 2 s whole-tree (tokenize + a JS/svelte scanner), 0.4 s on a lane's diff",
        when=(
            "inside `make verify-static` (whole tree, counts against the pins), the landing "
            "floor's `comments` stage (`make land-check`, CI on every pull request since the "
            "18 Dec rebaseline: `verify-static` is local-only, so nothing in CI ran the whole-tree "
            "pin gate and 700 commits of drift went unnoticed) and "
            "`make verify-static-changed` (added lines only, `--changed <base>` paired with "
            "`--base <base>`)"
        ),
        sha="7de0817c8",
        prevents=(
            "a prose comment costs a read every time and a red every time it is restated: in one "
            "day two commits were spent rewrapping and trimming comments in cover.py and "
            "check_sizes.py, while 23 326 unmarked comments in the tree were counted by nothing"
        ),
        causes=(
            "a constraint comment without the marker: the body must read "
            "`why: <reason> · <owner>`, the middle dot is U+00B7",
            "a new comment in a changed file: name the constraint, or delete it",
            "`--write` refuses a raise by design: a pin may only fall after a sweep",
            "`--area <name>` restricts report, write and the gate to one row of "
            "`scripts/comment_pins.json`",
        ),
        fix=(
            "delete the comment; if it encodes a constraint we cannot change, write "
            "`# why: <reason> · <owner or ADR>` and prove it; never raise a pin"
        ),
        reproduce="make check-comments ARGS=--report",
    ),
    Gate(
        id="lane-finish",
        kind="make",
        decision=(
            "commit the lane and hand it to review, or meet a stale derived-pin order red "
            "here first"
        ),
        proves=(
            "at a clean tracked tip tree-derived pins were refreshed after the last tracked edit, "
            "verify-static-changed (static, changed comments/sizes and doc sweeps) is green, and "
            "no derived change is left uncommitted; one receipt line per step carries its exit"
        ),
        cost=(
            "seconds to tens of seconds: tree-derived pins and the scoped static gate; "
            "--check-only skips the derived-pin rewrite and is seconds"
        ),
        when="at a lane's final tracked tip before review; --check-only for a read-only recheck",
        sha="dd7253e9a",
        prevents=(
            "review-dx-engine-ab-identity-1 and review-dx-comments-gate-1 blocked because a "
            "tracked edit after a derived pin left the order stale; the same order cost three "
            "lanes a pass2 and re-review in one day"
        ),
        causes=(
            "tracked edits are uncommitted: commit them first",
            "derived pins changed: commit those files LAST, then rerun",
            "verify-static-changed red: fix the file it names and rerun",
        ),
        fix=(
            "commit tracked edits first; after a refresh commit the derived files last and "
            "rerun make lane-finish LANE=<lane> BASE=<sha>"
        ),
        reproduce="make lane-finish LANE=<lane> BASE=<sha> ARGS=--check-only",
        exits=(
            ("0", "green at the final tracked tip"),
            (
                "1",
                "red: dirty tracked tree, failed check, or derived files awaiting the last commit",
            ),
            ("2", "usage or NOT MEASURED: bad lane name or unresolved base"),
        ),
    ),
)
