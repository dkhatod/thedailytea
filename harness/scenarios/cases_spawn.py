"""The spawn/pin counter, case by case: every spelling of a child, and the one result type.

The counter is `raw_spawns` in `harness/tests/test_primitive_duplication.py` -- the function whose
answer is the pin in `OUTSIDE_PINS`. It counts *calls on a name bound to `subprocess`*, so a case is
a list of statements and the label is the number of them that start a child. The pair the 15 Dec
defect needs is here: `popen` is 1 and `completedprocess` is 0, and the same result type bound by
name is 0 too -- the mutation that found the second spelling.

The counter has no precision axis: an integer answer is exactly as right or as wrong as its
difference, and `run.py` prints `—` for it rather than inventing a ratio.
"""

from __future__ import annotations

from harness.scenarios.cases import Case

#: The file every spawn case is written to; the counter reads a path, not a tree.
SUBJECT = "subject.py"


def _case(name: str, mutation: str, parts: list[tuple[str, bool]]) -> Case:
    """A file built from `(statement, is_a_spawn)` parts; the label is the marked statements.

    The label is derived from the parts, not counted by the instrument under test: each statement is
    written knowing whether it starts a child, and the expectation is the sum of that knowledge.
    """
    return Case(
        name=name,
        mutation=mutation,
        files={SUBJECT: "\n".join(code for code, _ in parts) + "\n"},
        observe={"sweep": "spawn", "file": SUBJECT},
        expect={"count": sum(1 for _, is_spawn in parts if is_spawn)},
    )


CASES: tuple[Case, ...] = (
    _case(
        "popen-is-a-spawn",
        "import subprocess; subprocess.Popen([...])",
        [("import subprocess", False), ("subprocess.Popen(['ls'])", True)],
    ),
    _case(
        "completedprocess-is-not-a-spawn",
        "the 15 Dec defect: subprocess.CompletedProcess is a result, not a child",
        [("import subprocess", False), ("subprocess.CompletedProcess(['ls'], 0)", False)],
    ),
    _case(
        "completedprocess-beside-a-real-spawn",
        "a file that spawns once and builds one result",
        [
            ("import subprocess", False),
            ("subprocess.Popen(['ls'])", True),
            ("subprocess.CompletedProcess(['ls'], 0)", False),
        ],
    ),
    _case(
        "run-is-a-spawn",
        "subprocess.run, the method the counter was written for",
        [("import subprocess", False), ("subprocess.run(['ls'])", True)],
    ),
    _case(
        "check-output-is-a-spawn",
        "a method nobody listed when the counter asked for .run",
        [("import subprocess", False), ("subprocess.check_output(['ls'])", True)],
    ),
    _case(
        "call-is-a-spawn",
        "subprocess.call, same class, third spelling",
        [("import subprocess", False), ("subprocess.call(['ls'])", True)],
    ),
    _case(
        "module-alias-is-a-spawn",
        "import subprocess as sp; sp.Popen(...) -- bound by name, not by attribute",
        [("import subprocess as sp", False), ("sp.Popen(['ls'])", True)],
    ),
    _case(
        "from-import-is-a-spawn",
        "from subprocess import run as r; r(...) -- the call has no attribute at all",
        [("from subprocess import run as r", False), ("r(['ls'])", True)],
    ),
    _case(
        "imported-result-is-not-a-spawn",
        "CompletedProcess bound by name: the same result type, the other spelling",
        [
            ("from subprocess import CompletedProcess", False),
            ("CompletedProcess(['ls'], 0)", False),
        ],
    ),
    _case(
        "docstring-mention-is-not-a-spawn",
        "the counter parses syntax, so prose about a spawn is prose",
        [('"""We used subprocess.run(["ls"]) once."""', False), ("VALUE = 1", False)],
    ),
    _case(
        "comment-mention-is-not-a-spawn",
        "a commented-out call spawns nothing",
        [("# subprocess.Popen(['ls'])", False), ("VALUE = 1", False)],
    ),
    _case(
        "string-mention-is-not-a-spawn",
        "fixture text that writes a Popen is not a raw spawner",
        [("SRC = \"subprocess.run(['ls'])\"", False)],
    ),
    _case(
        "own-run-is-not-a-spawn",
        "a local run() the module defines itself is not subprocess",
        [("def run(argv):\n    return argv", False), ("run(['true'])", False)],
    ),
    _case(
        "os-system-is-not-this-counter",
        "os.system starts a child too, and it is outside this counter's contract",
        [("import os", False), ("os.system('ls')", False)],
    ),
)
