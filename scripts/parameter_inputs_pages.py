"""The parameter proofs for the numbers a *census page* prints: one more row, one more number.

`scripts/parameter_inputs.py` proves the numbers a lane reads off a gate's own output (a size
budget,
a spawn pin, a card row, an impact fan-in). The numbers left unproved tonight were a different
shape: each is printed by a **page** that sweeps a tree — the doc citations, the capacity price,
the claim score, the denominator, the tier census and the scenario corpus's case count — and each
takes the tree it sweeps as a parameter or a path, which is what makes a fixture possible at all.

Every proof here therefore follows the same three steps, and only two edit this checkout: the
instrument with no path argument (`evidence/tier/counts.py` reads `table.tsv` beside itself) and
the corpus (`cases_spawn.py`, because a case is code). Both use `restored`, which asserts
`git status --porcelain` came back:

1. build a fixture tree or register with the number at a predicted value;
2. change **one** input whose effect is predicted — one phantom citation, one more receipt, one
   judged row, one more table row, one more registered proof — and assert the number moved *in
   that direction*;
3. hand the same input back and assert the number returned, which is what separates "the instrument
   responded" from "the fixture drifted".

What these cannot see, in one line: whether the number is **right**. A page can count a phantom
citation it invented and still be wrong about a real one; only a labelled corpus (I4) prices that.

The registry (`harness/parameter_proofs.toml`) names these functions; `scripts/parameter_proofs.py`
runs
them and merges this `PROOFS` with the ones in `parameter_inputs.py`. The split is the 700-line
ceiling
and one responsibility: this module owns the *fixtures a page needs*, that one owns the gate
outputs.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import re
import shutil
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402 - after ROOT
from parameter_inputs import (  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
    ProofFailed,
    restored,  # re-exported
)

CITATIONS = ROOT / "scripts" / "check_doc_citations.py"

#: The citation the census proof invents. It MUST name code that is not there — a phantom that
#: resolves proves nothing — so it is also the one string in this tree that
#: `check_doc_citations.py` is required to flag. Assembled rather than written out because that
#: sweep reads every `.py` outside a directory named `tests`, and this proof is not in one: the
#: `tests/` skip is *positional*, a promise about where code lives, and a split is exactly what
#: breaks such a promise. Built here, the fixture is unreadable to the sweep by construction and
#: stays one string — do not tidy it back into a literal.
PHANTOM = "phonebook" + ".py::lookup"
CAPACITY_REPORT = ROOT / "harness" / "core" / "capacity_report.py"
CLAIMS = ROOT / "harness" / "bin" / "claims.py"
DENOMINATOR = ROOT / "scripts" / "denominator.py"
TIER = ROOT / "evidence" / "tier" / "counts.py"
TIER_TABLE = ROOT / "evidence" / "tier" / "table.tsv"
PARAMETER_MANIFEST = ROOT / "harness" / "parameter_proofs.toml"
SPAWN_CASES = ROOT / "harness" / "scenarios" / "cases_spawn.py"
ESCAPES = ROOT / "scripts" / "escapes.py"
REDS_LEDGER = ROOT / "evidence" / "reds.jsonl"

#: Three runs of 48 trees take 2.4 s measured; this is a lock or a hung child, not a slow disk.
CORPUS_BUDGET_S = 120

#: The one prediction + outcome a claims/denominator fixture carries. Written as data because the
#: register's schema is `harness/bin/claims.py`'s, not this file's, and a fixture that drifts from
#: it must fail on the register's own refusal rather than on a copy of its rules.
PREDICTION = {
    "id": "parameter-proof-1",
    "lane": "parameter-proof",
    "claim": "a fixture claim whose outcome is written beside it",
    "predicted": {"effect": "the score counts one resolved row", "confidence": 0.9},
    "falsifier": "the score counts 0 resolved rows with this register",
    "written": "2026-01-01T00:00Z",
    "expires": "2026-12-31",
}
JUDGEMENT = {
    "outcome_of": "parameter-proof-1",
    "verdict": "held",
    "evidence": "a parameter proof wrote this row into a temp register",
    "judged": "2026-01-02T00:00Z",
}


def _module(path: Path) -> ModuleType:
    """One of this repository's scripts as a module, registered before it runs.

    Registered in `sys.modules` first because these pages declare dataclasses, and a dataclass
    resolves its own annotations through `sys.modules[cls.__module__]` — a module that is only
    local dies with `AttributeError: 'NoneType' object has no attribute '__dict__'`.
    """
    name = f"parameter_page_{path.stem}"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ProofFailed(f"{path} is not importable")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _register(path: Path, *, judged: bool) -> Path:
    """A register with one prediction, and an outcome row when the parameter says so."""
    rows = [PREDICTION] + ([JUDGEMENT] if judged else [])
    path.write_text("".join(f"{json.dumps(row)}\n" for row in rows), encoding="utf-8")
    return path


# --- 1. the doc citation census ---------------------------------------------------------------


def _citation_census(root: Path) -> tuple[int, int]:
    """`(citations read, findings)` — the page's two numbers, from its own `scan` and `seen`."""
    module = _module(CITATIONS)
    return module.seen(root), len(module.scan(root))


