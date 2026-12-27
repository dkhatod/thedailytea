"""The ownership index: what this tree's modules declare, derived per run from five sources.

`scripts/owns.py` is the page a reader gets (`make owns TERM=enlarge`); this module is the index it
reads. The split is the 700-line ceiling, and it is the honest shape: this half is *derivation*
(AST reads, the word families, one function per source) and that half is *the answer* (the ranking,
the bridge, the refusal, the table). Nothing here decides what a reader sees.

Five sources, one row shape:

* `contract` -- a symbol a `contracts/` module declares: the tree's vocabulary, plus the first
  sentence of its docstring, which is what it says it is.
* `check` -- a row of the critic's rule registry (`critic/rules/__init__.py`), resolved through the
  registry's own imports to the function that runs it. The rule id is the word verdicts print.
* `rule` -- a top-level decision function outside `contracts/` (where the word is applied or
  refused), and a contract module's own title line.
* `constant` -- a module-level constant, and a style row's `code` or key path: the rate a desk sets.
* `test` -- the test that names the word: the witness, never the owner.

A row carries its `names` (the words in the identifier: the tightest claim it makes) beside its
`words` (its prose too), because a page that ranks a prose mention level with a name is how
`make owns air` once answered with every broadcast time in the tree (`aired_from`).
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from pathlib import Path

from measure import singular  # pyrefly: ignore[missing-import]  # one owner for a typed plural

ROOT = Path(__file__).resolve().parents[1]

CURATED = "backend/app/curated"
CONTRACTS = f"{CURATED}/contracts"
RULE_REGISTRY = f"{CURATED}/critic/rules/__init__.py"
RULE_DIR = f"{CURATED}/critic/rules"
STYLES = f"{CURATED}/styles"
APP = "backend/app"
TEST_ROOTS = ("backend/tests", "scripts/tests", "harness/tests")

#: Centrality: the vocabulary first, then what enforces it, then where it is decided, then the
#: value a desk sets, then the witness. The number is the sort key, never printed.
KINDS = {"contract": 0, "check": 1, "rule": 2, "constant": 3, "test": 4}

#: Rows printed before the rest are counted: this is a route, not a dump.
SHOWN = 10

#: Witnesses printed beside the owners: a test tree names every rule, and the row a lane wants is
#: the owner, not the assertion.
TESTS_SHOWN = 2

#: A bridge word must be *specific*: a word that half the tree declares ("run", "page", "band")
#: shares a line with everything and says nothing. Above this many declaring units it is dropped.
SPECIFIC_MAX = 8

#: And it must be used: a word one docstring writes is that docstring's flourish ("blurry",
#: "fetching"), not the tree's word for a concept. Two vocabulary units share a word.
MIN_DECLARED = 2

#: Bridge words named: every word the vocabulary shares a line with the term, up to this many.
#: The list is the point -- a ranking that silently drops the one word the reader needs (`upscaled`
#: is fifth on this tree, behind `plate` and `poster`) is the green empty table wearing a suit.
BRIDGES = 12

#: Owners printed per bridge word: the module that states it in words, then the row that names it.
BRIDGE_OWNERS = 2

#: The words a sentence uses that name nothing: articles, joins, and the qualifiers every sentence
#: has. Kept small on purpose — a stop list that grows is a hand-written map wearing a hat.
STOP = frozenset(
    [
        "a",
        "an",
        "the",
        "and",
        "or",
        "of",
        "to",
        "in",
        "on",
        "for",
        "over",
        "under",
        "with",
        "without",
        "by",
        "from",
        "that",
        "this",
        "these",
        "those",
        "it",
        "its",
        "is",
        "are",
        "be",
        "was",
        "were",
        "as",
        "at",
        "into",
        "than",
        "then",
        "so",
        "not",
        "no",
        "but",
        "all",
        "any",
        "both",
        "each",
        "every",
        "more",
        "most",
        "less",
        "least",
        "one",
        "two",
        "three",
        "four",
        "five",
        "six",
        "seven",
        "eight",
        "nine",
        "ten",
        "how",
        "many",
        "much",
        "what",
        "which",
        "who",
        "whose",
        "new",
        "own",
        "same",
        "other",
        "only",
        "also",
        "just",
        "still",
        "yet",
        "very",
        "per",
        "via",
        "out",
        "up",
        "down",
        "off",
        "about",
        "after",
        "before",
        "when",
        "while",
        "where",
        "why",
        "can",
        "cannot",
        "could",
        "may",
        "might",
        "must",
        "shall",
        "should",
        "will",
        "would",
        "has",
        "have",
        "had",
        "do",
        "does",
        "did",
        "done",
        "here",
        "there",
        "thing",
        "things",
        "if",
        "same",
        "every",
        "may",
        "must",
        "only",
        "also",
        "each",
        "other",
        "well",
        "make",
        "made",
        "use",
        "used",
        "def",
        "self",
        "return",
        "none",
        "true",
        "false",
        "assert",
        "dict",
        "list",
        "str",
        "int",
        "float",
        "len",
        "print",
        "none",
    ]
)


#: Centrality: the vocabulary first, then what enforces it, then where it is decided, then the
#: value a desk sets, then the witness. The number is the sort key, never printed.
KINDS = {"contract": 0, "check": 1, "rule": 2, "constant": 3, "test": 4}

#: Suffixes a word loses to meet its family: `enlarged`, `enlargement` and `enlarging` are one word
#: for a reader, and the tree spells them all. A stem is never shorter than four characters, so
#: `air` keeps its own tail and `refs` does not collapse onto `re`.
SUFFIXES = ("ings", "ing", "ements", "ement", "ments", "ment", "ers", "er", "ed", "es", "s")


def stem(word: str) -> str:
    """The family a word belongs to: `enlarged` -> `enlarg`, `captions` -> `caption`.

    A trailing `e` goes too, because the tree's own spelling is the shortest form: `enlarge`,
    `enlarged` and `enlargement` are one family, and so are `upscale` and `upscaled` -- the
    rule `contracts/picture_scale.py` states in prose beside its `enlarged_*` fields.
    """
    word = re.split(r"[-_]", word.lower())[-1] or word.lower()
    for suffix in SUFFIXES:
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            word = word[: -len(suffix)]
            break
    if word.endswith("e") and len(word) - 1 >= 4:
        word = word[:-1]
    return word


def words(text: str) -> frozenset[str]:
    """The words a sentence answers to: camel, hyphen and underscore split, singularised."""
    found: set[str] = set()
    for token in re.findall(r"[A-Za-z][A-Za-z_-]{2,}", text):
        spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", token)
        for part in re.split(r"[-_]", spaced.lower()):
            if part and part not in STOP and not part.isdigit():
                found.add(singular(part))
    return frozenset(found)


def forms(word: str) -> frozenset[str]:
    """Every family a word answers to: itself, its singular, and both stemmed.

    Four forms, because the tree spells one word four ways and none of them may be guessed from
    the other: `refs` (the field), `ref` (the singular a reader types), `captions`/`caption`, and
    `enlarged`/`enlarge`. Nothing looser is allowed: a prefix rule answered `make owns air` with
    765 rows, every broadcast time in the tree (`aired_from`), on the first run.
    """
    base = word.strip().lower()
    single = singular(base)
    return frozenset({base, single, stem(base), stem(single)})


def reaches(term_forms: frozenset[str], word: str) -> bool:
    """Whether a declared word is the term: the two families overlap."""
    return not term_forms.isdisjoint(forms(word))


@dataclass(frozen=True)
class Owner:
    """One place in the tree that owns a word: where it is, what it is called, how it owns it."""

    kind: str
    path: str  # repo-relative, as a reader types it
    line: int
    name: str  # the identifier it is called by *there*
    names: frozenset[str]  # the words in that identifier: the tightest claim the row makes
    words: frozenset[str]  # every word this row answers to, its prose included
    why: str = ""  # the evidence: what the row declares, or the bridge line

    def rank(self, wanted: frozenset[str]) -> tuple[int, int, str, int]:
        """Centrality: the kind first, then whether the row's own *name* is the word.

        Kind first on purpose: a test that names a rule is the witness, and a witness never
        outranks the code it asserts -- a lane reading top-to-bottom wants the vocabulary.
        """
        named = 0 if any(reaches(wanted, word) for word in self.names) else 1
        return (KINDS[self.kind], named, self.path, self.line)


def _relative(root: Path, path: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def _python_files(root: Path, *dirs: str) -> list[Path]:
    """Every module under these roots, sorted: one run measures the tree once."""
    found: list[Path] = []
    for directory in dirs:
        base = root / directory
        if base.is_dir():
            found += [path for path in sorted(base.rglob("*.py")) if "__pycache__" not in str(path)]
    return found


def _named(node: ast.AST) -> frozenset[str]:
    """The words in a symbol's own name: the tightest claim it makes about a word."""
    return words(getattr(node, "name", ""))


