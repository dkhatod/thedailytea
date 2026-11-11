"""The workbench's words: every reason code is declared, and says what it means."""

import re
from pathlib import Path

from composition_workbench.experimental import terms

EXPERIMENTAL = Path(__file__).parents[1] / "experimental"

CODE_LITERAL = re.compile(r'"code":\s*"([a-z][a-z-]*)"')


def test_every_code_a_module_writes_is_declared():
    """A reason code is a word in one dictionary, not a string at a call site.

    The wall, the packet and a task's evidence all render codes; an undeclared one
    is a word nobody reviewed, and it reads as noise. This scans the modules for
    code literals so a new reason cannot slip in unregistered.
    """
    written: dict[str, str] = {}
    for path in EXPERIMENTAL.glob("*.py"):
        for code in CODE_LITERAL.findall(path.read_text()):
            written.setdefault(code, path.name)
    undeclared = {code: where for code, where in written.items() if code not in terms.REASONS}
    assert not undeclared, f"undeclared reason codes: {undeclared}"


def test_every_declared_code_says_what_it_means():
    """One line of meaning each: a code with no sentence cannot be shown to a reader."""
    for code, meaning in terms.REASONS.items():
        assert code == code.lower(), code
        assert meaning and meaning[0].islower(), code
        assert len(meaning) <= 60, f"{code}: keep the meaning to one line"


def test_a_reason_refuses_a_word_outside_the_vocabulary():
    """Vocabulary that cannot say no is a convention, not a contract."""
    import pytest

    with pytest.raises(ValueError):
        terms.reason("voice", "not-a-code")
    with pytest.raises(ValueError):
        terms.reason("not-a-kind", terms.CODE_TYPE_LED)
    built = terms.reason(terms.KIND_PAGE, terms.CODE_SHORT_FOR_MATERIAL, free=3)
    assert built == {
        "kind": "page",
        "code": "short-for-material",
        "params": {"free": 3},
    }