def a_phantom_citation_moves_the_doc_census() -> str:
    """`scripts/check_doc_citations.py`: one line citing a file nothing has is one more finding.

    The row stood `unproved` for a night because the honest step was said to be "a `--root` on the
    checker". It does not need one: `scan(root)` and `seen(root)` already take the tree, and the
    CLI is only the default. So the parameter is a line on a page in a temp tree, and the direction
    is
    two numbers at once — the sweep read one more citation and found one.
    """
    root = Path(tempfile.mkdtemp(prefix="parameter-citations-"))
    try:
        (root / "docs").mkdir()
        page = root / "docs" / "page.md"
        page.write_text("# a page\n\nNothing here points at code yet.\n", encoding="utf-8")
        before = _citation_census(root)
        if before != (0, 0):
            raise ProofFailed(f"an empty page gave {before}, not (0, 0): the fixture is wrong")
        page.write_text(f"# a page\n\nFollow `{PHANTOM}` for the rest.\n", encoding="utf-8")
        after = _citation_census(root)
        page.write_text("# a page\n\nNothing here points at code yet.\n", encoding="utf-8")
        back = _citation_census(root)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    if after[0] != 1:
        raise ProofFailed(f"one phantom citation was read as {after[0]} citation(s), not 1")
    if after[1] != 1:
        raise ProofFailed(f"one phantom citation gave {after[1]} finding(s), not 1")
    if back != before:
        raise ProofFailed(f"deleting the line gave {back}, not {before}: the fixture drifted")
    return (
        f"citations read {before[0]} → {after[0]}, findings {before[1]} → {after[1]} "
        f"(`{PHANTOM}`) → 0 restored"
    )


# --- 2. the capacity price ---------------------------------------------------------------------


def _receipt(command: str, *, seconds: float) -> dict[str, object]:
    """One receipts row as the guard writes it: the command, and what wait4 measured."""
    return {
        "cmd": command,
        "seconds": seconds,
        "peak_mb": 120.0 + seconds,
        "cpu_s": seconds * 0.9,
        "children_peak": 40.0,
    }


def _capacity_numbers(receipts: Path) -> tuple[int, int]:
    """`(rows priced, the raw-pytest class's n)` — what `make capacity-report` prints per class."""
    module = _module(CAPACITY_REPORT)
    rows, _unreadable = module.read_rows(receipts)
    page = module.report(rows, runs_dir=receipts.parent)
    pytest_rows = next((group.n for group in page.groups if group.name == "raw pytest"), 0)
    return page.rows, pytest_rows


