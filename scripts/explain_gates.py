"""The gate catalogue: every fact `make explain` states, in one place.

`make explain` answers one question a newcomer asks in the first hour: *this
thing is red - what is it for, and what do I do?* The facts live here; the
rendering lives in `scripts/explain.py` and holds no copy of them.

Every entry states `decision`: the call a person makes differently because the
gate exists. `make explain` censuses it (`census()` below, printed at the end
of the map, exit 3 when an entry cannot say it) and `RETIRE` names the entries
that can only say "nothing of my own" - a list for the owner to delete, never a
deletion. A field that is not censused is a field that rots.

The *shapes* that identify a gate - the log lines it writes and the CI steps
that run it - live in `scripts/explain_shapes.py`: they answer a different
reader's question (which gate is this?) and their 133 lines were what kept this
file over its ceiling while this field was added.

What this file calls a gate
---------------------------
`scripts/tests/test_explain.py` re-derives the set of things that can turn red,
with its own parser, from two sources:

- **the Makefile**: a target CI invokes by name, or one that starts with
  `verify-`/`check-`, plus the prerequisites that closure pulls in. Two of
  those prerequisites only *prepare* a gate (`warm-compose`, `docs-openapi`)
  and are entered here with `kind="prep"` so the census is answered without
  pretending they judge the product;
- **the workflows**: every step whose `run:` is a command, classified by
  `STEP_RULES` in `scripts/explain_shapes.py` as either a gate (an id with an
  entry here) or `setup` with the reason it is not a gate.

So `kind` is one of `make` (a target you can run locally), `ci` (a CI step with
no local target) and `prep` (a prerequisite that prepares a gate).

Every `sha` is a commit of this repository - the test asks `git cat-file`, so a
plausible-looking incident cannot be invented - and `prevents` states what that
commit actually paid for, not a theory about what could go wrong.
"""

from __future__ import annotations

from dataclasses import dataclass

# classify_run() returns this for a CI step that is declared setup, never a gate.


@dataclass(frozen=True)
class Gate:
    """One thing that can be red: the call it changes, what it proves, how to fix it."""

    id: str
    kind: str  # "make" | "ci" | "prep"
    decision: str  # one sentence, imperative: the call a person makes differently
    proves: str  # one line: what a green run proves
    cost: str  # one line: roughly how long, warm or cold
    when: str  # one line: when it runs
    sha: str  # a real commit of this repository that paid for the gate
    prevents: str  # the failure that commit paid for
    causes: tuple[str, ...]  # common false causes: what usually fools you
    fix: str  # the smallest honest fix
    reproduce: str  # the exact command that shows the red locally
    # (code, what it means) only where the rc is overloaded; empty for plain red/green.
    exits: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class Retire:
    """A gate that can only name a decision someone else makes: the owner's delete list.

    Declared here, never deleted here. A blank `decision` is a question nobody has
    looked at; this is the answer "nothing of its own", with what keeping it costs,
    so the audit can be green today while the list stays printed until someone acts.
    """

    id: str  # a gate id `GATES` holds
    why: str  # why the call belongs to another gate, in one sentence
    cost: str  # lines + tests + files to keep, measured, and what deletion would break


# The exit contract of every gate that runs through the observer (run_core.py: child 0 +
# green verdict -> 0; child 0 + any other verdict -> 2; otherwise the child's own code).
# One owner: `observe`, `test-visible`, `verify-fast` and `verify-full` all cite this.
OBSERVED_EXITS: tuple[tuple[str, str], ...] = (
    ("0", "nothing failed, and the observation is trustworthy"),
    ("1", "a test failed (the runner's own exit code, preserved)"),
    (
        "2",
        "no evidence: the child passed but the observation is untrustworthy, or the "
        "observer could not measure - read it as no evidence, never as a pass",
    ),
)

