"""`make measure TERM=<noun>`: which command prints a number about this thing, and where.

Two blind lanes were asked the same kind of question and both lost the same way. One found its
promise's *prose* in a minute and the *measurement* 25 minutes later, because it ranked files by
how often they say a word instead of asking **what prints a number about it**. The other spent 38
of its minutes finding a number that lives in a 420 MB column no document named a reader for.
`make concepts` answers "does a concept already exist" (`scripts/concepts.py`); this answers the
other half, "what prints a number about it, and what do I type".

    make measure TERM=spreads        # the reporters, the command, the file and the line
    make measure TERM=captions       # a noun no reporter prints: says so, and what is missing
    uv run python scripts/measure.py --index    # every topic this index can name

**Nothing here is a hand-written map.** A hand-written map is the thing this repository spent a
night removing, so every row is derived from the tree on the run:

- **reporter** -- a tracked module under `backend/app/curated/probes/`, `scripts/` or
  `scripts/edition_reel/` that has a `__main__` *and* prints a number (a `print`/`stdout.write`
  whose text carries a numeric format). Its command comes from its own docstring, or from the
  `make` target whose recipe runs it; its nouns come from its title sentence, its module name and
  its public function names, and the line it names is the first line that prints a number.
- **critic** -- a critic rule id (`refs.wrong_page`) whose head is a noun, at the line that raises
  it, printed by the command that takes `--rule` and counts findings by rule.
- **index** -- a row of `docs/composition-engine-operating.md`'s command table: the command it
  names and the nouns in its own description.
- **pin** -- a test that asserts a *number* about the noun (`assert capacity.caption == 0.024`),
  named by its node id. This is the row that exists when nothing prints the number: `tip_audit`'s
  own witness vocabulary ("or the test that pins it").

A term with no row is refused, exit 2, with the topics the index does name -- never an empty table
that reads as "nothing to see". A row that exists but cannot be run without an input says which
input in its `prints` column instead of pretending a placeholder is a command.

Exit codes: 0 rows printed; 2 no term, or a term no reporter prints a number about. Nothing is
written to disk and nothing is composed: this reads the tree.

What it cannot see: a number computed in a module that neither prints it nor has a test asserting
it (it is reachable only from a caller's own command), a noun the tree spells differently from the
way a person types it (the match is morphological: `spreads` finds `spread`), and a reporter whose
docstring is its only claim to printing -- the printed line is read from the source, the claim is
never trusted.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

#: The command index: the one document that maps a command to what it proves (`make explain` reads
#: it too). A row of its table is a command a person can type, so it is one of the four sources.
INDEX_DOC = "docs/composition-engine-operating.md"

#: Where a reporter can live. `dev/` is the development commands' own tree; `scripts/` is where a
#: measure gets kept once it outgrows a lane; `edition_reel/` is a package beside them.
REPORTER_ROOTS = ("backend/app/curated/probes", "scripts", "scripts/edition_reel")

#: The trees whose tests pin numbers. A test is a witness, never a reporter (see the docstring).
TEST_ROOTS = ("backend/tests", "scripts/tests", "harness/tests")

#: A print is a *reporter's* print when its text formats a number: a numeric format spec, or a
#: count. `print("done")` is not one, and the difference is the whole index.
NUMERIC = re.compile(
    r"\{[^{}]*(?::[^{}]*(?:\.\d+[fFeEgG%]|[dfxX]))"
    r"|%[.\d]*[dfeEgG]"
    r"|\b(?:len|sum|round|min|max|abs)\("
)

#: The words a noun match ignores: articles, joins, and the qualifiers every sentence has.
STOP = frozenset(
    re.findall(
        r"[a-z]+",
        """a an the and or of to in on for over under with without by from that this these those it
        its is are be was were as at into than then so not no but all any both each every more most
        less least one two three four five six seven eight nine ten how many much what which who
        whose new own same other only also just still yet very per via out up down off about after
        before when while where why can cannot could may might must shall should will would has
        have had do does did done here there thing things""",
    )
)

#: Kinds, best first: a command that prints the number beats a rule that computes it, which beats a
#: document that names a command, which beats a test that pins it. The bonus is what makes a
#: reporter outrank a test's headline noun (`spread`): a lane wants the command, not the assert.
KINDS = ("reporter", "critic", "index", "pin")
KIND_BONUS = {"reporter": 8, "critic": 7, "index": 3, "pin": 0}

#: Rows printed before the rest are counted instead: a table is a route, not a dump.
SHOWN = 8

#: How many `pin` rows survive beside the others: a test tree asserts thousands of numbers, and
#: the row a lane wants is the command, not the corpus.
PINS_SHOWN = 3


@dataclass(frozen=True)
class Row:
    """One thing that states a number about a noun, and the command that shows it."""

    noun: str
    kind: str
    path: str
    line: int
    command: str
    prints: str
    #: Every word this row answers to: the module name, its title sentence, its function names.
    tokens: frozenset[str]
    #: The words it *leads* with -- its title sentence and its own name. A passing mention in a
    #: long docstring is a mention; a headline is what the module says it is. Ranking on the flat
    #: set is how a lane that typed `spreads` got `make reap`: reap says "spread" somewhere.
    headline: frozenset[str] = frozenset()
    #: The words its public functions and classes are called: a rule named `refs` counts.
    names: frozenset[str] = frozenset()


def singular(word: str) -> str:
    """`spreads` -> `spread`, `varieties` -> `variety`: a person types the plural, code does not.

    A word that already ends in `-us`, `-is` or `-ss` is not a plural: `corpus`, `analysis` and
    `press` lose no letter, which is how the first version printed `corpu` as a topic.
    """
    word = word.lower()
    if word.endswith(("us", "is", "ss")):
        return word
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith(("ses", "xes", "ches", "shes")) and len(word) > 4:
        return word[:-2]
    if word.endswith("s") and len(word) > 3:
        return word[:-1]
    return word


def tokens(text: str) -> frozenset[str]:
    """The nouns a sentence answers to: both halves of a hyphenated word, singularised."""
    words: set[str] = set()
    for word in re.findall(r"[A-Za-z][A-Za-z_-]{2,}", text):
        for part in word.lower().split("-"):
            if part and part not in STOP and not part.isdigit():
                words.add(singular(part))
    return frozenset(words)


def _python_files(root: Path, *dirs: str) -> list[Path]:
    """Every tracked-looking module under these roots, sorted: a run measures the tree once."""
    found: list[Path] = []
    for relative in dirs:
        base = root / relative
        if not base.is_dir():
            continue
        for path in sorted(base.glob("*.py")):
            name = path.name
            if name.startswith("_") or name.startswith("test_") or name.endswith("_test.py"):
                continue
            found.append(path)
    return found


def _relative(root: Path, path: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def title_sentence(doc: str) -> str:
    """The first sentence of a docstring: what a module says it is, in its own words."""
    for paragraph in doc.strip().split("\n\n"):
        flat = " ".join(paragraph.split())
        if flat:
            return flat.split(". ")[0]
    return ""


def make_targets(root: Path) -> dict[str, str]:
    """module needle -> the `make` target whose recipe runs it, from the Makefile's own lines."""
    makefile = root / "Makefile"
    if not makefile.is_file():
        return {}
    found: dict[str, str] = {}
    target = ""
    for line in makefile.read_text(encoding="utf-8", errors="replace").splitlines():
        head = re.match(r"^([A-Za-z][\w-]*):", line)
        if head:
            target = head.group(1)
            continue
        if not target or not line.startswith("\t"):
            continue
        for needle in _module_needles(line):
            found.setdefault(_module_key(needle), target)
    return found