def a_receipt_moves_the_capacity_price() -> str:
    """`make capacity-report`: one more receipt is one more row, in its class and in the header.

    The page prices command classes from a receipts file, and `--path` is the parameter. Two
    directions,
    because the number a lane acts on is per class *and* the total: a second `pytest` run moves the
    `raw pytest` row's `n` by one, and a `make verify-static` run instead moves the total without
    touching `pytest` — a page that counted every row into every class would pass the first and
    fail the second.
    """
    with tempfile.TemporaryDirectory(prefix="parameter-capacity-") as tmp:
        receipts = Path(tmp) / "receipts.jsonl"
        receipts.write_text(f"{json.dumps(_receipt('pytest -q harness/tests', seconds=2.0))}\n")
        start = _capacity_numbers(receipts)
        if start != (1, 1):
            raise ProofFailed(f"one receipt priced as {start}, not (1 row, 1 pytest): bad fixture")
        receipts.write_text(
            receipts.read_text(encoding="utf-8")
            + f"{json.dumps(_receipt('pytest -q scripts/tests', seconds=3.0))}\n"
        )
        same_class = _capacity_numbers(receipts)
        receipts.write_text(
            receipts.read_text(encoding="utf-8")
            + f"{json.dumps(_receipt('make verify-static', seconds=4.0))}\n"
        )
        other_class = _capacity_numbers(receipts)
    if same_class != (2, 2):
        raise ProofFailed(f"a second pytest receipt priced as {same_class}, not (2, 2)")
    if other_class != (3, 2):
        raise ProofFailed(
            f"a `make verify-static` receipt priced as {other_class}, not (3 rows, 2 pytest): "
            "the class rule is what the number must follow"
        )
    return (
        f"rows {start[0]} → {same_class[0]} → {other_class[0]}, `raw pytest` n {start[1]} → "
        f"{same_class[1]} → {other_class[1]} (a gate row is not a pytest row)"
    )


# --- 3. the claim score ------------------------------------------------------------------------


def _claim_score(register: Path) -> tuple[int, str]:
    """`(resolved rows, the OVERALL line)` — `make claims ARGS=--score --file <register>`."""
    module = _module(CLAIMS)
    page = io.StringIO()
    with contextlib.redirect_stdout(page):
        module.main(["--score", "--file", str(register), "--today", "2026-12-20"])
    text = page.getvalue()
    overall = next(
        (line.strip() for line in text.splitlines() if line.strip().startswith("OVERALL")), ""
    )
    if not overall:
        raise ProofFailed(f"the score printed no OVERALL row: {text[:300]}")
    return int(overall.split()[1]), overall


def a_judged_row_moves_the_claim_score() -> str:
    """`make claims ARGS=--score`: the register's outcomes are the number, so one more is one more.

    The page a lane quotes ("hit 60 %") is computed from resolved claims only, and an open
    prediction must not move it — that is the whole distinction the quarantine exists for. So the
    parameter is an outcome row in the same register: `0` resolved with the prediction alone, `1`
    with
    its judgement, `0` again when the outcome row is removed.
    """
    with tempfile.TemporaryDirectory(prefix="parameter-claims-") as tmp:
        register = _register(Path(tmp) / "claims.jsonl", judged=False)
        open_only = _claim_score(register)
        if open_only[0] != 0:
            raise ProofFailed(f"an unjudged prediction scored {open_only[0]} resolved, not 0")
        _register(register, judged=True)
        judged = _claim_score(register)
        _register(register, judged=False)
        back = _claim_score(register)
    if judged[0] != 1:
        raise ProofFailed(f"one outcome row scored {judged[0]} resolved, not 1")
    if back[0] != open_only[0]:
        raise ProofFailed(f"removing the outcome gave {back[0]}, not {open_only[0]}")
    return (
        f"resolved {open_only[0]} (open) → {judged[0]} judged → {back[0]} restored; "
        f"OVERALL n {judged[1].split()[1]}"
    )


