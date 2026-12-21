"""The red the coverage rule must be able to produce: a mention is not an emission assertion.

`_covering_in`'s name rule lives in `test_reason_coverage.py`; its falsifier pair lives here, on the
planted tree that file already builds (`_plant`), because that file sits at its own size ceiling and
a rule with only one direction of proof is the shape that let the matte refusals ship untested.

Both directions are real, measured by re-running these shapes under the wrong rule:

    rule            mention covered   emission covered
    this one        False (as asked)  True  (as asked)
    old name rule   True  -> red      True
    no whitelist    False             False -> red
"""

from __future__ import annotations

import textwrap
from pathlib import Path

from tests.test_reason_coverage import _plant, uncovered


def _name_the_code(tests: Path, body: str, before: str = "") -> None:
    """Replace the planted test with `before` at module level and `body` inside one test."""
    stated = textwrap.indent(textwrap.dedent(body).strip(), "    ")
    lead = textwrap.dedent(before).strip()
    (tests / "test_probe.py").write_text(
        "from app.pkg.excuses import refuse\n\n\n"
        + (lead + "\n\n\n" if lead else "")
        + "def test_probe() -> None:\n"
        + stated
        + "\n",
        encoding="utf-8",
    )


def test_naming_a_code_in_the_data_a_test_feeds_is_not_coverage(tmp_path: Path) -> None:
    """A mention is not an emission assertion: what a test hands the product is input.

    The shape measured on 14 Dec in `test_curated_critic_space`: a reason is built as the *input*
    to the critic, and the assert reads `codes("room") == []` -- the absence of a different code.
    The old rule collected every name under an assert, so that mention covered the code and the
    allowlist row for it went stale.
    """
    app, tests = _plant(tmp_path, blaming=False)
    _name_the_code(
        tests,
        """
        stated = as_an_input("probe.new_refusal")
        assert complaints(stated) == []
        """,
        before='''
        def as_an_input(code: str) -> dict:
            """Stand-in for the product's own reason constructor: it takes the code as input."""
            return {"kind": "limit", "code": code}


        def complaints(record: dict) -> list:
            """Stand-in for the critic: the codes it complains about, never the input's own."""
            return [] if record["code"] != "probe.unrelated" else ["probe.unrelated"]
        ''',
    )
    assert "probe.new_refusal" in uncovered(app, tests), "a mention is not a witness"


def test_an_assertion_of_a_code_still_covers_through_a_plumbing_call(tmp_path: Path) -> None:
    """And the other direction: expected data the assert compares still covers the code.

    `assert [r.code for r in made.reasons] == list(CAPABILITIES)` is how real tests assert an
    emission; `list`/`set`/`sorted` only reshape the expected side, so the rule must keep it.
    """
    app, tests = _plant(tmp_path, blaming=False)
    _name_the_code(
        tests,
        """
        made = [refuse().code]
        assert made == sorted(CODES)
        """,
        before='CODES = ["probe.new_refusal"]',
    )
    assert "probe.new_refusal" not in uncovered(app, tests), "an emission assertion covers"
