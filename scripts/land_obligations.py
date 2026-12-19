"""The landing obligation ledger: what must be true at landing, who runs it, and where it lands.

`harness/landing_obligations.toml` is the one data file. This module reads it and turns each row
into PASSED, FAILED or UNKNOWN, so a report can never be read as "everything that ran passed"
while a row this report owns was skipped, never invoked, or exited non-zero.
`scripts/land_check.py` prints the accounting from `make land-check` and writes it into
`evidence/suite_green.json`; `scripts/land_precheck.py` prints the same accounting for the rows
the precheck owns; `receipt_refusal` refuses a receipt that carries a blocking obligation UNKNOWN
or FAILED (a deferred row another landing path owns is named in `deferred`, never counted
PASSED), and `meta_gate_problems` ("who gates the gates") refuses a declared gate that claims
landing with no invoker; the owning test is `scripts/tests/test_landing_obligations.py`.

The states, per row, in the report that executed its invoker:

- PASSED — the invoker ran and exited 0 (for a `corpus` row: the corpus is on the tree and no
  non-xfail corpus-gated test skipped).
- FAILED — the invoker ran and exited non-zero, whatever its `required_when`. Always blocking.
- UNKNOWN — the invoker did not run here (another landing path owns it: "not measured here — must
  be run on <tree> by <invoker>", deferred, never counted as PASSED), the stage is absent from a
  run that owns its path (blocking), the corpus this row requires is absent (environment-local:
  UNKNOWN with "not measured here — must be run on <tree>", not blocking), the truth run's skip
  rows could not be read while the corpus IS on the tree (blocking), corpus-gated tests skipped
  while the corpus IS on the tree (blocking), or the row is an orphan (its invoker names no
  landing path, or the row is incomplete — blocking).

What this module cannot see: whether a claim is the right claim, whether a gate's exit code means
the claim held (a gate's own tests own that), and whether a deferred obligation was later run by
the lander's own record — the receipt names it as deferred and the lander's record carries it.
"""

from __future__ import annotations

import os
import re
import shlex
import sys
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

LEDGER = Path("harness/landing_obligations.toml")
PASSED, FAILED, UNKNOWN = "PASSED", "FAILED", "UNKNOWN"
REQUIRED_WHEN = ("always", "corpus")
INVOKER_PATHS = ("land-check", "land-precheck", "verify", "nightly", "lander")
ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
CATALOGUE_LANDING = re.compile(r"land-check|land-suite|landing|\bat land time\b", re.IGNORECASE)
PROBE_KINDS = ("git-ref", "corpus", "workers")
FLOOR_PATHS = ("land-check", "land-precheck")
WORKFLOW_FILES = {
    "verify": ".github/workflows/verify.yml",
    "nightly": ".github/workflows/nightly.yml",
}
NOT_MEASURED_HERE = "not measured here — must be run on <tree>"


@dataclass(frozen=True)
class Obligation:
    """One landing obligation: the claim, its gate, the invoker, where the result lands."""

    id: str
    claim: str
    gate: str
    invoker: str
    receipt_field: str
    unrecorded_reason: str
    owner: str
    required_when: str
    skip_markers: tuple[str, ...] = ()


@dataclass(frozen=True)
class Ledger:
    """The parsed ledger and the tree root that owns it."""

    obligations: tuple[Obligation, ...]
    lander_steps: Mapping[str, str]
    environments: Mapping[str, str]
    hermeticity: tuple[str, ...]
    source: Path

    @property
    def root(self) -> Path:
        return self.source.parents[1]


@dataclass(frozen=True)
class Status:
    """One obligation's state in one report: PASSED, FAILED or UNKNOWN, and whether it blocks."""

    id: str
    state: str
    why: str
    blocking: bool
    receipt_field: str


def ledger_path(root: Path = ROOT) -> Path | None:
    """The ledger for this tree, or this module's own tree when a fixture tree ships none."""
    for base in (root, ROOT):
        candidate = base / LEDGER
        if candidate.is_file():
            return candidate
    return None