# --- 4. the denominator ------------------------------------------------------------------------


def _denominator_claims_row(root: Path) -> tuple[str, str]:
    """`(the header's census line, the claims row)` — `make denominator --root <tree>`."""
    module = _module(DENOMINATOR)
    lines, _code = module.render(module.INSTRUMENTS, root)
    header = next(one for one in lines if one.startswith("denominator: "))
    claims_row = next((one for one in lines if one.startswith("claims ")), "")
    if not claims_row:
        raise ProofFailed(f"the page printed no claims row: {lines[:3]}")
    return header, claims_row


def a_register_row_moves_the_denominator() -> str:
    """`make denominator`: a rate with no store is UNKNOWN, and one measured row denominates it.

    The page's contract is that a fraction is printed or a *reason* is, never a bare rate. The
    claims row therefore reads `? / ? — UNKNOWN (no register …)` on a tree without one, and
    `1/1 (100.0 %) — PARTIAL` as soon as a resolved prediction exists — the header's `PARTIAL`
    count moving with it, which is the number the ratchet reads.
    """
    with tempfile.TemporaryDirectory(prefix="parameter-denominator-") as tmp:
        root = Path(tmp)
        before_header, before_row = _denominator_claims_row(root)
        _register(root / "claims.jsonl", judged=True)
        after_header, after_row = _denominator_claims_row(root)
        (root / "claims.jsonl").unlink()
        _back_header, back_row = _denominator_claims_row(root)
    if "UNKNOWN" not in before_row:
        raise ProofFailed(f"a tree with no register printed {before_row!r}, not an UNKNOWN")
    if "1/1" not in after_row or "UNKNOWN" in after_row:
        raise ProofFailed(f"one resolved row printed {after_row!r}, not `1/1`")
    if back_row != before_row:
        raise ProofFailed(f"removing the register printed {back_row!r}, not {before_row!r}")

    def census(line: str) -> str:
        """The `PARTIAL` cell of the header, by position: the ratchet's number, not a re-parse."""
        return line.split("·")[2].strip()

    if census(before_header) == census(after_header):
        raise ProofFailed(
            f"the header did not move: {census(before_header)!r} → {census(after_header)!r}"
        )
    return (
        f"claims row `? / ? — UNKNOWN` → `1/1 (100.0 %) — PARTIAL` → UNKNOWN restored; "
        f"header {census(before_header)} → {census(after_header)}"
    )


# --- 5. the tier census ------------------------------------------------------------------------


def _tier_line(proposal: Path) -> tuple[str, int]:
    """`(the counts line, exit code)` — `make tier-census ARGS=--proposal=<page>`."""
    module = _module(TIER)
    page, quiet = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(page), contextlib.redirect_stderr(quiet):
        code = module.main([f"--proposal={proposal}"])
    line = next(
        (one for one in page.getvalue().splitlines() if one.startswith("tier: repo ")),
        "",
    )
    if not line:
        raise ProofFailed(f"the census printed no counts line: {page.getvalue()[:300]}")
    return line, code