def _module_needles(line: str) -> list[str]:
    """The modules a recipe line runs: a `scripts/` path, or a `-m app.` dotted name."""
    needles = re.findall(r"scripts/[\w./-]+\.py", line)
    needles += ["-m " + name for name in re.findall(r"-m (app\.[\w.]+)", line)]
    return needles


def _module_key(needle: str) -> str:
    """The word a module answers to in the Makefile: its last name, without `.py`, singular."""
    cleaned = needle.replace("-m ", "").removesuffix(".py")
    return singular(cleaned.replace(".", "/").rstrip("/").split("/")[-1])


def _make_command(root: Path, module: str, targets: dict[str, str]) -> str:
    """The command a person types for this module: its make target, else the module itself.

    The make target wins: it is the shorter line, and it is the one that forwards `ARGS`
    (`make judge ARGS="--rule refs"`). A module with no target falls back to the command its own
    docstring documents, and then to the plain path.
    """
    stem = _module_key(module)
    if stem in targets:
        return f"make {targets[stem]}"
    return ""


def _module_command(module: str) -> str:
    """The command a module runs as, when nothing names it more briefly."""
    if module.startswith("scripts/"):
        return f"uv run python {module}"
    dotted = module.removesuffix(".py").replace("/", ".")
    if dotted.startswith("backend."):
        dotted = dotted.removeprefix("backend.")
    return f"uv run --project backend python -m {dotted}"