def load(root: Path = ROOT) -> Ledger | None:
    """Parse the ledger for this tree; None only when neither tree carries one."""
    path = ledger_path(root)
    if path is None:
        return None
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    rows = data.get("obligation") or []
    obligations = tuple(
        Obligation(
            id=str(row.get("id", "")),
            claim=str(row.get("claim", "")),
            gate=str(row.get("gate", "")),
            invoker=str(row.get("invoker", "")),
            receipt_field=str(row.get("receipt_field", "") or ""),
            unrecorded_reason=str(row.get("unrecorded_reason", "") or ""),
            owner=str(row.get("owner", "")),
            required_when=str(row.get("required_when", "")),
            skip_markers=tuple(str(marker) for marker in (row.get("skip_markers") or ())),
        )
        for row in rows
        if isinstance(row, Mapping)
    )
    lander = {str(key): str(value) for key, value in (data.get("lander_steps") or {}).items()}
    envs = {str(key): str(value) for key, value in (data.get("environments") or {}).items()}
    hermeticity = tuple(
        str(token) for token in ((data.get("hermeticity") or {}).get("inputs") or ())
    )
    return Ledger(obligations, lander, envs, hermeticity, path)


def _makefile_recipes(root: Path) -> dict[str, str]:
    path = root / "Makefile"
    if not path.is_file():
        return {}
    lines = path.read_text(encoding="utf-8").splitlines()
    recipes: dict[str, str] = {}
    for index, line in enumerate(lines):
        if line.startswith(("	", ".", "#")):
            continue
        match = re.match(r"^([A-Za-z0-9_./ -]+?)\s*:(?!=)", line)
        if not match:
            continue
        targets = match.group(1).split()
        if not targets or any("=" in target or "%" in target for target in targets):
            continue
        body: list[str] = []
        cursor = index + 1
        while cursor < len(lines) and lines[cursor].startswith("	"):
            body.append(lines[cursor])
            cursor += 1
        for target in targets:
            recipes.setdefault(target, "\n".join(body))
    return recipes


def expand_make(command: str, recipes: Mapping[str, str]) -> str:
    """The command plus every Makefile recipe body its `make <target>` tokens reach."""
    seen: set[str] = set()
    text = command
    pending = [command]
    while pending:
        for target in re.findall(r"\bmake\s+([A-Za-z0-9_.-]+)", pending.pop()):
            if target in seen or target not in recipes:
                continue
            seen.add(target)
            body = recipes[target]
            text += "\n" + body
            pending.append(body)
    return text


def _scripts_in(text: str) -> set[str]:
    return {f"scripts/{name}.py" for name in re.findall(r"scripts/([a-z0-9_]+)\.py", text)}


def workflow_jobs(root: Path) -> dict[str, tuple[str, ...]]:
    """The verify:<job> and nightly:<job> landing paths and their run commands."""
    import yaml  # pyrefly: ignore[missing-import] - a project dependency, imported where used

    jobs: dict[str, tuple[str, ...]] = {}
    for workflow, rel in WORKFLOW_FILES.items():
        path = root / rel
        if not path.is_file():
            continue
        loaded = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        for job, body in (loaded.get("jobs") or {}).items():
            steps = (body or {}).get("steps") or []
            runs = tuple(str(step.get("run", "")) for step in steps if isinstance(step, Mapping))
            jobs[f"{workflow}:{job}"] = runs
    return jobs


def landing_paths(ledger: Ledger, root: Path | None = None) -> dict[str, tuple[str, ...]]:
    """Every named landing invoker token and the commands it runs (empty for floor stages)."""
    base = root or ledger.root
    paths: dict[str, tuple[str, ...]] = {}
    import land_check  # pyrefly: ignore[missing-import] - a sibling script
    import land_precheck  # pyrefly: ignore[missing-import] - a sibling script

    for stage in land_check.CHECK_STAGES:
        paths[f"land-check:{stage}"] = ()
    for stage, _action in land_precheck.stages("0" * 7, base, None):
        paths[f"land-precheck:{stage}"] = ()
    paths.update(workflow_jobs(base))
    for step, command in ledger.lander_steps.items():
        paths[f"lander:{step}"] = (command,)
    return paths


def command_key(command: str) -> tuple[str, ...]:
    """The comparable identity of a gate command: (kind, target/paths) or ("raw", word)."""
    try:
        words = shlex.split(command)
    except ValueError:
        words = command.split()
    while words and words[0] in ("uv", "run"):
        words = words[1:]
    if words and words[0] == "python":
        words = words[1:]
    if not words:
        return ()
    if words[0] == "-m" and len(words) > 1:
        words = words[1:]
    if words[0] == "make":
        targets = [word for word in words[1:] if "=" not in word]
        return ("make", targets[0] if targets else "")
    if words[0] == "pytest":
        return ("pytest", *sorted(word for word in words[1:] if not word.startswith("-")))
    if words[0].endswith(".py"):
        return ("script", words[0])
    return ("raw", words[0])