GATES: tuple[Gate, ...] = (
    Gate(
        id="selftest",
        kind="make",
        decision=(
            "paste this page in a pull request body and call the instrument set integrated — or, "
            "when one row is red, fix that instrument before landing anything else"
        ),
        proves=(
            "every registered instrument answers a valid input, refuses an invalid one, and is "
            "named by an invoker; and every `harness/` entry point appears in the manifest, so an "
            "instrument cannot land unregistered"
        ),
        cost=(
            "2 s warm for the four rows on this base; the budget is 90 s and a row over its own "
            "timeout is a finding, never a skip"
        ),
        when="before opening a PR: the body pastes this page (SELFHOSTING.md rule 4)",
        sha="3d4791e55",
        prevents=(
            "`capacity-report` printed `—` with exit 0 for hours, `make reds` did not run and "
            "`scorecard` crashed on a JSON null: six of six instruments were invoked by nothing, "
            "and a blind review rather than a gate found it"
        ),
        causes=(
            "a dirty tree: exit 2 is the gate refusing to vouch for what it did not measure, not "
            "a red — commit or `git stash`, then re-run",
            "an invoker that only the manifest names: a row needs a real hit in `Makefile`, "
            "`harness/harness.toml` or `.github/workflows/`, or `invoker = \"manual: <who>\"`",
            "a new `harness/*/` command file with no row: `UNREGISTERED (new)` is the registration "
            "red, and the fix is a manifest row or a `[[registered]]` line carrying its `why`",
        ),
        fix=(
            "the red's own line names the input: `make selftest ARGS=--only <name>` runs that row "
            "alone in under a second"
        ),
        reproduce="make selftest",
        exits=(
            ("0", "every row answered, refused and was invoked"),
            ("1", "an answer, a refusal, an invoker or a registration failed; the red line says which"),
            ("2", "dirty tree: nothing was measured"),
        ),
    ),
    Gate(
        id="verify-fast",
        kind="make",
        decision="open a pull request, or find the one red of five checks in the same minutes",
        proves=(
            "static checks, import contracts, svelte-check and the fast suite are green, and "
            "every one of those stages ran whatever the one before it said"
        ),
        cost=(
            "a few minutes warm; 3-6 s of that is the compose warm-up. A red static stage no "
            "longer saves the suite: the stage runner runs all of them by design, so a red costs "
            "the suite's minutes. `make verify-static` is the seconds answer"
        ),
        when="before opening a PR; CI runs its parts on every push",
        sha="203937b8",
        prevents=(
            "`make verify-fast` named three test directories and stopped, so "
            "`scripts/tests` ran in no gate at all - 52 tests, including the "
            "tally's own instrument"
        ),
        causes=(
            "a red in a file you never touched: `make verify-static-delta` names the owner",
            "a corpus test times out at its 300 s guard on a cold cache: `make warm-compose`",
            "-x stops at the first red, so a second failure hides behind the first",
            "the run continued past a red stage by design: the last line names every red stage "
            "and the exit is the worst of them (scripts/verify_stages.py owns that rule). A "
            "nested `make` answers 2 for any failed recipe, so exit 2 above may be `static` "
            "rather than the observer's no-evidence - the `stage <label>: exit N` line says which",
        ),
        fix="`make verify-static-changed` first (seconds), then the one red file with -x -q",
        reproduce="make verify-fast",
        exits=OBSERVED_EXITS,
    ),
    Gate(
        id="verify-full",
        kind="make",
        decision="hand the revision to integration, or hear its slow half here first",
        proves="the fast gate plus slow tests, vitest and the browser layer are green",
        cost="tens of minutes; the slow half dominates",
        when="on the final revision before integration",
        sha="4a5ba1e7",
        prevents=(
            "the slow half did not fit a sitting: two monolith nodes over 21 days x 2 "
            "frames became 42 sharded ones, because a suite nobody finishes is a "
            "gate nobody runs"
        ),
        causes=(
            "a red already visible in `make verify-fast`: that is minutes cheaper",
            "a red that only appears with -n auto (order dependence): `make flake-test`",
            "Playwright needs browsers installed: `make setup-browsers`",
        ),
        fix="rerun the red's own file under the same marker before believing it is new",
        reproduce="make verify-full",
        exits=OBSERVED_EXITS,
    ),
    Gate(
        id="verify-static",
        kind="make",
        decision="commit, or fix the file the tool names before anyone else meets it",
        proves="every python file lints, is formatted, type-checks and fits its size budget",
        cost="about a second warm; a cold pyrefly adds roughly twenty",
        when="before every commit; it is the first half of `make verify-fast`",
        sha="f20f41c8",
        prevents=(
            "type errors died in CI instead of locally, because the static checks "
            "lived only inside a gate a lane could not afford to run alone"
        ),
        causes=(
            "the tree is red from another lane's file: `make verify-static-delta` says whose",
            "pyrefly is right about an import a test resolves through a sys.path insert",
            "FILES= was set and only that scoped subset was checked",
        ),
        fix="fix the file the tool names; never add an ignore to silence one",
        reproduce="make verify-static",
    ),
    Gate(
        id="verify-static-changed",
        kind="make",
        decision="start the minutes-long gate, or take the seconds answer for your files",
        proves=(
            "the python files this branch changed are ruff/format/pyrefly clean, no tracked doc "
            "lost a heading against the base, and no page governs code that moved after its "
            "`verified:` date"
        ),
        cost="seconds",
        when="a lane's own loop, before it pays for `make verify-fast`",
        sha="f4ed2e39",
        prevents=(
            "a lane either paid a whole-tree scan to check three files, or ran "
            "nothing and met the type error in CI"
        ),
        causes=(
            "FILES= empty falls back to the repo-wide form and blames other lanes",
            "only files inside the repository are listed: an experiment elsewhere is missed",
            "vulture and the size budgets are skipped here (whole-tree facts)",
            "a doc lost a heading: restore the section, or record the decision with "
            "`--allow <file>:<heading>` (13 Dec: a stale whole-file copy took 46 lines out of "
            "harness/README.md)",
            "a page is past its 14-day window, or governs a path this tree no longer has: "
            "re-read it and set a new `verified:`, or delete it — a page whose code merely "
            "moved is a printed pointer, not this red",
        ),
        fix="pass the files you touched; the bare form derives them and runs the two doc "
        "sweeps either way. A new page's block: `check_doc_freshness.py --add PAGE --governs "
        "PATH`",
        reproduce="make verify-static-changed",
    ),
    Gate(
        id="verify-static-delta",
        kind="make",
        decision="fix this branch, or state that the red was already there and leave it",
        proves="the static checks fail only on failures this tree introduced; not on inherited red",
        cost="about 2.5 s warm: one throwaway checkout and eight checker runs",
        when="whenever the PR gate is red and you need to know whose failure it is",
        sha="9e4ea688",
        prevents=(
            "a false PASS: ruff's colour and OSC-8 escapes defeated the line regex, "
            "so this tool printed '0 failing' while ruff reported 2"
        ),
        causes=(
            "the base ref is stale: `BASE=origin/main` re-reads it",
            "a failure that also exists at the base is reported, not fatal - and not yours",
            "output in a shape no signature knows is invisible until a pattern is added",
        ),
        fix="read the introduced set; a pre-existing red is named and left alone in your pass",
        reproduce="make verify-static-delta BASE=origin/main",
    ),
    Gate(
        id="verify-docs",
        kind="make",
        decision="merge a docs or seam change, or let the next split break a citation",
        proves="seams pass, the tree is scrubbed, citations resolve and harness tests are green",
        cost="tens of seconds",
        when="any change to docs or to a seam; CI's backend job",
        sha="e9984114",
        prevents=(
            "31 doc citations were provably wrong after one night of splits: moved "
            "modules, drifted line ranges, renamed tests, one ADR citing a test that "
            "never existed"
        ),
        causes=(
            "BASE unset resolves to origin's default branch: pass BASE=origin/main",
            "a citation into a gitignored path (harness-local/) is invisible to the check",
            "the scrub flags a home path or hostname you pasted into a log",
        ),
        fix="cite path::symbol, never a line range; the sweep fails the next split",
        reproduce="make verify-docs",
    ),
    Gate(
        id="verify-tally",
        kind="make",
        decision="call the tree green, or read which of the reds are yours",
        proves="each test file's outcome and seconds, every red named NEW or STILL RED",
        cost="the suite's own time, one process per file (JOBS=6, TIMEOUT=600)",
        when="when a full-tree answer is needed and -x must not hide the second failure",
        sha="156cb397",
        prevents=(
            "a lander could not tell which reds were new, so a broken tree and an "
            "inherited one read the same: the tally now diffs reds by test name"
        ),
        causes=(
            "a file past its timeout says KILLED and its process group dies: that is real",
            "the diff baseline is the last full run: without one every red reads as NEW",
            "JOBS=6 oversubscribes a small laptop and inflates every file's seconds",
        ),
        fix="read the NEW RED lines; STILL RED is inherited and out of scope for your pass",
        reproduce="make verify-tally",
    ),
    Gate(
        id="verdict",
        kind="make",
        decision="merge, or name the evidence that is missing",
        proves=(
            "every module this change touches has an executed owner test at this sha, and no"
            " red is absent from the base: the lake's rows, never a suite run by this tool"
        ),
        cost="about 5 s: two cheap gates plus lake queries; it runs no tests",
        when="before merging a change; advisory gates and nightly keep the whole suite exercised",
        sha="a9fd2043",
        prevents=(
            "`make verify-fast` was the merge prerequisite, so six reds at origin/main blocked"
            " lanes whose change was not the cause: 'is the suite green' became 'is this change"
            " evidenced, and did it break anything'"
        ),
        causes=(
            "0 of N owner test(s) executed with a run recorded for this content: run `make"
            " test-visible`, which writes the lake row this gate reads",
            "no lake at this sha (a worktree has none): point TDT_VISIBILITY_HOME at the clone's"
            " runs, or run the observed cut once - this is UNKNOWN, never NOT SAFE",
            "an escalated path (schema, auth, concurrency, composition core, the lake): the gate"
            " cannot answer and names `make verify-fast`, which is the answer, not a failure",
        ),
        fix=(
            "read the NO EVIDENCE FOR lines: each names its module, the remedy, and whether it"
            " may block; the order the block decides in is scripts/verdict_answer.py"
        ),
        reproduce="make verdict",
        exits=(
            ("0", "every touched module had an executed owner test, and no red is new"),
            ("1", "a gap a recorded run left, or a red the base did not have - never absence"),
            (
                "2",
                "unmeasurable: no lake, no run at a qualifying sha, no run recorded for a touched"
                " module, a red with no base run, or an escalated path - never a pass",
            ),
            ("3", "usage error: a mistyped flag, which `make` would otherwise report as 2"),
        ),
    ),
    Gate(
        id="check-sizes",
        kind="make",
        decision="split the module, or add a responsibility to a file already at its limit",
        proves="no file is over its budget, and a file touched above its ceiling got smaller",
        cost="about a second",
        when="inside `make verify-static`; before committing a module that grew",
        sha="9b9ffccc",
        prevents=(
            "22 files were over the hand-written ceiling and the rule lived in "
            "prose - which is how it got to 22"
        ),
        causes=(
            "a new file starts at its ceiling: the budget file needs its entry (`--write`)",
            "generated code and dev probes are exempt by name in the script, not by argument",
            "recorded debt is reported, not failed: read 'named debt', not 'over budget'",
        ),
        fix="split the module into two with one responsibility each; never raise a ceiling",
        reproduce="make check-sizes",
    ),
    Gate(
        id="check-sizes-changed",
        kind="make",
        decision="wait for a green tree, or take the size answer for your files now",
        proves="the size answer for this branch's files, green while the rest of the tree is red",
        cost="about a second",
        when="a lane, right before `make verify-static-changed`",
        sha="0cb10ef5",
        prevents=(
            "a lane either waited on the whole tree's red or read a repo-wide number "
            "as its own; --changed narrows the report and the exit code to its files"
        ),
        causes=(
            "BASE defaults to HEAD: `BASE=origin/main` includes branch commits",
            "--changed is mutually exclusive with --write by design",
            "a file already this large at BASE and not grown is standing debt",
        ),
        fix="read only the `size:` lines whose path is yours",
        reproduce="make check-sizes-changed BASE=origin/main",
    ),
    Gate(
        id="warm-compose",
        kind="prep",
        decision="no call of its own: it fills the cache the corpus gates are timed against",
        proves="the shared compose cache holds the real-day bundles, so corpus tests skip it",
        cost="3-6 s once warm; 388 s cold",
        when=(
            "as an advisory stage of `make verify-fast` (reported, never the reason it is red) "
            "and as the first prerequisite of `make verify-tally`"
        ),
        sha="9c5f9203",
        prevents=(
            "a cold real-day reader costs 388 s against the 300 s per-test guard, so "
            "every corpus test was a false timeout on the first xdist pass"
        ),
        causes=(
            "a killed warm run leaves a partial cache: rerun it, it is cheap once warm",
            "the cache lives in a compose volume, so `docker compose down -v` empties it",
            "a test that rebuilds a day still pays for that day, warm cache or not",
        ),
        fix="run it and read the output; if it is slow, the build is the news, not your test",
        reproduce="make warm-compose",
    ),
    Gate(
        id="faces-check",
        kind="make",
        decision="regenerate the faces, or commit cuts the style rows no longer describe",
        proves="the committed font cuts and width tables are what the style's rows state, offline",
        cost="a few seconds",
        when="inside `make verify-fast`; whenever a style row or a font source changes",
        sha="9c387987",
        prevents=(
            "a cut that no longer matches its row: the Mincho subset is built from the "
            "native titles' glyphs, so a new title silently re-cuts the face"
        ),
        causes=(
            "a style row changed without regenerating the cuts: `make faces`",
            "a source glyph the face cannot draw is a refusal by design, not a fallback",
            "a committed cut from another lane is checked against your rows",
        ),
        fix="`make faces`, then let faces-check say whether the regenerated files match",
        reproduce="make faces-check",
    ),
    Gate(
        id="drills",
        kind="make",
        decision="trust the stated fallback, or find out it errors where it promised to skip",
        proves="each stated fallback holds under an injected fault: corpus, models, knob, DB",
        cost="about 14 s; D4 needs a reachable Postgres",
        when="by hand, nightly, and CI's backend job with D1,D2,D4",
        sha="2a736e08",
        prevents=(
            "a fallback that was only prose: absent corpus must skip cleanly with "
            "reasons, absent models must read model_absent and not over_budget"
        ),
        causes=(
            "D4 needs a database: without one the drill fails and the code is innocent",
            "env -i strips TDT_*, so a knob read through conftest looks inert (a finding)",
            "a drill asserts the stated fallback; a deliberate change means editing the drill",
        ),
        fix="read the assertion: it names the exact code it expects, e.g. model_absent",
        reproduce="make drills",
    ),
    Gate(
        id="test-env-stripped",
        kind="make",
        decision="ship a test that needs your shell, or one that skips with a reason",
        proves="the env-sensitive subset behaves with no inherited environment: skip, never error",
        cost="under a minute, corpus-absent segment included",
        when="CI's env-matrix job; after touching code that reads MATTE_*, TDT_* or DATABASE_URL",
        sha="089a136a",
        prevents=(
            "code that reads the developer's environment passed on one machine and "
            "skipped or errored differently on another, with nothing to show which"
        ),
        causes=(
            "only PATH and HOME survive env -i: a knob you need belongs in the recipe",
            "the corpus knobs point at NONEXISTENT paths by design, so corpus tests skip",
            "a test that reads .env through app config fails here, and is right to",
        ),
        fix="make the environment read explicit and optional; a gated test skips with a reason",
        reproduce="make test-env-stripped",
    ),
    Gate(
        id="docs-drift",
        kind="make",
        decision="commit the route change with its client, or break every consumer's types",
        proves="the committed openapi.json and generated TS client are what regeneration produces",
        cost="regeneration plus a pinned npx fetch; CI bounds it at 240 s",
        when="CI's backend job, and the `verify` workflow",
        sha="64e2e517",
        prevents=(
            "a schema change without its client: the drift check exists because the "
            "generated tree was committed by hand with nothing comparing it to the app"
        ),
        causes=(
            "the npx fetch of openapi-typescript did not finish in 240 s: a timeout, not drift",
            "a route changed without `make docs-openapi`",
            "regeneration rewrote unrelated lines: read `git diff` before committing",
        ),
        fix="run `make docs-openapi` and commit the regenerated files with the route change",
        reproduce="make docs-drift",
    ),
    Gate(
        id="docs-openapi",
        kind="prep",
        decision="no call of its own: it regenerates what `docs-drift` compares",
        proves="the schema and client are regenerated from the app, offline, with a dead DB URL",
        cost="seconds plus the pinned npx fetch",
        when="as the fix for `docs-drift`, whose prerequisite it is",
        sha="64e2e517",
        prevents=(
            "a generated client nobody could reproduce: exporting builds the app with "
            "a dead DB URL, so the schema needs no database and no network"
        ),
        causes=(
            "the npx pin needs the network once",
            "an import error in the app surfaces as an export failure, not a schema bug",
            "the export writes openapi.json in the repo root, where docs-drift reads it",
        ),
        fix="fix the import, then regenerate; never hand-edit the generated client",
        reproduce="make docs-openapi",
    ),
    Gate(
        id="ci-audit",
        kind="ci",
        decision="bump the node package tonight, or record the dated exception you accepted",
        proves="no high-severity advisory in the locked node tree",
        cost="about 30 s in the good case, bounded at 120 s",
        when="nightly audit job, off the per-push path",
        sha="4c899c36",
        prevents=(
            "the step was 30 s of every frontend run and five minutes of dead time "
            "when the advisory endpoint was down, red for a reason unrelated to the diff"
        ),
        causes=(
            "the advisory endpoint did not answer in 120 s: the step warns, it does not fail",
            "an advisory with no fix yet: that needs a dated exception with an owner",
            "a lockfile edit without `npm ci`: the audit reads the installed tree",
        ),
        fix="bump the package in the lockfile, or record a dated exception naming the CVE",
        reproduce="cd frontend && npm audit --audit-level=high",
    ),
    Gate(
        id="ci-pip-audit",
        kind="ci",
        decision="bump the python pin, or record the dated exception naming the CVE",
        proves="no known CVE in the locked, hashed python export",
        cost="seconds after the export",
        when="CI's backend job, every push; and the nightly `deps` job, against tonight's lock",
        sha="6fe6323a",
        prevents=(
            "a vulnerable locked dependency shipped because nothing audited the "
            "export the environment actually installs"
        ),
        causes=(
            "`uv export` emits a `-e .` line: --no-emit-project drops it",
            "an advisory with no fixed release is a dated exception, never a green",
            "auditing the venv instead of the export hides a transitive pin",
        ),
        fix="bump the pin in uv.lock (`uv add <pkg>`), or add the dated exception",
        reproduce=(
            "uv export --frozen --no-emit-project > /tmp/reqs.txt "
            "&& uv run pip-audit --disable-pip -r /tmp/reqs.txt"
        ),
    ),
    Gate(
        id="ci-schemathesis",
        kind="ci",
        decision="declare the response model, or ship a contract that promises nothing",
        proves="the published contract survives fuzzing on the curated ops, against a baseline",
        cost="minutes, nightly",
        when="nightly job `schemathesis`",
        sha="682d87b6",
        prevents=(
            "a declared response model that did not match the wire: list_editions "
            "declared `{}`, which made it unfuzzable, and fuzzing is what showed it"
        ),
        causes=(
            "the scratch database needs provisioning, and the cookie its own process",
            "a new failure is real: fix it, or add it to the baseline with a reason",
            "the seed is daily, so a failure may need that seed to reproduce",
        ),
        fix="declare the response model the handler returns, then regenerate openapi.json",
        reproduce="uv run schemathesis run openapi.json --app harness.tests.schemathesis_app:app",
    ),
    Gate(
        id="ci-vulture-triage",
        kind="ci",
        decision="delete the dead code, or extend the baseline that says it stays",
        proves="no dead code new against backend/vulture_baseline.txt at 60% confidence",
        cost="a seconds-long scan",
        when="nightly, in its own job so a fast scan cannot extend coverage's critical path",
        sha="7137ab15",
        prevents=(
            "new dead code could sit unnoticed: @60 is too noisy to gate PRs (about "
            "30% precision, 485 findings), so only findings new to the baseline are red"
        ),
        causes=(
            "@100 already gates verify-static: this ratchet is the @60 triage feed",
            "removals are notices, never failures - a shrinking baseline is welcome",
            "half of a spike you deleted is a new finding, and it is yours",
        ),
        fix="delete the dead code and regenerate the baseline; the @100 whitelist is for @100",
        reproduce="uv run vulture backend/app backend/vulture_whitelist.py --min-confidence 60",
    ),
    Gate(
        id="ci-deptry",
        kind="ci",
        decision="declare the package you import, or keep a set no environment reproduces",
        proves=(
            "no module in backend/app or plugins/ imports a package the dependency "
            "sets do not declare, and no declared dependency goes unimported"
        ),
        cost="seconds: ~700 files, static",
        when="nightly job `deps`",
        sha="2bafebec",
        prevents=(
            "backend/app has imported `starlette` directly since this commit: it "
            "arrives only because FastAPI happens to depend on it, so a FastAPI "
            "upgrade could take away a module the product imports - the same class "
            "covers `dotenv` (through pydantic-settings) and `numpy` (through "
            "onnxruntime), neither declared"
        ),
        causes=(
            "a NEW module in a DEP003 line is an undeclared direct import: "
            "declare it, or import it through its parent",
            "the [tool.deptry] ignore list is per module, so a second finding on a "
            "module already listed is invisible until its entry is removed",
            "scripts/ and harness/bin/ are out of scope on purpose: they import "
            "siblings by bare name, which DEP001 reads as 'missing'",
        ),
        fix=(
            "declare the package in [project].dependencies and delete its "
            "per_rule_ignores entry; never add a module to that list to make a night green"
        ),
        reproduce="uv run deptry backend/app plugins",
    ),
    Gate(
        id="sabotage",
        kind="make",
        decision="trust this guard, or write the mutation it lacks",
        proves=(
            "every guard in the catalogue still fails when its own subject is broken, "
            "for its own reason string, and goes green again byte-identical"
        ),
        cost="~38 s warm here, 15/15 guards, one gate command each",
        when="nightly job `guards`, in a detached worktree of the night's revision",
        sha="f2f7018c",
        prevents=(
            "a guard that cannot fail: an assertion weakened to whatever the code does "
            "stays green in its own gate forever, and only a mutation tells that apart "
            "from a guard that proves something"
        ),
        causes=(
            "a mutation is a real edit: run it in your own worktree, "
            "never in a checkout another step shares",
            "an UNPROVABLE row is presented, not failed: a guard needing a new "
            "directory (the layer list, the empty features/) cannot be mutated in place",
            "a red naming a reason string means the guard's message moved, "
            "not that the product broke",
        ),
        fix=(
            "restore the assertion the mutation removed, so the guard fails for its own "
            "reason string; `--only NAME` runs one entry"
        ),
        reproduce="make sabotage",
    ),
    Gate(
        id="flake-test",
        kind="make",
        decision="quote a sweep's stability, or say the detector cannot tell stable from flake",
        proves=(
            "the flake hunt still measures: its classifier is patched to 'never unstable' "
            "and 'always unstable' and both go red, then a 50/50 coin is flagged beside a "
            "deterministic file that must not be"
        ),
        cost="~4 s bare (`--selftest`); a sweep is RUNS x files and belongs under memguard",
        when="nightly job `guards`; and before any sweep you intend to quote",
        sha="76eb9b5d",
        prevents=(
            "a hunt that returned 0 always: 'no node varied' and 'the detector never "
            "looked' printed the same green, and two wrongness classes (a junit with "
            "zero cases, importlib classnames) were only found by running it"
        ),
        causes=(
            "exit 2 is 'measured nothing', never a pass - read it before believing a green sweep",
            "a DBT sweep needs a database server; bare `make flake-test` "
            "is the selftest and needs none",
            "1 means a node varied, 3 means the selftest failed: an overloaded rc "
            "read backwards sends you hunting a flake that is not there",
        ),
        fix=(
            "fix the classifier the selftest patches, never the coin: a selftest red means "
            "the detector cannot tell stable from unstable"
        ),
        reproduce="make flake-test",
    ),
    Gate(
        id="ci-e2e",
        kind="ci",
        decision="merge a surface change, or hear about the broken flow from the owner",
        proves="one browser flow per surface passes in the smoke subset; the full suite at night",
        cost="minutes for the smoke subset; the full suite much longer",
        when="`verify` on every push (smoke), nightly (full)",
        sha="b3e213c9",
        prevents=(
            "the browser layer was the only test layer with no CI presence: docs "
            "promised a @smoke subset on PRs, no Playwright step existed, and the "
            "config's CI branch was dead code"
        ),
        causes=(
            "browsers are not installed: `make setup-browsers`",
            "the server the config expects is not the one you started: read the failure's URL",
            "an untagged flow is not in the smoke subset: tag it @smoke",
        ),
        fix="run the failing spec by name and read the screenshot the run leaves behind",
        reproduce="cd frontend && npm run test:e2e:smoke",
    ),
    Gate(
        id="ci-zizmor",
        kind="ci",
        decision="pin the action at a sha, or keep a step that can change under you",
        proves="the workflow files pass zizmor: impostor commits, ref mismatches, unpinned uses",
        cost="seconds after an online fetch",
        when="`verify` workflow's security job",
        sha="e0232362",
        prevents=(
            "the linter read the workflow blind: `uvx zizmor` without a version and "
            "without GH_TOKEN cannot run the online audits (impostor commits, ref "
            "mismatches), and both landed in the commit that repaired CI run #1"
        ),
        causes=(
            "an online audit needs GH_TOKEN: offline runs report fewer findings, not none",
            "unpinned-uses wants a full commit sha, or an ignore comment with a reason",
            "the pinned zizmor version is the contract: a new upstream audit shows here",
        ),
        fix="pin the action at a commit sha, or record the ignore comment the audit names",
        reproduce="uvx zizmor@1.30.1 .github/workflows",
    ),
    Gate(
        id="ci-docker-boot",
        kind="ci",
        decision="believe the app boots from compose, or find out at deploy",
        proves="the compose app profile builds, the api answers /readyz, and the smoke passes",
        cost="minutes, dominated by a cold image build",
        when="`verify` workflow's docker-boot job",
        sha="8453bc9d",
        prevents=(
            "self-hosting broke while the python tests stayed green: the web form "
            "origin and the worker's storage path only fail inside compose"
        ),
        causes=(
            "the api reaches postgres by service name inside compose, never localhost",
            "/readyz waits 120 s (60 tries of 2 s), and a cold migration uses most of it",
            "a stale image: rebuild with --build",
        ),
        fix="read the job's Stack logs step, then run the smoke script on a booted stack",
        reproduce="./scripts/docker-smoke.sh",
    ),
    Gate(
        id="test-visible",
        kind="make",
        decision="quote a verdict from the exit code, or from the run that says what ran",
        proves=(
            "the verify-fast pytest command ran through the observer, and the recorded run "
            "says the same thing the exit code does"
        ),
        cost="verify-fast's pytest cost plus a few seconds of observer bookkeeping",
        when="opt-in and non-gating: when you want evidence from a run, not a verdict",
        sha="41ff7e38",
        prevents=(
            "an observed run a reader could not tell from a verdict: the lane keeps the "
            "child's exit code, so 2 is the observer's 'no evidence', never a pass"
        ),
        causes=(
            "rc 2 read as 'the tests passed': it means they passed and the observation is "
            "not evidence",
            "TDT_VISIBILITY_HOME pointed elsewhere, so the run landed in a lake nobody reads",
            "a killed or timed-out child: that run is unknown, not green",
        ),
        fix=(
            "read the run, not the log: `uv run python harness/bin/observe show current` "
            "names the verdict and the counts; fix the red it names, then re-run"
        ),
        reproduce="make test-visible",
        exits=OBSERVED_EXITS,
    ),
    Gate(
        id="observe",
        kind="tool",
        decision="report green or red from one number, or re-run when rc 2 means no evidence",
        proves=(
            "one run of a command is recorded - manifest, summary, events, native report - "
            "and its exit code is its verdict"
        ),
        cost="a few seconds on top of the wrapped command",
        when="every `make verify-fast`, `make test-visible` and CI suite run goes through it",
        sha="4975fe0a",
        prevents=(
            "a green suite that read as unknown rc=2 five different ways - the [server] "
            "project prefix, it.each templates, JSON-escaped titles, a trailing %s and "
            "collapsed titles - so a trustworthy run looked untrustworthy"
        ),
        causes=(
            "rc 2 assumed to mean one thing: it means three here, and `make explain` lists them",
            "the child's nonzero rc read as 'the run failed to record' - both can happen at once",
            "`observe show` with no CURRENT run: no observed run yet in this home, not a bug",
        ),
        fix=(
            "trust the pair, not the number: `observe show <run>` prints verdict and counts; "
            "rc 2 means no evidence, so re-run before you report green or red"
        ),
        reproduce="make test-visible, then: uv run python harness/bin/observe show current",
        exits=(
            *OBSERVED_EXITS,
            (
                "other",
                "the child's own exit code, preserved - pytest 5 = no tests collected; a "
                "child's own 2 (interrupted) lands on the observer's 2",
            ),
        ),
    ),
    Gate(
        id="docs-validate",
        kind="make",
        decision=(
            "fix the preset or the starter the test names, or widen the catalog on purpose "
            "with a test that states the new entry"
        ),
        proves=(
            "the tests that validate the onboarding catalog's starters and the paper presets pass"
        ),
        cost="about a second warm: two test files, 11 tests",
        when="inside `make docs`, and after a starter, a preset or a schedule default changes",
        sha="ca199ef0",
        prevents=(
            "`docs-validate` called two validators that never landed, so the target validated "
            "nothing and still read as a gate; ca199ef0 pointed it at the two tests that check "
            "the presets"
        ),
        causes=(
            "the recipe's first three lines are the comment about those dead validators: the "
            "target runs two test files and nothing else",
            "a preset that no longer validates is a schema change (backend/app/core/papers.py), "
            "not a test to relax",
            "`make docs` runs docs-openapi first, which rewrites openapi.json and the "
            "TypeScript client before this runs",
        ),
        fix="fix the preset in backend/app/core/papers.py, or the starter the failing test names",
        reproduce="make docs-validate",
    ),
    Gate(
        id="mttc",
        kind="make",
        decision=(
            "quote the mean time to cause as a fact about this suite, or say the history is "
            "too thin to quote and keep feeding the lake"
        ),
        proves=(
            "the lake holds enough history for the mean time to cause to be a measurement: exit 0 "
            "only at MIN_RUNS runs and MIN_EPISODES resolved episodes"
        ),
        cost="under a second: four queries over .cache/tdt-visibility/visibility.duckdb",
        when="when the suite's response to a red is the question; no CI job runs it",
        sha="63e799ee",
        prevents=(
            "a thin lake read as a fast fix: 63e799ee made UNKNOWN an answer of its own, because "
            "ten runs and zero resolved episodes is not a history of response time"
        ),
        causes=(
            "a fresh worktree has no lake: .cache/tdt-visibility/visibility.duckdb is absent and "
            "exit 2 means nothing was measured, never zero time to cause",
            "exit 3 is thin history, not a defect in the tree: the honest sentence is 'unknown', "
            "so do not change code for it",
            "make turns any failing recipe into 2, so the recipe reprints the tool's own code on "
            "its last line: read that line, not make's",
        ),
        fix=(
            "feed the lake: `make test-visible`, then `make visibility-ingest`; the floors are "
            "MIN_RUNS and MIN_EPISODES in "
            "harness/bin/tdt_test_visibility/reports_sql/attribution.py"
        ),
        reproduce="make mttc",
        exits=(
            ("0", "a measured report: enough runs and resolved episodes for a median"),
            ("3", "UNKNOWN - insufficient history; the page still prints, the medians blank"),
            ("2", "measured nothing: no lake file, or a lake holding no run"),
            ("1", "a broken lake: the file exists and the query raised"),
        ),
    ),
    Gate(
        id="reel-tests",
        kind="make",
        decision=(
            "fix the reel code the failing test names, or leave the slow page shots to "
            "verify-full and trust the 92 fast ones"
        ),
        proves="the edition reel's own 99 tests pass: 92 fast ones and 7 marked slow",
        cost=(
            "about 15 s for the 92 fast tests; each page shot adds a cold compose and a browser "
            "(its subprocess timeout is 420 s)"
        ),
        when=(
            "the fast 92 run inside `make verify-fast` via REEL_TESTS; all 99 in `make verify-full`"
        ),
        sha="4fd41bd0",
        prevents=(
            "the reel would have had no gate of its own: 4fd41bd0 added the package, its two "
            "falsifier files and a target in one commit, because no other gate named them"
        ),
        causes=(
            "the bare target runs the `slow` marks too: on a cold cache it spends minutes in "
            "scripts/edition_reel/tests/test_page_shots.py, which is a compose, not a deadlock",
            "a page shot needs a browser subprocess, so its hang is that test's 420 s timeout",
            "verify-fast already runs the fast part: a red there costs seconds instead of minutes",
        ),
        fix=(
            "fix the reel file the failing test names - plan_diff, verdict_draft or reel.py "
            "under scripts/edition_reel/ - and for a red only the slow marks show, run "
            "`make verify-full`"
        ),
        reproduce="make reel-tests",
    ),
    Gate(
        id="test-value",
        kind="make",
        decision=(
            "keep a test the table marks unproven, or delete it - and only when all four "
            "signals were read"
        ),
        proves=(
            "all four signals were read - kill map, defect corpus, reason codes, cost - and every "
            "test's class names the rule that put it there"
        ),
        cost="seconds when the caches exist; a kill map costs one `make mutation-score` per module",
        when="before deleting a test, or when pruning the suite",
        sha="40e8085d",
        prevents=(
            "two flattering numbers: a probe without --keep-kills made every kill look unique, "
            "and crediting a kill to a whole file blurred 740 of 930 rows (40e8085d)"
        ),
        causes=(
            "no kill map: exit 2 names the signal and the command that builds one - absence is "
            "not zero",
            "the defect corpus is scripts/defect_corpus.json, written by "
            "`make defect-replay ARGS='--sample N --corpus scripts/defect_corpus.json'`",
            "an unmeasured test prints unmeasured: 'unproven' is not 'cheap', and never a "
            "reason to delete one",
        ),
        fix=(
            "build the signal it names (`--kill-map <module>`) and run again; the corpus it "
            "reads is scripts/defect_corpus.json, and an absent signal is never a zero"
        ),
        reproduce="make test-value",
    ),
)

