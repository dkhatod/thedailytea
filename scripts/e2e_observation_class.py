#!/usr/bin/env python
"""What each browser test observes, not what it is called: the class that decides Playwright's job.

The question this answers is not "is the test good" but "who must own the assertion". A test
that reads a number off the wire, a status code or a slug needs no browser; a test that reads a
role name, an attribute or a URL needs the renderer; a test that only makes sense as an order of
interactions is a job for the state-machine runner. So the class is decided by the assertion's
*receiver and matcher* — ``expect(requests.searches).toBe(1)`` is data, ``getByRole('button',
{name: 'Search'})`` is a contract, ``toHaveScreenshot`` is pixels — and never by the test's name,
its file, or its directory.

Five classes, one per test::

    plan-level     data/logic a python or vitest test could assert with no browser
    DOM contract   rendered markup, roles, attributes, URLs, SSR output
    pixels         appearance: screenshot, computed style, geometry, contrast
    sequence       only meaningful as an order of interactions (state, not a value)
    delete         nothing it asserts is absent from another test (the witness is printed)

Three mechanisms, each with its own refusal:

* **Rules, not a language model.** Every assertion becomes a ``Hit`` naming the rule that placed
  it and quoting the assertion text. A class is the weighted vote of its hits, the weights say
  what a hit costs to fake elsewhere (a screenshot 3, a gesture 2, a value or a contract 1), and
  every row prints its margin and runner-up. A classifier that cannot show its evidence is a
  guess with a table.
* **``delete`` is a proof obligation, not a guess.** A test earns it only when its normalised
  assertion set is a subset of *one other test's* set, or of the union of the other tests in its
  own file. The witness is printed by name. A subset against a whole-directory union would
  swallow most of the suite, so that door is closed.
* **Twins are candidates, and are labelled as such.** Question (b) — how many are duplicated by
  a vitest or python test that already exists — is answered by title-token overlap against the
  real corpuses, and *upgraded* only when the twin's own source contains one of the e2e test's
  expected literals. Name-only matches print as ``name-only``; literal-supported ones print as
  ``supported``. Nineteen of the 62 files' own titles would pass a name test for something the
  twin never asserts, so the distinction is the point, not a caveat.

Read-only. It deletes nothing, rewrites nothing, and touches no database: this lane produces
numbers and a list. ``git ls-files`` is the denominator — ``harness-local/`` holds stale copies.

    uv run python scripts/e2e_observation_class.py            # the table and the numbers
    uv run python scripts/e2e_observation_class.py --json     # the same, machine-readable
    uv run python scripts/e2e_observation_class.py --file frontend/src/routes/home/weather.e2e.ts
    uv run python scripts/e2e_observation_class.py --show plan-level --limit 12   # evidence
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
if str(SCRIPTS) not in sys.path:  # read as a script and imported from any cwd
    sys.path.insert(0, str(SCRIPTS))
if str(ROOT) not in sys.path:  # `harness.core.proc` is the repo's one proc primitive
    sys.path.insert(0, str(ROOT))

from e2e_observation_rules import (  # noqa: E402
    CANDIDATE,
    CLASSES,
    DOM,
    PIXELS,
    PLAN,
    SEQUENCE,
    TIE_ORDER,
    Classified,
    Test,
    _matching,
    assertion_units,
    classify,
    parse_tests,
)
from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]

# --------------------------------------------------------------------------------------
#: A `git ls-files` here is a directory read, not a network call; 30 s means a hung filesystem.
GIT_BUDGET_S = 30


def git_files(*patterns: str) -> list[str]:
    """`git ls-files` through the tree's one runner: no shell, and a missing git is named."""
    done = proc.run(["git", "ls-files", *patterns], cwd=ROOT, timeout=GIT_BUDGET_S)
    if not done.ok:
        raise SystemExit(
            f"e2e-observation: `git ls-files` failed in {ROOT} (exit {done.code}): "
            f"{str(done.stderr).strip()}"
        )
    return str(done.stdout).split()


def signature(result: Classified) -> frozenset[str]:
    """Normalised assertion set, computed once per test."""
    cached = getattr(result, "_sig", None)
    if cached is not None:
        return cached
    out = set()
    for hit in result.hits:
        normalised = re.sub(r"\s+", " ", hit.quote).strip().lower()
        normalised = re.sub(r"['\"`]", "", normalised)
        out.add(normalised)
    result._sig = frozenset(out)
    return result._sig