def gate_problems(name: str, command: str, root: Path, recipes: Mapping[str, str]) -> list[str]:
    """Why a gate command does not resolve on this tree, or [] when it does."""
    key = command_key(command)
    if not key:
        return [f"{name}: empty gate command"]
    kind = key[0]
    if kind == "make":
        target = key[1]
        if target and target in recipes:
            return []
        return [f"{name}: gate make target {target!r} is not in the Makefile"]
    if kind == "script":
        if (root / key[1]).is_file():
            return []
        return [f"{name}: gate script {key[1]!r} is not on this tree"]
    if kind == "pytest":
        missing = [one for one in key[1:] if not (root / one).exists()]
        if not missing:
            return []
        return [f"{name}: gate pytest path(s) not on this tree: {', '.join(missing)}"]
    return [f"{name}: gate command is neither make, a python script nor pytest: {command!r}"]


def gate_scripts(command: str, recipes: Mapping[str, str]) -> set[str]:
    """The scripts/*.py files a gate command (through make) runs."""
    found = _scripts_in(expand_make(command, recipes))
    key = command_key(command)
    if key and key[0] == "script":
        found.add(key[1])
    return found


def _workflow_gate_scripts(
    paths: Mapping[str, tuple[str, ...]],
    recipes: Mapping[str, str],
    root: Path,
    register: Mapping[str, Any] | None,
) -> dict[str, set[str]]:
    reg: Mapping[str, Any] = register if register is not None else {}
    if register is None:
        path = root / "harness" / "scripts.toml"
        if path.is_file():
            reg = tomllib.loads(path.read_text(encoding="utf-8")).get("scripts") or {}
    found: dict[str, set[str]] = {}
    for token, runs in paths.items():
        if not (token.startswith("verify:") or token.startswith("nightly:")):
            continue
        expanded = "\n".join(expand_make(run, recipes) for run in runs)
        for script in _scripts_in(expanded):
            name = script.removeprefix("scripts/").removesuffix(".py")
            row = reg.get(name)
            role = row.get("role") if isinstance(row, Mapping) else None
            if role == "gate":
                found.setdefault(script, set()).add(token)
    return found


def _known_probe(probe: str) -> bool:
    if probe in PROBE_KINDS:
        return True
    return probe.startswith("env:") and len(probe) > 4