def _numeric_functions(tree: ast.AST, source: str) -> frozenset[str]:
    """Module functions that format a number: the helper a print writes out (`report(...)`).

    `probes/rhythm_report.py` prints `"\n".join(report(rhythm(...)))`: the print call itself
    carries no format spec, and the numbers are one function away. A reporter's line is the call
    that prints, and it is a *number's* line when what it prints formats one -- directly or
    through a
    function of the same module. Both halves are read from the source, neither from a claim.
    """
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and NUMERIC.search(
            ast.get_source_segment(source, node) or ""
        ):
            found.add(node.name)
    return frozenset(found)


def _printed_numbers(tree: ast.AST, source: str) -> tuple[int, str] | None:
    """The first line that prints a number, with its text: the line a row names.

    Three ways a print carries a number, all read from the source: the call formats one itself
    (`print(f"{score:.2f}")`), it writes a helper's result (`\"\\n\".join(report(...))`), or the
    module formats numbers somewhere and this is its first print (`scripts/judge.py` builds its
    lines in one function and prints them in `main`). A module that prints no number by any of
    the three is not a reporter, and `print("done")` never makes one.
    """
    helpers = _numeric_functions(tree, source)
    formats = bool(NUMERIC.search(source))
    fallback: tuple[int, str] | None = None
    first: tuple[int, str] | None = None
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = ast.unparse(node.func)
        if not (name.endswith("print") or name.endswith("stdout.write") or name == "write"):
            continue
        segment = " ".join((ast.get_source_segment(source, node) or "").split())[:110]
        if first is None or node.lineno < first[0]:
            first = (node.lineno, segment)
        if NUMERIC.search(segment):
            return node.lineno, segment
        calls = {
            getattr(inner.func, "id", getattr(inner.func, "attr", ""))
            for inner in ast.walk(node)
            if isinstance(inner, ast.Call)
        }
        if calls & helpers and fallback is None:
            fallback = (node.lineno, segment)
    if fallback is not None:
        return fallback
    return first if formats else None


def _documented_command(doc: str) -> str:
    """The command a docstring says to run, when it says one."""
    match = re.search(
        r"(uv run (?:\S+ )?python (?:-m [\w.]+|scripts/[\w./-]+\.py)|make [\w-]+)",
        doc,
    )
    return match.group(1) if match else ""