def a_table_row_moves_the_tier_census() -> str:
    """`make tier-census`: one row added to `table.tsv` is one more in its tier, and the pin reds.

    This is the one page here with no path argument — `counts.py` reads `table.tsv` beside itself —
    so the proof changes the tracked table and puts the bytes back (`restored` asserts
    `git status --porcelain`). The pinned line lives in `PROPOSAL.md`, so a row the page does not
    carry is also the red the row exists for: exit 0 before the parameter, 1 after it.
    """
    kept = TIER_TABLE.read_bytes()
    with tempfile.TemporaryDirectory(prefix="parameter-tier-") as tmp:
        proposal = Path(tmp) / "PROPOSAL.md"
        before_line, before_code = _tier_line(proposal)
        if before_code != 2:
            raise ProofFailed(
                f"a missing page exited {before_code}, not the 2 `counts.py` refuses with"
            )
        repo_before_match = re.search(r"tier: repo (\d+)", before_line)
        if repo_before_match is None:
            raise ProofFailed("the tier line printed no `tier: repo N`: this proof cannot read it")
        repo_before = int(repo_before_match.group(1))
        proposal.write_text(f"the pinned line: {before_line}\n", encoding="utf-8")
        pinned_line, pinned_code = _tier_line(proposal)
        if pinned_line != before_line or pinned_code != 0:
            raise ProofFailed(
                f"a page carrying the line answered {pinned_code} with {pinned_line!r}"
            )
        with restored(TIER_TABLE):
            grown = TIER_TABLE.read_text(encoding="utf-8")
            if grown and not grown.endswith("\n"):
                grown += "\n"
            TIER_TABLE.write_text(
                grown + "script\tparameter_proof_phantom.py\trepo\ta row no audit lists\n",
                encoding="utf-8",
            )
            after_line, after_code = _tier_line(proposal)
            after_match = re.search(r"tier: repo (\d+)", after_line)
            if after_match is None:
                raise ProofFailed("the tier line printed no `tier: repo N` here either")
            repo_after = int(after_match.group(1))
    if repo_after != repo_before + 1:
        raise ProofFailed(f"repo counted {repo_before} → {repo_after}, not one more")
    if after_code != 1:
        raise ProofFailed(
            f"a page that does not carry the new line exited {after_code}, not the 1 a mismatch is"
        )
    if TIER_TABLE.read_bytes() != kept:
        raise ProofFailed("the table was not put back byte for byte after the parameter")
    again_line, _again_code = _tier_line(proposal)
    if again_line != before_line:
        raise ProofFailed(f"after the restore the line is {again_line!r}, not {before_line!r}")
    return (
        f"repo {repo_before} → {repo_after} with one table row → {repo_before} restored; "
        "exit 2 (no page) → 0 (pinned) → 1 (stale pin)"
    )


# --- 6. this registry's own count ---------------------------------------------------------------


def _registry_counts(manifest: Path) -> tuple[int, str]:
    """`(rows registered, the summary line)` — the registry, before any proof runs."""
    module = _module(ROOT / "scripts" / "parameter_proofs.py")
    rows = module.load_registry(manifest)
    verdicts = tuple(module.Verdict(row, module.NO_PROOF, row.unproved) for row in rows)
    summary = next(
        one for one in module.render(verdicts).splitlines() if one.startswith("parameter proofs: ")
    )
    return len(rows), summary


def a_phantom_row_moves_the_proof_count() -> str:
    """`make parameter-proofs`: the first number on the page is read from the manifest, not typed.

    A registry that counts its own rows by hand would be the exact failure this module exists to
    catch, so the count is data: one more `[[instrument]]` row in a copy of the manifest is one
    more number on the page, and a row carrying both a `proof` and an `unproved` reason is a
    CONFIG refusal with the row named.
    """
    with tempfile.TemporaryDirectory(prefix="parameter-registry-") as tmp:
        extra = """
[[instrument]]
name = "parameter-phantom"
entry = "scripts/parameter_inputs_pages.py"
command = "make parameter-phantom"
number = "a number no instrument prints"
proves = "nothing: this row exists only in a copy, inside a temp directory"
unproved = "a phantom row: it is the input of this proof, never a registry entry"
"""
        copy = Path(tmp) / "parameter_proofs.toml"
        copy.write_text(PARAMETER_MANIFEST.read_text(encoding="utf-8") + extra, encoding="utf-8")
        grown, grown_summary = _registry_counts(copy)
        both = extra.replace(
            "unproved =", 'proof = "a_phantom_row_moves_the_proof_count"\nunproved ='
        )
        copy.write_text(PARAMETER_MANIFEST.read_text(encoding="utf-8") + both, encoding="utf-8")
        try:
            _registry_counts(copy)
        except Exception as err:  # `load_registry` raises its own ConfigError
            refused = str(err)
        else:
            raise ProofFailed("a row with a proof and an unproved reason loaded: no refusal")
    real, _summary = _registry_counts(PARAMETER_MANIFEST)
    if grown != real + 1:
        raise ProofFailed(f"{real} rows became {grown}, not one more")
    if not grown_summary.startswith(f"parameter proofs: {grown} number(s)"):
        raise ProofFailed(f"the page did not count the row: {grown_summary!r}")
    if "registered twice" not in refused and "exactly one of" not in refused:
        raise ProofFailed(f"the refusal did not name the row's fault: {refused!r}")
    return f"{real} number(s) → {grown} with one more row → a row with both fields is refused"