def meta_gate_problems(
    ledger: Ledger,
    root: Path | None = None,
    *,
    catalogue: Sequence[Any] | None = None,
    register: Mapping[str, Any] | None = None,
    workflow_scripts: Mapping[str, Sequence[str]] | None = None,
) -> list[str]:
    """Who gates the gates: every landing claim has an invoker, a receipt field and an owner.

    Checks the ledger rows (fields, unique kebab ids, invoker in a named landing path, gate
    resolves on the tree, receipt field or unrecorded reason), the lander steps' commands, the
    hermeticity probes, the catalogue gates whose `when` claims landing (`explain_gates.GATES`
    — no ledger row naming the gate is an orphan), and the gate scripts the CI workflows run
    after make expansion (no ledger row naming one is an orphan).
    """
    base = root or ledger.root
    problems: list[str] = []
    recipes = _makefile_recipes(base)
    paths = landing_paths(ledger, base)
    seen: set[str] = set()
    for row in ledger.obligations:
        if row.id in seen:
            problems.append(f"duplicate obligation id {row.id!r}")
        seen.add(row.id)
        if not ID_RE.fullmatch(row.id or ""):
            problems.append(f"obligation id {row.id!r} is not kebab-case")
        missing = [
            name
            for name in ("id", "claim", "gate", "invoker", "owner", "required_when")
            if not getattr(row, name)
        ]
        if missing:
            problems.append(f"obligation {row.id or '?'!s}: missing field(s) {', '.join(missing)}")
        if not row.receipt_field and not row.unrecorded_reason:
            problems.append(
                f"obligation {row.id!r}: names neither receipt_field nor unrecorded_reason"
            )
        if row.receipt_field and row.unrecorded_reason:
            problems.append(f"obligation {row.id!r}: sets both receipt_field and unrecorded_reason")
        if row.required_when and row.required_when not in REQUIRED_WHEN:
            problems.append(
                f"obligation {row.id!r}: required_when {row.required_when!r} is not one of"
                f" {', '.join(REQUIRED_WHEN)}"
            )
        if row.required_when == "always" and row.skip_markers:
            problems.append(
                f"obligation {row.id!r}: skip_markers only apply to required_when = corpus"
            )
        if row.invoker and row.invoker not in paths:
            problems.append(
                f"obligation {row.id!r}: invoker {row.invoker!r} names no landing path"
                " (orphan obligation)"
            )
        if row.gate:
            problems.extend(gate_problems(f"obligation {row.id!r}", row.gate, base, recipes))
    for step, command in ledger.lander_steps.items():
        problems.extend(gate_problems(f"lander step {step!r}", command, base, recipes))
    for probe in ledger.hermeticity:
        if not _known_probe(probe):
            problems.append(
                f"hermeticity input {probe!r} is not a known probe"
                " (git-ref, corpus, workers, env:<NAME>)"
            )
    if catalogue is None:
        import explain_gates  # pyrefly: ignore[missing-import] - a sibling script

        catalogue = explain_gates.GATES
    ledger_keys = {command_key(row.gate) for row in ledger.obligations if row.gate}
    for gate in catalogue:
        when = str(getattr(gate, "when", ""))
        if not CATALOGUE_LANDING.search(when):
            continue
        reproduce = str(getattr(gate, "reproduce", ""))
        if command_key(reproduce) not in ledger_keys:
            problems.append(
                f"orphan gate {gate.id!r}: its catalogue row claims landing ({when!r}) but no"
                f" ledger obligation names its gate {reproduce!r}"
            )
    executed = (
        dict(workflow_scripts)
        if workflow_scripts is not None
        else _workflow_gate_scripts(paths, recipes, base, register)
    )
    covered: set[str] = set()
    for row in ledger.obligations:
        if row.gate:
            covered |= gate_scripts(row.gate, recipes)
    for command in ledger.lander_steps.values():
        covered |= _scripts_in(expand_make(command, recipes))
    floor = {"scripts/land_check.py", "scripts/land_precheck.py"}
    for script, where in sorted(executed.items()):
        if script in covered or script in floor:
            continue
        problems.append(
            f"orphan gate script {script!r}: executed by {'/'.join(sorted(where))} but no ledger"
            " obligation names it"
        )
    return problems


def corpus_path(ledger: Ledger) -> Path:
    return Path(ledger.environments.get("corpus", "harness-local/corpus"))


def corpus_present(ledger: Ledger, root: Path) -> bool:
    path = root / corpus_path(ledger)
    return path.is_dir() and any(path.iterdir())


def corpus_skips(ledger: Ledger, reasons: Sequence[str]) -> int:
    """How many skipped tests name the private corpus the `corpus` rows require."""
    markers = tuple(
        marker.lower()
        for row in ledger.obligations
        if row.required_when == "corpus"
        for marker in row.skip_markers
    )
    return sum(
        1 for reason in reasons if any(marker in (reason or "").lower() for marker in markers)
    )


def _status(
    row: Obligation,
    owned: Mapping[str, int],
    owned_paths: set[str],
    paths: Mapping[str, tuple[str, ...]],
    ledger: Ledger,
    corpus_on_tree: bool,
    corpus_skipped: int | None,
) -> Status:
    def said(state: str, why: str, blocking: bool = False) -> Status:
        return Status(row.id, state, why, blocking, row.receipt_field)

    incomplete = [
        name
        for name in ("claim", "gate", "invoker", "owner", "required_when")
        if not getattr(row, name)
    ]
    if incomplete or row.required_when not in REQUIRED_WHEN:
        return said(
            UNKNOWN, f"ledger row is incomplete ({', '.join(incomplete) or 'required_when'})", True
        )
    if not row.receipt_field and not row.unrecorded_reason:
        return said(UNKNOWN, "ledger row names no receipt_field or unrecorded_reason", True)
    if row.invoker not in paths:
        return said(
            UNKNOWN, f"invoker {row.invoker!r} names no landing path (orphan obligation)", True
        )
    if row.invoker not in owned:
        path = row.invoker.split(":", 1)[0]
        if path in FLOOR_PATHS and path in owned_paths:
            return said(
                UNKNOWN,
                f"invoker {row.invoker!r} is not a {path} stage this run executes (stage absent)",
                True,
            )
        return said(UNKNOWN, f"{NOT_MEASURED_HERE} by {row.invoker}")
    code = owned[row.invoker]
    if code != 0:
        return said(FAILED, f"{row.invoker} exited {code}", True)
    if row.required_when == "corpus":
        rel = ledger.environments.get("corpus", "harness-local/corpus")
        if not corpus_on_tree:
            skipped = (
                f" ({corpus_skipped} corpus-gated test(s) skipped here)" if corpus_skipped else ""
            )
            return said(
                UNKNOWN, f"{NOT_MEASURED_HERE} that carries {rel}: absent on this tree{skipped}"
            )
        if corpus_skipped is None:
            return said(
                UNKNOWN,
                f"the truth run's skip rows could not be read although {rel} is on this tree",
                True,
            )
        if corpus_skipped:
            return said(
                UNKNOWN,
                f"{corpus_skipped} corpus-gated test(s) skipped although {rel} is on this tree",
                True,
            )
        return said(PASSED, f"{rel} is on this tree and no corpus-gated test skipped")
    return said(PASSED, f"{row.invoker} exited 0")