def reporter_rows(root: Path) -> list[Row]:
    """Every module that prints a number and the command that runs it, named by its own words."""
    targets = make_targets(root)
    rows: list[Row] = []
    for path in _python_files(root, *REPORTER_ROOTS):
        source = path.read_text(encoding="utf-8", errors="replace")
        if "__main__" not in source:
            continue
        try:
            tree = ast.parse(source)
        except SyntaxError:
            continue
        printed = _printed_numbers(tree, source)
        if printed is None:
            continue
        line, text = printed
        doc = ast.get_docstring(tree) or ""
        module = _relative(root, path)
        command = (
            _make_command(root, module, targets)
            or _documented_command(doc)
            or _module_command(module)
        )
        stem = path.stem
        leads = tokens(title_sentence(doc)) | tokens(stem.replace("_", " "))
        names: set[str] = set()
        for node in tree.body:
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and not (
                node.name.startswith("_")
            ):
                names |= tokens(node.name.replace("_", " ")[:40])
        words = frozenset(leads | names) | tokens(doc[:600])
        rows.append(
            Row(
                noun=singular(stem.replace("_", " ").split()[0]),
                kind="reporter",
                path=module,
                line=line,
                command=command,
                prints=f"prints {text}",
                tokens=words,
                headline=leads,
                names=frozenset(names),
            )
        )
    return rows


def index_rows(root: Path) -> list[Row]:
    """The command index's own table: one row per command, named by what its description says."""
    doc = root / INDEX_DOC
    if not doc.is_file():
        return []
    rows: list[Row] = []
    for number, line in enumerate(doc.read_text(encoding="utf-8").splitlines(), 1):
        if not line.startswith("| `"):
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        command = re.search(r"`([^`]+)`", cells[0])
        if not command or len(cells) < 2:
            continue
        what = " ".join(cells[1:])
        rows.append(
            Row(
                noun=next(iter(sorted(tokens(cells[0]))), ""),
                kind="index",
                path=INDEX_DOC,
                line=number,
                command=command.group(1).strip(),
                prints=f"the index says it proves: {what[:110]}",
                tokens=tokens(cells[0]) | tokens(what),
                headline=tokens(cells[0]),
            )
        )
    return rows


def _rule_printer(root: Path) -> tuple[str, Path] | None:
    """The module that takes `--rule` and prints numbers, with the command a person types."""
    targets = make_targets(root)
    for path in _python_files(root, *REPORTER_ROOTS):
        source = path.read_text(encoding="utf-8", errors="replace")
        if '"--rule"' not in source and "'--rule'" not in source:
            continue
        try:
            tree = ast.parse(source)
        except SyntaxError:
            continue
        if _printed_numbers(tree, source) is None:
            continue
        module = _relative(root, path)
        return _make_command(root, module, targets) or _module_command(module), path
    return None


def critic_rows(root: Path) -> list[Row]:
    """Every critic rule id, at the line that raises it, printed by the command that counts them."""
    printer = _rule_printer(root)
    if printer is None:
        return []
    command, _ = printer
    rows: list[Row] = []
    critic = root / "backend/app/curated/critic"
    for path in sorted(critic.rglob("*.py")) if critic.is_dir() else []:
        if path.name == "__init__.py":
            continue
        source = path.read_text(encoding="utf-8", errors="replace")
        for number, line in enumerate(source.splitlines(), 1):
            for code in re.findall(r'_row\(\s*"([a-z]+\.[a-z_.]+)"', line):
                head = code.split(".")[0]
                rows.append(
                    Row(
                        noun=singular(head),
                        kind="critic",
                        path=_relative(root, path),
                        line=number,
                        command=f'{command} ARGS="--plan <plan> --rule {head}"',
                        prints=(
                            f"counts the critic's `{code}` rows, one per page; "
                            "needs the plan it reads (--plan)"
                        ),
                        tokens=frozenset({singular(head)}) | tokens(code.replace(".", " ")),
                        headline=frozenset({singular(head)}),
                    )
                )
    return rows


def _compared_subject(node: ast.AST) -> ast.expr | None:
    """The side of a comparison that carries a domain number, when one side is a number.

    A program's *exit code* (`main([...]) == 2`) is not a domain number: it says a tool refused,
    and a row that named it would send a reader to an assertion about argument parsing. Neither
    is a literal string that happens to contain digits.
    """
    if not isinstance(node, ast.Compare) or len(node.ops) != 1:
        return None
    sides = [node.left, node.comparators[0]]
    for index, side in enumerate(sides):
        other = sides[1 - index]
        if isinstance(side, ast.Constant) and isinstance(side.value, int | float):
            if isinstance(other, ast.Call | ast.Constant):
                return None
            return other
    return None