def find_cover(me: Classified, others: list[Classified]) -> list[str]:
    """Return covering test titles, or [] when something this test asserts is unique."""
    if not me.test.sound:
        return []
    mine = signature(me)
    if len(mine) < 1:
        return []
    for other in others:
        if other is me or not other.test.sound:
            continue
        theirs = signature(other)
        if (
            len(theirs) >= len(mine)
            and mine <= theirs
            and (
                len(theirs) > len(mine)
                or (other.test.file, other.test.line) < (me.test.file, me.test.line)
            )
        ):
            return [f"{other.test.file}::{other.test.title}"]
    # Union of the other tests in the same file, minus this one.
    same_file = [o for o in others if o is not me and o.test.file == me.test.file and o.test.sound]
    if not same_file:
        return []
    union: set[str] = set()
    for other in same_file:
        union |= signature(other)
    if mine <= union:
        return [f"{o.test.file}::{o.test.title}" for o in same_file if signature(o) & mine][:3]
    return []


# --------------------------------------------------------------------------------------
# Twins: real titles from the vitest and python suites, upgraded by shared literals.
# --------------------------------------------------------------------------------------
STOP_TEXT = """a an the and or of to in on at by for with from is are was were be been it its
this that that's into as not no do does did can may must will would should new old all some
any each per via when while after before then than so if else only just also very more most
less test tests page pages"""
STOP = set(STOP_TEXT.split())


def tokens(text: str) -> set[str]:
    return {t for t in re.split(r"[^a-z0-9]+", text.lower()) if t and t not in STOP and len(t) > 2}


def corpus() -> list[tuple[str, str, str]]:
    files = git_files(
        "frontend/**/*.test.ts",
        "frontend/**/*.spec.ts",
        "backend/**/*.py",
    )
    rows: list[tuple[str, str, str]] = []
    for path in files:
        if not path.endswith((".test.ts", ".spec.ts")) and not Path(path).name.startswith("test_"):
            continue
        text = (ROOT / path).read_text(encoding="utf-8", errors="replace")
        if path.endswith(".py"):
            names = re.findall(r"^def (test_\w+)", text, re.M)
        else:
            names = re.findall(r"^\s*(?:it|test)\s*\(\s*(['\"`])((?:\\.|(?!\1).)*)\1", text, re.M)
            names = [m[1] for m in names]
        for name in names:
            rows.append((path, name, text))
    return rows


def assertion_text(text: str, is_python: bool) -> str:
    """Only assertions from a twin: an expect(...) chain or an assert statement."""
    if not is_python:
        return "\n".join(unit for unit, _ in assertion_units(text))
    lines = text.splitlines()
    out: list[str] = []
    i = 0
    while i < len(lines):
        if re.match(r"^\s*assert\b", lines[i]):
            base = len(lines[i]) - len(lines[i].lstrip())
            block = [lines[i]]
            i += 1
            while i < len(lines) and (
                not lines[i].strip()
                or len(lines[i]) - len(lines[i].lstrip()) > base
                or lines[i].rstrip().endswith((",", "(", "\\", "["))
            ):
                block.append(lines[i])
                i += 1
            out.append("\n".join(block))
        else:
            i += 1
    return "\n".join(out)


def twins(results: list[Classified], corpus_rows: list[tuple[str, str, str]]) -> dict[str, dict]:
    index = [(path, name, tokens(name), text) for path, name, text in corpus_rows]
    index = [row for row in index if len(row[2]) >= 3]
    out: dict[str, dict] = {}
    for result in results:
        mine = tokens(result.test.title)
        if len(mine) < 3:
            continue
        best = None
        for path, name, theirs, text in index:
            if len(theirs) < 3:
                continue
            shared = mine & theirs
            if len(shared) < 3:
                continue
            score = len(shared) / len(mine | theirs)
            if score < 0.34:
                continue
            if best is None or score > best[0]:
                best = (score, path, name, text, shared)
        if not best:
            continue
        score, path, name, text, shared = best
        asserted = assertion_text(text, path.endswith(".py")).lower()
        literals = []
        for hit in result.hits:
            for literal in re.findall(r"['\"`]([^'\"`]{3,40})['\"`]", hit.quote):
                if literal.strip() and re.search(r"\d", literal) and literal.lower() in asserted:
                    literals.append(literal)
        out[f"{result.test.file}::{result.test.title}"] = {
            "twin": f"{path}::{name}",
            "score": round(score, 2),
            "shared": sorted(shared),
            "literal_shared": sorted(set(literals))[:3],
            "kind": "literal-in-assertion" if literals else "name-only",
        }
    return out


