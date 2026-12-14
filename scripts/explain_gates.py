"""The gate catalogue: every fact `make explain` states, in one place.

`make explain` answers one question a newcomer asks in the first hour: *this
thing is red - what is it for, and what do I do?* The facts live here; the
rendering lives in `scripts/explain.py` and holds no copy of them.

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
  `STEP_RULES` below as either a gate (an id with an entry here) or `setup`
  with the reason it is not a gate.

So `kind` is one of `make` (a target you can run locally), `ci` (a CI step with
no local target) and `prep` (a prerequisite that prepares a gate).

Every `sha` is a commit of this repository - the test asks `git cat-file`, so a
plausible-looking incident cannot be invented - and `prevents` states what that
commit actually paid for, not a theory about what could go wrong.
"""

from __future__ import annotations

from dataclasses import dataclass

# classify_run() returns this for a CI step that is declared setup, never a gate.
SETUP = "setup"


@dataclass(frozen=True)
class Gate:
    """One thing that can be red: what it proves, what it costs, how to fix it."""

    id: str
    kind: str  # "make" | "ci" | "prep"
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
class Signature:
    """A line shape in a saved log that identifies one gate's failure."""

    id: str  # rule id, what `make explain <id>` accepts
    gate: str  # the gate the signature belongs to
    rank: int  # 1 = worst; scan_log() prints lower ranks first
    pattern: str  # regex over the escape-stripped log; a `code` group names one match
    proves: str  # one line for the --from-log output
    unit: str = "line"  # what one distinct match is called when the log names it


@dataclass(frozen=True)
class StepRule:
    """How one family of CI `run:` commands is classified."""

    pattern: str  # regex searched in the whitespace-flattened run text
    result: str  # a gate id, or SETUP
    reason: str  # why it is that gate, or why it is only setup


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
        id="verify-fast",
        kind="make",
        proves="static checks, import contracts, svelte-check and the fast suite are green",
        cost="a few minutes warm; 3-6 s of that is the compose warm-up",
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
        ),
        fix="`make verify-static-changed` first (seconds), then the one red file with -x -q",
        reproduce="make verify-fast",
        exits=OBSERVED_EXITS,
    ),
    Gate(
        id="verify-full",
        kind="make",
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
        proves=(
            "the python files this branch changed are ruff/format/pyrefly clean, and no tracked "
            "doc lost a heading against the base"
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
        ),
        fix="pass the files you touched; the bare form derives them and runs the doc-heading "
        "check either way",
        reproduce="make verify-static-changed",
    ),
    Gate(
        id="verify-static-delta",
        kind="make",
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
        id="check-sizes",
        kind="make",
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
        proves="the shared compose cache holds the real-day bundles, so corpus tests skip it",
        cost="3-6 s once warm; 388 s cold",
        when="as the first prerequisite of `make verify-fast` and `make verify-tally`",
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
)

# Exit codes a reader meets here. `2` means three different things in this repository,
# so a reader who assumes one meaning mis-reads the other two; the cold-start trial that
# prompted these rows met all three and this tool stated none of them.
EXIT_CODES: tuple[tuple[str, str], ...] = (
    ("make explain", "0 explained; 1 a saved log with no known signature; 2 the id is unknown"),
    (
        "observe run",
        "0 green; 1 a test failed; 2 the tests passed but the observation is untrustworthy - "
        "read it as no evidence; other child codes pass through (`make explain ARGS=observe`)",
    ),
    ("make flake-test", "2 the sweep measured nothing, which is not a pass"),
)


# The lines a saved log carries. Ranks say what to read first: a static error
# masks everything after it (the tests never ran), so the static rules are 1-4,
# the size budget 5, then the test layers. A log with two reds shows both, worst
# first.
SIGNATURES: tuple[Signature, ...] = (
    Signature(
        id="ruff-error",
        gate="verify-static",
        rank=1,
        pattern=r"(?m)^(?P<code>[A-Z]{1,4}\d{3,5})\b",
        proves="a ruff rule fired; the code starts the line once colour is stripped",
        unit="code",
    ),
    Signature(
        id="ruff-format",
        gate="verify-static",
        rank=2,
        pattern=r"(?m)^(?:unformatted: File would be reformatted|Would reformat: )",
        proves="ruff format --check found a file it would rewrite",
    ),
    Signature(
        id="pyrefly-error",
        gate="verify-static",
        rank=3,
        pattern=r"(?m)^(?:ERROR|WARNING) .*\[(?P<code>[a-z][a-z0-9-]+)\]",
        proves="pyrefly named a type error, with its rule in brackets",
        unit="rule",
    ),
    Signature(
        id="vulture-dead-code",
        gate="verify-static",
        rank=4,
        pattern=(
            r"(?m)^(?P<code>\S+\.py:\d+): unused "
            r"(?:function|variable|import|parameter|class|method) "
        ),
        proves="vulture at 100% found code no path can reach",
        unit="location",
    ),
    Signature(
        id="size-budget",
        gate="check-sizes",
        rank=5,
        pattern=r"(?m)^size: (?P<code>\S+\.py): \d+ lines, ",
        proves="a file is over its recorded line budget",
        unit="file",
    ),
    Signature(
        id="pytest-failed",
        gate="verify-fast",
        rank=6,
        pattern=r"(?m)^FAILED (?P<code>\S+\.py)",
        proves="pytest's short summary named a failing test",
        unit="file",
    ),
    Signature(
        id="vitest-failed",
        gate="verify-full",
        rank=7,
        pattern=r"(?m)^\s*FAIL\s+(?:\|[a-z]+\|\s+)?(?P<code>\S+\.test\.ts)",
        proves="vitest named a failing test file",
        unit="file",
    ),
)