def evaluate(
    ledger: Ledger,
    owned: Mapping[str, int],
    *,
    corpus_on_tree: bool | None = None,
    corpus_skipped: int | None = 0,
) -> list[Status]:
    """One Status per ledger row for a report that ran the invokers in `owned`."""
    if corpus_on_tree is None:
        corpus_on_tree = corpus_present(ledger, ledger.root)
    paths = landing_paths(ledger)
    owned_paths = {token.split(":", 1)[0] for token in owned}
    return [
        _status(row, owned, owned_paths, paths, ledger, corpus_on_tree, corpus_skipped)
        for row in ledger.obligations
    ]


def _counts(statuses: Sequence[Status]) -> dict[str, int]:
    return {
        "passed": sum(1 for one in statuses if one.state == PASSED),
        "failed": sum(1 for one in statuses if one.state == FAILED),
        "unknown": sum(1 for one in statuses if one.state == UNKNOWN),
        "blocking": sum(1 for one in statuses if one.blocking),
        "deferred": sum(1 for one in statuses if one.state == UNKNOWN and not one.blocking),
    }


def report(
    owned: Mapping[str, int], root: Path = ROOT, *, file: Any = None, label: str = "land-check"
) -> int:
    """Print one line per obligation and return the blocking count (0 is a certifiable report)."""
    out = file or sys.stdout
    ledger = load(root)
    if ledger is None:
        print(f"{label}: red — no obligation ledger at {LEDGER} (obligations UNKNOWN)", file=out)
        return 1
    statuses = evaluate(ledger, owned)
    for one in statuses:
        print(f"{label}: obligation {one.id} · {one.state} · {one.why}", file=out)
    counts = _counts(statuses)
    deferred = [one.id for one in statuses if one.state == UNKNOWN and not one.blocking]
    green = counts["blocking"] == 0 and counts["failed"] == 0
    print(
        f"{label}: obligations — {counts['passed']} PASSED, {counts['failed']} FAILED,"
        f" {counts['unknown']} UNKNOWN ({counts['blocking']} blocking,"
        f" {counts['deferred']} deferred to their landing path); local_green={str(green).lower()};"
        f" deferred: {', '.join(deferred) if deferred else 'none'}",
        file=out,
    )
    blocked = [one for one in statuses if one.blocking]
    if blocked:
        named = "; ".join(f"{one.id} ({one.state}: {one.why})" for one in blocked[:4])
        print(f"{label}: obligations red — blocking: {named}", file=out)
    return len(blocked)


def receipt_block(statuses: Sequence[Status]) -> dict[str, Any]:
    """The receipt's obligations block: local_green plus the deferred rows never counted PASSED."""
    counts = _counts(statuses)
    return {
        "local_green": counts["blocking"] == 0 and counts["failed"] == 0,
        "summary": counts,
        "deferred": [one.id for one in statuses if one.state == UNKNOWN and not one.blocking],
        "statuses": {
            one.id: {
                "state": one.state,
                "why": one.why,
                "blocking": one.blocking,
                "receipt_field": one.receipt_field,
            }
            for one in statuses
        },
    }


