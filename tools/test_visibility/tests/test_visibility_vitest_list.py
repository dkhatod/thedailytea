"""The template claim must absorb expansions and nothing else.

Each case here is a signal option A is allowed to remove (a rendered row that
the list cannot name) next to one it must keep (an outcome no template
explains, a template that rendered nothing, a literal title that only looks
parameterized).
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

from tools.test_visibility.vitest import JsonCase, JunitCase  # noqa: E402
from tools.test_visibility.vitest_list import (  # noqa: E402
    claim_rendered_rows,
    template_pattern,
)


def json_case(name: str, status: str = "passed", file: str = "a.test.ts") -> JsonCase:
    return JsonCase(file, name, status, 1, False)


def junit_case(name: str, status: str = "passed", file: str = "a.test.ts") -> JunitCase:
    return JunitCase(file, name, status, 1, "a.test.ts")


def test_pattern_is_none_for_literal_titles() -> None:
    # A percent that is not a conversion, and a title with no placeholder at
    # all, must take the plain path: otherwise a literal title could never
    # match its own row.
    assert template_pattern("suite > returns 100% of rows") is None
    assert template_pattern("suite > returns 50% off") is None
    assert template_pattern("suite > plain") is None


def test_pattern_matches_every_rendered_form() -> None:
    pattern = template_pattern("suite > rejects id %j")
    assert pattern is not None
    assert pattern.fullmatch('suite > rejects id ""')
    assert pattern.fullmatch("suite > rejects id 1")
    # A dot in the rendered value is not a regex wildcard on the literal side.
    pattern = template_pattern("suite > reads v1.2 %s now")
    assert pattern is not None
    assert pattern.fullmatch("suite > reads v1.2 x now")
    assert not pattern.fullmatch("suite > reads v1x2 x now")
    obj = template_pattern("suite > accepts $id and $user.name")
    assert obj is not None
    assert obj.fullmatch("suite > accepts a and Ada")


def test_expansion_claims_both_reports_and_leaves_the_rest() -> None:
    json_cases = [
        json_case('suite > rejects id ""'),
        json_case("suite > rejects id 1", "failed"),
        json_case("suite > unrelated", "skipped"),
    ]
    junit_cases = [
        junit_case('suite > rejects id ""'),
        junit_case("suite > rejects id 1", "failed"),
        junit_case("suite > unrelated", "skipped"),
        junit_case("other.test.ts > rejects id 2"),
    ]
    claimed = claim_rendered_rows("suite > rejects id %j", "a.test.ts", json_cases, junit_cases)
    assert [name for name, _, _ in claimed] == ['suite > rejects id ""', "suite > rejects id 1"]
    assert all(json is not None and junit is not None for _, json, junit in claimed)
    # Nothing else may be consumed: the orphan accounting decides those.
    assert [case.canonical_name for case in json_cases] == ["suite > unrelated"]
    assert [case.name for case in junit_cases] == [
        "suite > unrelated",
        "other.test.ts > rejects id 2",
    ]


def test_template_that_rendered_nothing_claims_nothing() -> None:
    # Zero rows keeps the template as its own unit, so the existing
    # silent_omission issue (and rc=2) still fires.
    assert claim_rendered_rows("suite > rejects id %j", "a.test.ts", [], []) == []
    assert claim_rendered_rows("suite > plain", "a.test.ts", [json_case("x")], []) == []


def test_junit_only_row_still_lands() -> None:
    claimed = claim_rendered_rows(
        "suite > rejects id %j", "a.test.ts", [], [junit_case('suite > rejects id ""')]
    )
    assert [(name, json, junit is not None) for name, json, junit in claimed] == [
        ('suite > rejects id ""', None, True)
    ]


def test_template_with_no_outcome_is_still_a_silent_omission() -> None:
    """The one blind case expansion must not swallow (reconcile, no vitest run)."""
    from tools.test_visibility.vitest import (
        Discovery,
        DiscoveryUnit,
        JsonOutcome,
        JunitOutcome,
        reconcile,
        unit_key,
    )

    name = "suite > rejects id %j"
    unit = DiscoveryUnit(
        key=unit_key(name, "a.test.ts", 4, 6),
        project="",
        file="a.test.ts",
        absolute_file="/repo/a.test.ts",
        line=4,
        column=6,
        name=name,
    )
    result = reconcile(
        Discovery(units=(unit,), file_digests={}, key_digest=""),
        JsonOutcome(cases=(), totals={}, success=True),
        JunitOutcome(cases=(), tests=0, failures=0, errors=0, skipped=0, unhandled=0, valid=True),
        command=["npx", "vitest", "run"],
        exit_code=0,
        termination=None,
        heartbeat_live=False,
        killed=False,
    )
    assert result.issues == (f"silent_omission:{unit.key[:12]}",)
    assert result.counts["unknown"] == 1
    assert [(row.key, row.status) for row in result.units] == [(unit.key, "not_run")]