def _expression_names(node: ast.AST) -> list[str]:
    """The identifiers an expression reads, in source order: `len(result.refs)` -> refs."""
    names: list[tuple[int, int, str]] = []
    for inner in ast.walk(node):
        if isinstance(inner, ast.Name):
            names.append((inner.lineno, inner.col_offset, inner.id))
        elif isinstance(inner, ast.Attribute):
            names.append((inner.lineno, inner.col_offset, inner.attr))
        elif isinstance(inner, ast.arg):
            names.append((inner.lineno, inner.col_offset, inner.arg))
    return [name for *_, name in sorted(names)]


def pin_rows(root: Path) -> list[Row]:
    """Every test that asserts a number about something: the row that exists with no reporter."""
    rows: list[Row] = []
    for relative in TEST_ROOTS:
        base = root / relative
        if not base.is_dir():
            continue
        for path in sorted(base.glob("test_*.py")):
            source = path.read_text(encoding="utf-8", errors="replace")
            try:
                tree = ast.parse(source)
            except SyntaxError:
                continue
            module = _relative(root, path)
            for scope, function in _test_functions(tree):
                for assertion in ast.walk(function):
                    if not isinstance(assertion, ast.Assert):
                        continue
                    subject = _compared_subject(assertion.test)
                    if subject is None:
                        continue
                    names = _expression_names(subject)
                    named = [name for name in names if name not in STOP and name not in _BUILTINS]
                    if not named:
                        continue
                    text = " ".join((ast.get_source_segment(source, assertion) or "").split())
                    rows.append(
                        Row(
                            noun=singular(named[-1]),
                            kind="pin",
                            path=module,
                            line=assertion.lineno,
                            command=f'uv run pytest "{module}::{scope}" -q',
                            prints=f"pins {text[:110]}",
                            tokens=frozenset(singular(name) for name in names),
                            headline=frozenset({singular(named[-1])}),
                        )
                    )
    return rows


_BUILTINS = frozenset(
    re.findall(
        r"[a-z]+",
        """len sum round min max abs sorted set list dict tuple str int float bool range enumerate
        zip any all isinstance type repr print""",
    )
)


def _test_functions(tree: ast.Module) -> list[tuple[str, ast.FunctionDef | ast.AsyncFunctionDef]]:
    """Every test function in a module with its node id: `Class::test`, else `test`."""
    found: list[tuple[str, ast.FunctionDef | ast.AsyncFunctionDef]] = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name.startswith(
            "test_"
        ):
            found.append((node.name, node))
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            for inner in node.body:
                if isinstance(inner, ast.FunctionDef) and inner.name.startswith("test_"):
                    found.append((f"{node.name}::{inner.name}", inner))
    return found


def build(root: Path = ROOT) -> list[Row]:
    """The index: four derived sources, one row per thing that states a number."""
    return reporter_rows(root) + critic_rows(root) + index_rows(root) + pin_rows(root)


def scored(rows: list[Row], term: str) -> list[Row]:
    """The rows that answer this term, best first: a headline match beats a passing mention."""
    want = singular(term.strip().lower())
    if not want:
        return []
    hits: list[tuple[tuple[int, int, str], Row]] = []
    for row in rows:
        if want == row.noun:
            score = 6
        elif want in row.headline:
            score = 5
        elif want in row.names:
            score = 3
        elif want in row.tokens:
            score = 2
        else:
            continue
        score += KIND_BONUS[row.kind]
        hits.append(((score, KINDS.index(row.kind), f"{row.path}:{row.line:06d}"), row))
    ordered = [
        row for _, row in sorted(hits, key=lambda pair: (-pair[0][0], pair[0][1], pair[0][2]))
    ]
    keep: list[Row] = []
    pins = 0
    for row in ordered:
        if row.kind == "pin":
            pins += 1
            if pins > PINS_SHOWN:
                continue
        keep.append(row)
    return keep