# --------------------------------------------------------------------------------------
# Report
# --------------------------------------------------------------------------------------
DIRS = ("frontend/src/routes/", "frontend/tests/")


def helper_source(text: str, body: str, seen: set[str] | None = None) -> str:
    """Bodies of same-file helpers a test calls, folded recursively (assertions or not)."""
    seen = set() if seen is None else seen
    out: list[str] = []
    for name in sorted(set(re.findall(r"\b([A-Za-z_$][\w$]*)\s*\(", body))):
        if len(name) < 3 or name in seen:
            continue
        for pattern in (
            rf"(?:async\s+)?function\s+{re.escape(name)}\b[^{{]*\{{",
            rf"(?:const|let|var)\s+{re.escape(name)}\s*=\s*(?:async\s*)?\([^)]*\)\s*"
            r"(?::[^=;{]+)?=>\s*\{",
        ):
            found = re.search(pattern, text)
            if found:
                open_brace = text.rfind("{", found.start(), found.end())
                chunk = text[open_brace : _matching(text, open_brace)]
                seen.add(name)
                out.append(chunk)
                nested = helper_source(text, chunk, seen)
                if nested:
                    out.append(nested)
                break
    return "\n".join(out)


def fold_helpers(text: str, body: str) -> str:
    """Attach same-file helper bodies to a test body, whether or not it has direct expects."""
    extra = helper_source(text, body)
    return body + "\n" + extra if extra else body


def collect() -> list[Classified]:
    files = git_files("*.e2e.ts")
    on_disk = [f for f in files if (ROOT / f).exists()]
    results: list[Classified] = []
    for path in sorted(on_disk):
        text = (ROOT / path).read_text(encoding="utf-8")
        for test in parse_tests(path):
            test.body = fold_helpers(text, test.body)
            results.append(classify(test))
    return results


NEVER_CI = (
    "reader.e2e.ts",
    "pinch-motion.e2e.ts",
    "magazine-motion.e2e.ts",
    "page-calibration.e2e.ts",
    "page-geometry.e2e.ts",
)


def never_in_ci(path: str) -> bool:
    return any(path.endswith("/" + name) or path == name for name in NEVER_CI)


def disabled(test: Test) -> bool:
    return test.declared_as not in ("test", "it")