# --- 7. the scenario corpus's case count --------------------------------------------------------

#: One more labelled case, appended as *code* because a case is code: `CASES` is a tuple of
#: `Case` literals and each label is built by the same expression that writes its mutation, so the
#: only honest way to add a case is to add one. `replace` copies a case that already passes and
#: renames it, which keeps mutation and label in step. It goes in `cases_spawn.py` because that
#: instrument needs no repository - one file, one integer - so a case costs milliseconds, not a
#: commit.
EXTRA_CASE = """

from dataclasses import replace as _replace  # the parameter proof's case; it leaves with it

CASES = (*CASES, _replace(CASES[0], name="parameter-extra-case"))
"""


def _scenario_numbers() -> tuple[int, tuple[str, ...]]:
    """`(cases judged, instruments below their floor)` - `make scenarios`, as a child.

    A child, not `_module`: the runner binds each instrument's `CASES` at import, so an edit made
    in this process is invisible to it - and a proof that reloads its own fixture is the shape that
    hides a cache. This is the command a lane types and its `--json` is the page's own numbers;
    `sys.executable` skips the `uv` resolution that no measured run of the page spends.
    """
    ran = proc.run(
        [sys.executable, "-m", "harness.scenarios.run", "--json"],
        cwd=ROOT,
        timeout=CORPUS_BUDGET_S,
    )
    if ran.code not in (0, 1):
        raise ProofFailed(f"scenarios exited {ran.code}: {ran.stderr or ran.stdout}")
    try:
        payload = json.loads(str(ran.stdout))
    except json.JSONDecodeError as error:
        raise ProofFailed(f"scenarios printed no JSON run: {error}: {ran.stdout}") from error
    return int(payload["cases"]), tuple(sorted(payload.get("below_floor") or ()))


def a_labelled_case_moves_the_scenario_count() -> str:
    """`make scenarios`: the case count is the corpus on disk, so one more case is one more judged.

    The summary line prints `48 cases`, and a corpus's whole claim is that the number is what was
    judged: a typed 48 is a page agreeing with a corpus nobody grew. So the parameter is the corpus
    -
    one more `Case` in `cases_spawn.py`, appended inside `restored` and put back byte for byte -
    and the direction is the summary's total and nothing else, because the added case is copied
    from one that holds: 48 cases → 49 with no instrument below its floor, then 48 again.

    What this cannot show: whether a label is *right*. A case whose `expect` is wrong counts the
    same as one whose label holds; the corpus grades its own labels (I4), this number only counts
    them.
    """
    before, before_below = _scenario_numbers()
    if before_below:
        raise ProofFailed(
            f"the corpus is already below a floor ({', '.join(before_below)}): nothing to measure"
        )
    with restored(SPAWN_CASES):
        SPAWN_CASES.write_bytes(SPAWN_CASES.read_bytes() + EXTRA_CASE.encode("utf-8"))
        grown, grown_below = _scenario_numbers()
    again, again_below = _scenario_numbers()
    if grown != before + 1:
        raise ProofFailed(f"cases {before} → {grown} with one more labelled case, not one more")
    if grown_below:
        raise ProofFailed(
            f"the added case put {', '.join(grown_below)} below its floor: a case is judged and"
            " counted, never passed"
        )
    if (again, again_below) != (before, before_below):
        raise ProofFailed(
            f"after the restore the run is {again} cases with {again_below} below floor, not"
            f" {before} and none"
        )
    return (
        f"cases {before} → {grown} with one more labelled case → {again} restored, "
        "0 instrument(s) below floor in all three runs"
    )