def _said(node: ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef) -> frozenset[str]:
    """The words in a symbol's first docstring paragraph: what it says it is."""
    return words((ast.get_docstring(node) or "").split("\n\n")[0])


def _module_words(path: Path, tree: ast.Module) -> frozenset[str]:
    """The words a module's own name and title sentence declare."""
    return words(path.stem + " " + " ".join((ast.get_docstring(tree) or "").split("\n\n")[:1]))


def _prose(tree: ast.Module, source: str) -> list[tuple[int, str]]:
    """Every docstring line and every `#:` comment, with the line number it sits on."""
    lines: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
            doc = ast.get_docstring(node, clean=False)
            if doc and node.body:
                start = getattr(node.body[0], "lineno", 1)
                lines += [(start + index, text) for index, text in enumerate(doc.splitlines())]
    for index, text in enumerate(source.splitlines(), 1):
        stripped = text.strip()
        if stripped.startswith("#"):
            lines.append((index, stripped.lstrip("#: ")))
    return lines


def contract_rows(root: Path) -> list[Owner]:
    """The vocabulary: the symbols a contracts module declares, and the rule its title states."""
    rows: list[Owner] = []
    for path in _python_files(root, CONTRACTS):
        if path.name == "__init__.py":
            continue
        source = path.read_text()
        tree = ast.parse(source)
        where = _relative(root, path)
        doc = ast.get_docstring(tree) or ""
        if doc:
            said = words(doc)
            rows.append(
                Owner(
                    "rule",
                    where,
                    tree.body[0].lineno,
                    path.stem,
                    _named_stem(path),
                    said,
                    "module docstring",
                )
            )
        for node in tree.body:
            if isinstance(node, ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
                named, said = _named(node), _said(node)
                rows.append(Owner("contract", where, node.lineno, node.name, named, named | said))
                for child in node.body:
                    if isinstance(child, ast.AnnAssign) and isinstance(child.target, ast.Name):
                        rows.append(
                            Owner(
                                "contract",
                                where,
                                child.lineno,
                                child.target.id,
                                words(child.target.id),
                                words(child.target.id),
                            )
                        )
            elif isinstance(node, ast.Assign | ast.AnnAssign):
                name = _assign_name(node)
                if name:
                    rows.append(
                        Owner("constant", where, node.lineno, name, words(name), words(name))
                    )
    return rows


def _named_stem(path: Path) -> frozenset[str]:
    """The words a module's file name declares: `picture_scale` -> picture, scale."""
    return words(path.stem)


def _assign_name(node: ast.Assign | ast.AnnAssign) -> str:
    """The name a module-level assignment binds, when it binds one simple name."""
    target = node.target if isinstance(node, ast.AnnAssign) else node.targets[0]
    if isinstance(target, ast.Name):
        return target.id
    return ""


def check_rows(root: Path) -> list[Owner]:
    """The critic's registry, resolved to the function it runs: the re-check, by rule id."""
    registry = root / RULE_REGISTRY
    if not registry.exists():
        return []
    tree = ast.parse(registry.read_text())
    aliases: dict[str, str] = {}
    rules: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level == 1 and node.module is None:
            aliases.update({alias.name: alias.name for alias in node.names})
        if isinstance(node, ast.Assign) and _assign_name(node) == "RULES":
            rules.update(_registry_rows(node))
    definitions = _rule_definitions(root, aliases)
    rows: list[Owner] = []
    for rule_id, attribute in rules.items():
        module_name, _, function = attribute.partition(".")
        module = aliases.get(module_name, module_name)
        found = definitions.get((module, function))
        if found is None:
            continue
        where, line, named, said = found
        rows.append(
            Owner(
                "check",
                where,
                line,
                f"{module_name}.{function}",
                named | words(rule_id),
                named | said | words(rule_id),
                "rule id",
            )
        )
    return rows


def _registry_rows(node: ast.Assign) -> dict[str, str]:
    """`{"air": space.air, ...}` read as a dict of rule id -> attribute, never executed."""
    value = node.value
    if not isinstance(value, ast.Dict):
        return {}
    pairs: dict[str, str] = {}
    for key, item in zip(value.keys, value.values, strict=False):
        if (
            isinstance(item, ast.Attribute)
            and isinstance(item.value, ast.Name)
            and isinstance(key, ast.Constant)
            and isinstance(key.value, str)
        ):
            pairs[key.value] = f"{item.value.id}.{item.attr}"
    return pairs


def _rule_definitions(
    root: Path, aliases: dict[str, str]
) -> dict[tuple[str, str], tuple[str, int, frozenset[str], frozenset[str]]]:
    """Every function in a critic rule module, by (module, function): path, line, name and words."""
    del aliases  # the registry's own aliases decide the lookup; the modules are found by stem
    found: dict[tuple[str, str], tuple[str, int, frozenset[str], frozenset[str]]] = {}
    for path in _python_files(root, RULE_DIR):
        for node in ast.parse(path.read_text()).body:
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                found[(path.stem, node.name)] = (
                    _relative(root, path),
                    node.lineno,
                    _named(node),
                    _said(node),
                )
    return found


def rule_rows(root: Path) -> list[Owner]:
    """Top-level decision functions outside `contracts/`: where the rule is applied or refused."""
    rows: list[Owner] = []
    for path in _python_files(root, APP):
        relative = _relative(root, path)
        if relative.startswith(CONTRACTS):
            continue
        try:
            tree = ast.parse(path.read_text())
        except SyntaxError:
            continue
        for node in tree.body:
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
                named, said = _named(node), _said(node)
                rows.append(Owner("rule", relative, node.lineno, node.name, named, named | said))
            elif isinstance(node, ast.Assign | ast.AnnAssign):
                name = _assign_name(node)
                if name:
                    rows.append(
                        Owner("constant", relative, node.lineno, name, words(name), words(name))
                    )
    return rows


def style_rows(root: Path) -> list[Owner]:
    """The rate a desk sets: every code and every named key in the style data, never a value.

    A style row's *identifier* is its key path (`facts.picture.caption`) or its `code`
    (`picture.loupe`) — the name a designer tuned and the colophon cites. The numeric value beside
    it is the desk's, not the owner's, so it is never matched: `make owns 1.4` is not a question.
    """
    rows: list[Owner] = []
    base = root / STYLES
    if not base.is_dir():
        return rows
    for path in sorted(base.rglob("*.json")):
        where = _relative(root, path)
        for index, line in enumerate(path.read_text().splitlines(), 1):
            for match in re.finditer(r'"(code|path)"\s*:\s*"([^"]+)"', line):
                value = match.group(2)
                rows.append(
                    Owner(
                        "constant",
                        where,
                        index,
                        value,
                        words(value),
                        words(value + " " + path.stem),
                        "style row",
                    )
                )
            for match in re.finditer(r'^\s*"([a-z][a-z0-9_]*(?:-[a-z0-9_]+)*)"\s*:', line):
                name = match.group(1)
                if name in ("code", "path", "why"):
                    continue
                rows.append(
                    Owner(
                        "constant",
                        where,
                        index,
                        name,
                        words(name),
                        words(name + " " + path.stem),
                        "style key",
                    )
                )
    return rows


def test_rows(root: Path) -> list[Owner]:
    """The witness: a test function that names the word, or asserts the symbol that owns it."""
    rows: list[Owner] = []
    for path in _python_files(root, *TEST_ROOTS):
        if not path.name.startswith("test_"):
            continue
        try:
            tree = ast.parse(path.read_text())
        except SyntaxError:
            continue
        where = _relative(root, path)
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name.startswith(
                "test_"
            ):
                named, said = _named(node), _said(node)
                rows.append(Owner("test", where, node.lineno, node.name, named, named | said))
    return rows


def index(root: Path = ROOT) -> list[Owner]:
    """Every ownership row this tree declares. One run, five sources, no map."""
    return (
        contract_rows(root)
        + check_rows(root)
        + rule_rows(root)
        + style_rows(root)
        + test_rows(root)
    )


def vocabulary(rows: list[Owner]) -> list[Owner]:
    """The rows that hold the tree's vocabulary: contracts, the critic's checks, the decision rules.

    A bridge word has to be a word this tree uses as a name, not an adjective that shares a line by
    accident: on the first rarity-ranked run the bridge for `enlarge` answered `blurry`, and a
    witness's or a comment's word proves nothing about what the vocabulary calls a concept.
    """
    return [
        row
        for row in rows
        if row.kind in ("contract", "check")
        or (row.kind == "rule" and row.path.startswith(CONTRACTS))
    ]


def declaring_counts(rows: list[Owner]) -> dict[str, int]:
    """How many units declare each word family: the idf every bridge word is weighed with."""
    counts: dict[str, int] = {}
    for row in rows:
        for word in {stem(each) for each in row.words}:
            counts[word] = counts.get(word, 0) + 1
    return counts