def mark_candidates(results: list[Classified]) -> None:
    """Mark review candidates; `final` stays the class. Largest assertion set first,
    so two tests cannot witness each other, and an unsound parse can neither witness nor
    be witnessed."""
    kept: list[Classified] = []
    for result in sorted(results, key=lambda r: (-len(signature(r)), r.test.file, r.test.line)):
        result.covering_witness = find_cover(result, kept)
        result.delete_candidate = bool(result.covering_witness)
        result.final = result.cls
        if not result.delete_candidate:
            kept.append(result)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("--file", default=None, help="one file's tests and their evidence")
    parser.add_argument("--show", default=None, help="list tests of one class with quotes")
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--twins", action="store_true", help="print the twin table")
    args = parser.parse_args(argv)

    results = collect()
    mark_candidates(results)

    if args.file:
        for result in results:
            if result.test.file == args.file:
                tags = ""
                if disabled(result.test):
                    tags += f" [disabled:{result.test.declared_as}]"
                if result.delete_candidate:
                    tags += " [delete-candidate]"
                print(f"{result.final:12} {result.test.line:5} {result.test.title[:84]}{tags}")
                if not result.test.sound:
                    print("             [UNSOUND PARSE — witness refused]")
                for hit in result.hits:
                    print(f"             {hit.cls:12} [{hit.rule}] {hit.quote[:110]}")
                if result.sequence_markers:
                    print(f"             markers: {', '.join(result.sequence_markers)}")
                if result.covering_witness:
                    print(f"             witness: {result.covering_witness[0]}")
        return 0

    if args.show:
        shown = 0
        candidates_only = args.show == CANDIDATE
        for result in results:
            if candidates_only:
                if not result.delete_candidate:
                    continue
            elif result.final != args.show:
                continue
            if shown >= args.limit:
                break
            shown += 1
            flags = ""
            if disabled(result.test):
                flags += f" [disabled:{result.test.declared_as}]"
            if result.delete_candidate:
                flags += " [delete-candidate]"
            print(f"\n{result.test.file}:{result.test.line}  {result.test.title}{flags}")
            print(f"  -> {result.cls} (margin {result.margin} over {result.runner_up})")
            for hit in result.hits[:6]:
                print(f"     [{hit.cls}/{hit.rule}] {hit.quote[:150]}")
            if result.sequence_markers:
                print(f"     markers {result.sequence_markers}")
            if result.covering_witness:
                witness = result.covering_witness[0]
                print(f"     witness {witness} (shared {len(signature(result))})")
        return 0

    table = defaultdict(lambda: Counter())
    candidates_by_file: Counter = Counter()
    lines = defaultdict(list)
    for result in results:
        table[result.test.file][result.final] += 1
        if result.delete_candidate:
            candidates_by_file[result.test.file] += 1
        lines[result.test.file].append(result)

    smoke_files = {r.test.file for r in results if r.test.smoke}
    total = len(results)
    votes = Counter(r.final for r in results)
    active = [r for r in results if not disabled(r.test)]
    disabled_rows = [r for r in results if disabled(r.test)]
    candidates = [r for r in results if r.delete_candidate]
    expanded = [r for r in results if "${" in r.test.title]
    twin_map = twins(results, corpus())

    if args.json:
        print(
            json.dumps(
                {
                    "files": len(table),
                    "tests": total,
                    "active": len(active),
                    "disabled": len(disabled_rows),
                    "declared_as": dict(Counter(r.test.declared_as for r in results)),
                    "loop_template_expanded": len(expanded),
                    "by_class": dict(votes),
                    "by_class_active": dict(Counter(r.final for r in active)),
                    "delete_candidates": len(candidates),
                    "twins": twin_map,
                    "rows": [
                        {
                            "file": r.test.file,
                            "line": r.test.line,
                            "title": r.test.title,
                            "declared_as": r.test.declared_as,
                            "disabled": disabled(r.test),
                            "class": r.cls,
                            "final": r.final,
                            "delete_candidate": r.delete_candidate,
                            "sound": r.test.sound,
                            "margin": r.margin,
                            "smoke": r.test.smoke,
                            "conditional_skip": r.test.conditional_skip,
                            "evidence": [f"{h.cls}/{h.rule}: {h.quote}" for h in r.hits[:5]],
                            "markers": r.sequence_markers,
                            "witness": r.covering_witness,
                            "shared_assertions": len(signature(r)),
                        }
                        for r in results
                    ],
                },
                indent=2,
                sort_keys=True,
            )
        )
        return 0

    print(
        "per-file table — tests · class counts · delete candidates (review only) · dominant class\n"
    )
    header = (
        f"{'file':58} {'n':>3}  "
        + " ".join(f"{c.split('-')[0][:5]:>5}" for c in CLASSES)
        + f" {'cand':>5}"
    )
    print(header + "  dominant   evidence")
    for path in sorted(table):
        counts = table[path]
        dominant = max(CLASSES, key=lambda c: (counts.get(c, 0), -TIE_ORDER.index(c)))
        example = next((hit for r in lines[path] for hit in r.hits if hit.cls == dominant), None)
        ev = f"[{dominant}:{example.rule}] {example.quote[:64]}" if example else "—"
        if dominant == SEQUENCE:
            seq_res = next(
                (r for r in lines[path] if r.final == SEQUENCE and r.sequence_markers), None
            )
            if seq_res:
                ev = f"[sequence:{','.join(seq_res.sequence_markers)}] {seq_res.test.title[:52]}"
        cells = " ".join(f"{counts.get(c, 0):>5}" for c in CLASSES)
        n = sum(counts.values())
        print(f"{path:58} {n:>3}  {cells} {candidates_by_file.get(path, 0):>5}  {dominant:10} {ev}")

    move_active = sum(1 for r in active if r.final == PLAN)
    stay_active = sum(1 for r in active if r.final in (DOM, PIXELS))
    seq_active = sum(1 for r in active if r.final == SEQUENCE)
    print("\ncounts (final classes; delete-candidate is a review flag, not subtracted)")
    print(f"  tests             {total} in {len(table)} files")
    print(
        f"    active          {len(active)}  "
        f"(move {move_active}, stay {stay_active}, hand {seq_active})"
    )
    print(
        f"    test.fixme etc  {len(disabled_rows)}  "
        f"({', '.join(sorted({r.test.declared_as for r in disabled_rows})) or 'none'})"
    )
    print(f"  move (plan-level) {votes[PLAN]}")
    print(
        f"  stay (DOM+pixels) {votes[DOM] + votes[PIXELS]}  "
        f"({votes[DOM]} DOM, {votes[PIXELS]} pixels)"
    )
    print(f"  hand to Bombadil  {votes[SEQUENCE]}")
    print(f"  delete-candidate  {len(candidates)}  (review only; classes unchanged)")
    print(
        f"  loop/template-expanded declarations: {len(expanded)} "
        "(titles with ${}; runtime case count is higher, not enumerated)"
    )

    never_ci_candidates = [r for r in candidates if never_in_ci(r.test.file)]
    skip_candidates = [r for r in candidates if r.test.conditional_skip]
    one_candidates = [r for r in candidates if len(signature(r)) == 1]
    two_candidates = [r for r in candidates if len(signature(r)) <= 2]
    print(
        f"  candidates: {len(never_ci_candidates)} in never-in-CI files, "
        f"{len(skip_candidates)} conditionally skipped, "
        f"{len(one_candidates)} on 1 assertion, {len(two_candidates)} on <=2"
    )

    print("\ndelete candidates — review only; witness pair (final class unchanged)")
    for r in sorted(candidates, key=lambda r: (r.test.file, r.test.line)):
        tags = ""
        if never_in_ci(r.test.file):
            tags += " [never-in-CI]"
        if r.test.conditional_skip:
            tags += " [conditional-skip]"
        witness = r.covering_witness[0] if r.covering_witness else "?"
        print(
            f"  {r.test.file}:{r.test.line} [{r.final}] {r.test.title[:56]}"
            f"  <- {witness}  shared={len(signature(r))}{tags}"
        )

    ineligible = [r for r in results if never_in_ci(r.test.file)]
    smoke = [r for r in results if r.test.smoke]
    print("\n(a) does it run in CI")
    print(f"  @smoke (verify.yml, every push)   {len(smoke)} tests in {len(smoke_files)} files")
    print(f"  nightly.yml (CI-eligible, not @smoke) {total - len(smoke) - len(ineligible)}")
    print(f"  never in CI (playwright.config.ts testIgnore) {len(ineligible)}")
    print(f"  runs nowhere but a developer machine: {sorted({r.test.file for r in ineligible})}")
    conditional = sum(1 for r in results if r.test.conditional_skip)
    print(f"  conditionally skipped in body (corpus/env): {conditional}")

    print("\n(b) duplicated by an existing vitest/python test")
    literal_asserted = [k for k, v in twin_map.items() if v["kind"] == "literal-in-assertion"]
    name_only = [k for k, v in twin_map.items() if v["kind"] == "name-only"]
    print(f"  candidate by title tokens: {len(twin_map)} of {total}")
    print(
        "    literal in twin assertion (candidate, still not coverage proof): "
        f"{len(literal_asserted)}"
    )
    print(f"    name-only (candidate, not a proof):                              {len(name_only)}")
    for key in literal_asserted:
        twin = twin_map[key]
        print(
            f"    {key[:78]}\n      -> {twin['twin']} ({twin['score']}, {twin['literal_shared']})"
        )
    if args.twins:
        for key in name_only:
            twin = twin_map[key]
            print(f"    {key[:78]}\n      -> {twin['twin']} ({twin['score']}, name-only)")

    print(
        f"\nconfidence: {sum(1 for r in results if r.margin > 0)} of {total} decided outright, "
        f"{sum(1 for r in results if r.margin == 0)} on a tie "
        f"(tie-break order {', '.join(TIE_ORDER)})"
    )
    print(f"rules fired: {dict(Counter(h.rule for r in results for h in r.hits).most_common())}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