# --- 8. escapes: one more escaped reds row is one more escape ----------------------------------


def _escape_reading() -> tuple[int, int, int]:
    """`make escapes`'s headline numbers: escapes, decidable defects, defects observed."""
    answer = _module(ESCAPES).read(ROOT)
    if answer is None:
        raise ProofFailed("`escapes.read` refused the ledgers: no reading to prove")
    return len(answer.escaped), len(answer.decided), answer.observed


def a_phantom_red_moves_the_escape_count() -> str:
    """`scripts/escapes.py`: duplicating one escaped reds row is one more escape, not a typed 3.

    The numerator is derived from `evidence/reds.jsonl` and asked of git whether the named guard
    existed at the row's entry sha, so the parameter is one more row naming the same guard: the page
    must print one more escape, one more decidable defect and one more observed defect, and
    deleting the line must put the reading back.
    """
    module = _module(ESCAPES)
    answer = module.read(ROOT)
    if answer is None or not answer.escaped:
        raise ProofFailed("`make escapes` printed no escape to duplicate: the fixture is wrong")
    escaped, decided, observed = _escape_reading()
    source_id = answer.escaped[0].id
    lines = REDS_LEDGER.read_text(encoding="utf-8").splitlines()
    rows = [json.loads(one) for one in lines if one.strip() and not one.lstrip().startswith("#")]
    source = next((row for row in rows if row.get("id") == source_id), None)
    if source is None:
        raise ProofFailed(f"the escaped row {source_id} is not in {REDS_LEDGER.name}")
    extra = json.dumps({**source, "id": "parameter-escape-proof"}, sort_keys=True) + "\n"
    original = REDS_LEDGER.read_bytes()
    with restored(REDS_LEDGER):
        REDS_LEDGER.write_bytes(original + extra.encode("utf-8"))
        after = _escape_reading()
    back = _escape_reading()
    if after != (escaped + 1, decided + 1, observed + 1):
        raise ProofFailed(
            f"one more escaped reds row moved escapes/decided/observed "
            f"{escaped}/{decided}/{observed} → {after[0]}/{after[1]}/{after[2]}, not +1 each"
        )
    if back != (escaped, decided, observed):
        raise ProofFailed(f"deleting the row gave {back}, not {(escaped, decided, observed)}")
    return (
        f"escapes {escaped} of {decided} (of {observed} observed) → "
        f"{after[0]} of {after[1]} (of {after[2]} observed) → "
        f"{back[0]} of {back[1]} restored"
    )


#: The proofs this module owns, by the name a row's `proof` field uses.
#: `scripts/parameter_proofs.py`
#: merges this with `parameter_inputs.PROOFS`; a row naming a name in neither is red.
PROOFS: dict[str, Callable[[], str]] = {
    "a_phantom_citation_moves_the_doc_census": a_phantom_citation_moves_the_doc_census,
    "a_receipt_moves_the_capacity_price": a_receipt_moves_the_capacity_price,
    "a_judged_row_moves_the_claim_score": a_judged_row_moves_the_claim_score,
    "a_register_row_moves_the_denominator": a_register_row_moves_the_denominator,
    "a_table_row_moves_the_tier_census": a_table_row_moves_the_tier_census,
    "a_phantom_row_moves_the_proof_count": a_phantom_row_moves_the_proof_count,
    "a_labelled_case_moves_the_scenario_count": a_labelled_case_moves_the_scenario_count,
    "a_phantom_red_moves_the_escape_count": a_phantom_red_moves_the_escape_count,
}