# The shapes that only restate the tool: a decision that opens this way is the gate's own
# name said again, which is the failure the `decision` field exists to catch. Data, not a
# regex in the renderer, because the next weak entry a reader meets belongs here as a line.
RESTATEMENTS: tuple[str, ...] = (
    r"^(check|verify|confirm|ensure) (whether|that)\b",
    r"^(see|find out) (whether|if) (it|this|that|the (tool|gate|check|command))\b",
    r"^(run|use) (it|this|the (tool|gate|check|command))\b",
)

# The owner's delete list: entries whose call belongs to another gate, so the honest
# sentence is "nothing of my own". Ranked by cost to keep, highest first. Both are
# prerequisites the census re-derives, so deleting one means changing what depends on it
# - which is why they are listed rather than removed (2026-12-14, the decision census).
RETIRE: tuple[Retire, ...] = (
    Retire(
        id="docs-openapi",
        why="a prerequisite: regenerating is how `docs-drift`'s call is carried out",
        cost=(
            "20 catalogue lines; 4 files name it (1 test, 1 app module, the Makefile, the "
            "decision log); deleting the target breaks `docs-drift`'s fix line"
        ),
    ),
    Retire(
        id="warm-compose",
        why="a prerequisite: it times nothing itself, it fills what the corpus gates measure",
        cost=(
            "20 catalogue lines; 2 files name it (the Makefile, the decision log), no test; "
            "deleting the target breaks `verify-fast` and `verify-tally`"
        ),
    ),
)


# Exit codes a reader meets here. `2` means three different things in this repository,
# so a reader who assumes one meaning mis-reads the other two; the cold-start trial that
# prompted these rows met all three and this tool stated none of them.
EXIT_CODES: tuple[tuple[str, str], ...] = (
    (
        "make explain",
        "0 explained; 1 a saved log with no known signature; 2 the id is unknown; 3 the "
        "catalogue's census failed: a gate cannot name the decision it changes",
    ),
    (
        "observe run",
        "0 green; 1 a test failed; 2 the tests passed but the observation is untrustworthy - "
        "read it as no evidence; other child codes pass through (`make explain ARGS=observe`)",
    ),
    ("make flake-test", "2 the sweep measured nothing, which is not a pass"),
)