# Every CI step's `run:` text, classified. First match wins, so the specific
# gate rules precede the generic setup families. A step that matches nothing is
# unclassified by design: the census test goes red and names it, which is how a
# future `bandit`/`deptry` step gets a decision instead of a silent pass.
STEP_RULES: tuple[StepRule, ...] = (
    StepRule(r"\bobserve run\b.*\bpytest\b", "verify-fast", "the fast suite under the observer"),
    StepRule(
        r"\bobserve run\b.*\bvitest\b", "verify-full", "the frontend suite under the observer"
    ),
    StepRule(r"\bmake drills\b", "drills", "the drill target, run from CI"),
    StepRule(r"scripts/run_drills\.py", "drills", "the drill script, run from CI"),
    StepRule(r"\bmake docs-drift\b", "docs-drift", "the drift target, run from CI"),
    StepRule(r"\bmake test-env-stripped\b", "test-env-stripped", "the env-stripped target"),
    # Before the generic `uv sync` rule: the sabotage step syncs inside the
    # detached worktree it mutates, and its gate is the mutation, not the install.
    StepRule(r"\bmake sabotage\b", "sabotage", "the sabotage target, run from CI in a worktree"),
    StepRule(r"\bmake flake-test\b", "flake-test", "the flake hunt's --selftest, run from CI"),
    StepRule(r"\bdeptry\b", "ci-deptry", "the dependency-declaration check"),
    StepRule(r"\bpip-audit\b", "ci-pip-audit", "the python advisory gate"),
    StepRule(r"\bschemathesis run\b", "ci-schemathesis", "the contract fuzzer"),
    StepRule(
        r"\bschemathesis_app\b",
        SETUP,
        "provisions, mints and drops the scratch database and cookie the fuzz step needs",
    ),
    StepRule(r"--min-confidence 60", "ci-vulture-triage", "the dead-code ratchet"),
    StepRule(r"\bzizmor@", "ci-zizmor", "the workflow linter"),
    StepRule(r"docker compose --profile app up", "ci-docker-boot", "the stack the smoke grades"),
    StepRule(r"scripts/docker-smoke\.sh", "ci-docker-boot", "the smoke script itself"),
    StepRule(r"docker compose --profile app logs", SETUP, "failure evidence: ignores its own rc"),
    StepRule(r"npm run test:e2e", "ci-e2e", "the browser suite"),
    StepRule(r"npm run check\b", "verify-fast", "svelte-check, verify-fast's frontend half"),
    StepRule(r"\bnpm audit\b", "ci-audit", "the node advisory gate"),
    StepRule(r"\bruff check \.", "verify-fast", "CI spells out verify-fast's python half"),
    StepRule(r"harness\.py check --fail-on-seam", "verify-docs", "verify-docs' first line"),
    StepRule(r"\bnpm ci\b", SETUP, "installs the locked node tree"),
    StepRule(r"npx playwright install", SETUP, "downloads the browsers the e2e steps drive"),
    StepRule(r"\buv sync\b", SETUP, "installs the locked python environment"),
    StepRule(r"CREATE DATABASE", SETUP, "creates the disposable test database"),
    StepRule(r"scripts/migrate\.py", SETUP, "applies migrations to the disposable database"),
    StepRule(
        r"\bobserve (?:ingest|report|affected|pr-comment)\b",
        SETUP,
        "the visibility lake: reports, ingestion, PR comments; a report never judges",
    ),
    StepRule(
        r"visibility\.duckdb|\bgh api\b|\bgh run download\b",
        SETUP,
        "lake housekeeping: finds, downloads, merges and prunes the accumulated lake",
    ),
    StepRule(
        r"PYTHONPATH=harness/bin", SETUP, "computes the selector shadow escapes; writes a row"
    ),
    StepRule(r"^if \[", SETUP, "conditional housekeeping: exits 0 with nothing to do"),
    # The verdict steps used to start `gate_rc=0`; since 13 Dec they start by reading an env var
    # that may be unset, so the old anchor stopped matching and the census named them -- which is
    # the census working. Both shapes are accepted: `gate_rc=` and `gate_rc=$(printenv …)`.
    # No `^` anchor: the step's `run:` starts with a comment explaining why a missing rc fails, so
    # the assignment is on the second line. The old anchored rule stopped matching when that
    # comment was added and the census named both verdict steps -- the census working.
    StepRule(
        r"\bgate_rc=",
        SETUP,
        "re-raises the observed rcs the gate steps wrote; it judges nothing itself",
    ),
    StepRule(
        r"^\s*rc=",
        SETUP,
        "re-raises the observed rcs the gate steps wrote; it judges nothing itself",
    ),
)