def topics(rows: list[Row]) -> list[str]:
    """What the index does name: the nouns of the commands, rules and the doc index."""
    named = {row.noun for row in rows if row.kind in ("reporter", "critic", "index") and row.noun}
    return sorted(named)


def _table(rows: list[Row], shown: int) -> list[str]:
    """One line per row: the noun, where the number is, the command, and what it prints."""
    head = f"{'noun':<18} {'kind':<8} {'file:line':<46} command"
    lines = [head, "-" * len(head)]
    width = max((len(f"{row.path}:{row.line}") for row in rows[:shown]), default=0)
    for row in rows[:shown]:
        where = f"{row.path}:{row.line}"
        lines.append(f"{row.noun:<18} {row.kind:<8} {where:<{width}}  {row.command}")
        lines.append(f"{'':<18} {'':<8} {'':<{width}}  -> {row.prints}")
    return lines


def render(term: str, rows: list[Row], everything: list[Row], limit: int = SHOWN) -> list[str]:
    """The answer: the table, then the one command to type next, then what is not covered."""
    lines = [f"measure {singular(term)}: {len(rows)} row(s) state a number about it", ""]
    lines += _table(rows, limit)
    if len(rows) > limit:
        lines.append(f"  ... and {len(rows) - limit} more row(s); --all prints every one")
    best = rows[0] if rows else None
    if best is not None:
        lines += ["", f"Next: {best.command}"]
        if " <" in best.command:
            lines.append(
                "  (this command needs the input its own tool names; the `prints` column says "
                "which)"
            )
    if not any(row.kind in ("reporter", "critic") for row in rows):
        lines += [
            "",
            "missing: no reporter in this tree prints a number about this noun -- the number it",
            "has is pinned by a test above, so read the file that computes it before quoting it.",
        ]
    return lines


def refusal(term: str, rows: list[Row]) -> list[str]:
    """The honest answer for a noun nothing measures: exit 2, with what the index does name."""
    named = topics(rows)
    return [
        f"no reporter prints a number about {singular(term.strip().lower())!r} -- here is what the",
        f"index does name ({len(named)}):",
        "  " + ", ".join(named),
        "",
        "the row that would have answered lists it as a noun the tree prints: a `__main__` module",
        "printing a number, a critic rule id, a command in the index, or a test asserting one.",
    ]


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    """Print the rows for one term, or refuse by name; see the docstring for the exit codes."""
    parser = argparse.ArgumentParser(description="what prints a number about a domain noun")
    parser.add_argument("term", nargs="?", default="", help="the domain noun, e.g. spreads")
    parser.add_argument("--all", action="store_true", help="print every row, not the first eight")
    parser.add_argument("--index", action="store_true", help="every topic the index can name")
    parser.add_argument("--json", action="store_true", help="the rows as data, for a caller")
    arguments = parser.parse_args(argv)

    rows = build(root)
    if arguments.index:
        named = topics(rows)
        print(f"{len(named)} topic(s) this index can name, {len(rows)} row(s) behind them:")
        if arguments.json:
            print(json.dumps([row.__dict__ | {"tokens": sorted(row.tokens)} for row in rows]))
        else:
            print("  " + ", ".join(named))
        return 0
    if not arguments.term:
        parser.print_usage(sys.stderr)
        print(
            "measure: name the noun you want a number for, e.g. `make measure TERM=spreads`",
            file=sys.stderr,
        )
        return 2
    found = scored(rows, arguments.term)
    if not found:
        print("\n".join(refusal(arguments.term, rows)))
        return 2
    if arguments.json:
        print(json.dumps([row.__dict__ | {"tokens": sorted(row.tokens)} for row in found]))
        return 0
    limit = len(found) if arguments.all else SHOWN
    print("\n".join(render(arguments.term, found, rows, limit)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