def receipt_refusal(receipt: Mapping[str, Any]) -> str:
    """The sentence this module refuses a receipt with, derived from its per-obligation statuses."""
    block = receipt.get("obligations")
    if not isinstance(block, Mapping):
        return (
            f"the receipt records no obligations block for {LEDGER} (every obligation UNKNOWN):"
            " run `make land-suite` on this tree"
        )
    if block.get("refusal"):
        return str(block["refusal"])
    statuses = block.get("statuses")
    if not isinstance(statuses, Mapping) or not statuses:
        return (
            "the receipt's obligations block carries no status for any obligation (every"
            " obligation UNKNOWN): run `make land-suite` on this tree"
        )
    ledger = load()
    missing = [row.id for row in (ledger.obligations if ledger else ()) if row.id not in statuses]
    if missing:
        named = ", ".join(missing[:4]) + (", ..." if len(missing) > 4 else "")
        return (
            f"the receipt's obligations block omits status for {named}:"
            " run `make land-suite` on this tree"
        )
    for key, value in statuses.items():
        state = value.get("state") if isinstance(value, Mapping) else value
        if not isinstance(value, Mapping) or state not in (PASSED, FAILED, UNKNOWN):
            return (
                f"obligation {key!r} carries no PASSED/FAILED/UNKNOWN state ({state!r}):"
                " a green receipt cannot carry an unread obligation UNKNOWN or FAILED"
            )
        if state == PASSED or (state == UNKNOWN and value.get("blocking") is not True):
            continue
        return (
            f"required obligation {key!r} is {state} ({value.get('why')}):"
            " a green receipt cannot carry a blocking obligation UNKNOWN or FAILED"
        )
    return ""


def _head_sha(root: Path) -> str:
    from harness.core import proc  # pyrefly: ignore[missing-import]

    ran = proc.run(("git", "-C", str(root), "rev-parse", "HEAD"), cwd=root, timeout=15)
    return str(ran.stdout).strip() if ran.code == 0 else ""


def _probe(
    probe: str, ledger: Ledger, root: Path, env: Mapping[str, str], workers: str
) -> tuple[bool, str]:
    if probe == "git-ref":
        sha = _head_sha(root)
        return bool(sha), sha[:12] or "unresolved"
    if probe == "corpus":
        rel = ledger.environments.get("corpus", "harness-local/corpus")
        on_tree = corpus_present(ledger, root)
        return on_tree, f"{rel}: present" if on_tree else f"{rel}: absent"
    if probe == "workers":
        return bool(workers), workers or "unset"
    if probe.startswith("env:"):
        name = probe.split(":", 1)[1]
        present = bool(env.get(name))
        return present, "set" if present else "unset"
    return False, "unknown probe"


def hermeticity(
    ledger: Ledger,
    root: Path = ROOT,
    *,
    environ: Mapping[str, str] | None = None,
    workers: str = "",
) -> dict[str, Any]:
    """Which declared ambient inputs were present on this tree (values never record secrets)."""
    env = os.environ if environ is None else environ
    present: list[str] = []
    missing: list[str] = []
    values: dict[str, str] = {}
    for probe in ledger.hermeticity:
        is_present, value = _probe(probe, ledger, root, env, workers)
        values[probe] = value
        (present if is_present else missing).append(probe)
    return {
        "declared": list(ledger.hermeticity),
        "present": present,
        "missing": missing,
        "values": values,
    }


def suite_report(
    root: Path,
    run_id: str | None,
    workers: str,
    *,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """The receipt's obligations + hermeticity blocks for one observed suite run."""
    ledger = load(root)
    if ledger is None:
        return {
            "obligations": {
                "green": False,
                "summary": {"blocking": 1},
                "statuses": {},
                "refusal": f"no {LEDGER} obligation ledger on this tree",
            },
            "hermeticity": {"declared": [], "present": [], "missing": [], "values": {}},
        }
    import land_rows  # pyrefly: ignore[missing-import] - a sibling script

    reasons = land_rows.skipped_reasons(run_id)
    on_tree = corpus_present(ledger, root)
    skipped = None if reasons is None else corpus_skips(ledger, reasons)
    statuses = evaluate(
        ledger, {"lander:land-suite": 0}, corpus_on_tree=on_tree, corpus_skipped=skipped
    )
    return {
        "obligations": receipt_block(statuses),
        "hermeticity": hermeticity(ledger, root, environ=environ, workers=workers),
    }
