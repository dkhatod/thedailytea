"""The browser-test classifier: the scanner it trusts and the witnesses it refuses.

`e2e_observation_rules` scans TypeScript without a compiler and `e2e_observation_class` turns that
into a table and deletion *candidates*. Both halves are pinned here: a regex literal cannot
comment its way across the rest of a file; a nested `test(` parse is unsound and cannot witness
anything; same-file helpers are always folded in; a twin literal must sit in an assertion, not in
fixture data; and `delete-candidate` never becomes a final class.
"""

from __future__ import annotations

import json

from scripts import e2e_observation_class as obs
from scripts import e2e_observation_rules as rules


def _classified(title: str, line: int, quote: str, sound: bool = True) -> obs.Classified:
    test = rules.Test(
        file="fixture.e2e.ts",
        title=title,
        line=line,
        body="",
        body_line=line,
        declared_as="test",
        sound=sound,
    )
    result = obs.Classified(test=test)
    result.hits = [rules.Hit(rules.DOM, "url", quote, line)]
    return result


def test_regex_literal_slashes_do_not_comment_out_the_rest_of_a_test() -> None:
    source = (
        "test('one', async ({ page }) => {\n"
        "  await expect(page).toHaveURL(/^https?:\\/\\//);\n"
        "});\n"
        "test('two', () => { expect(1).toBe(1); });\n"
    )
    open_brace = source.index("{", source.index("=>"))
    end = rules._matching(source, open_brace)
    assert end < len(source)
    assert "test('two'" not in source[open_brace:end]
    units = rules.assertion_units(source[open_brace:end])
    assert len(units) == 1
    assert "/^https?:\\/\\//" in units[0][0]


def test_parse_tests_is_regex_aware_and_soundness_rejects_nested_tests(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(rules, "ROOT", tmp_path)
    path = "fixture.e2e.ts"
    (tmp_path / path).write_text(
        "test('one', async ({ page }) => {\n"
        "  await expect(page).toHaveURL(/^https?:\\/\\//);\n"
        "});\n"
        "test('two', () => { expect(1).toBe(1); });\n",
        encoding="utf-8",
    )
    tests = rules.parse_tests(path)
    assert [t.title for t in tests] == ["one", "two"]
    assert all(t.sound for t in tests)
    assert "test('two'" not in tests[0].body

    nested = "nested.e2e.ts"
    (tmp_path / nested).write_text(
        "test('outer', () => {\n  test('inner', () => {});\n  expect(1).toBe(1);\n});\n",
        encoding="utf-8",
    )
    outer = next(t for t in rules.parse_tests(nested) if t.title == "outer")
    assert not outer.sound


def test_fold_helpers_always_adds_helper_assertions() -> None:
    text = (
        "async function preview(page) {\n"
        "  await expect(page.locator('.preview')).toBeVisible();\n"
        "}\n"
        "test('t', async ({ page }) => {\n"
        "  await expect(page).toHaveURL(/\\/home$/);\n"
        "  await preview(page);\n"
        "});\n"
    )
    body = "  await expect(page).toHaveURL(/\\/home$/);\n  await preview(page);"
    folded = obs.fold_helpers(text, body)
    assert "preview" in folded
    assert "toBeVisible" in folded
    assert len(rules.assertion_units(folded)) == 2


def test_collect_folds_helpers_into_reader_pinned() -> None:
    rows = obs.collect()
    pinned = next(
        r for r in rows if r.test.file.endswith("reader-pinned.e2e.ts") and r.test.line == 122
    )
    assert len(pinned.hits) > 1


def test_delete_candidate_requires_a_sound_witness() -> None:
    wider = _classified("wider", 2, "expect(x).toBe(1)")
    wider.hits.append(rules.Hit(rules.DOM, "url", "expect(y).toBe(2)", 2))
    unsound = _classified("unsound", 1, "expect(x).toBe(1)", sound=False)
    candidate = _classified("candidate", 3, "expect(x).toBe(1)")
    assert obs.find_cover(unsound, [wider]) == []
    assert obs.find_cover(wider, [unsound]) == []
    assert obs.find_cover(candidate, [wider]) == ["fixture.e2e.ts::wider"]


def test_twin_literal_must_sit_in_an_assertion_not_fixture_data() -> None:
    fixture_only = (
        "const at = '07:00';\n"
        "test('shows arrival and section timing', () => {\n"
        "  expect(mount).toBe(true);\n"
        "});\n"
    )
    asserted = (
        "test('shows arrival and section timing', () => {\n  expect(arrival).toBe('07:00');\n});\n"
    )
    assert "07:00" not in obs.assertion_text(fixture_only, False)
    assert "07:00" in obs.assertion_text(asserted, False)
    assert "07:00" not in obs.assertion_text("AT = '07:00'\n", True)
    assert "07:00" in obs.assertion_text("def test_x():\n    assert at == '07:00'\n", True)

    e2e = _classified("shows arrival and section timing", 1, "expect(chip).toContainText('07:00')")
    rows = [("twin.test.ts", "shows arrival and section timing", fixture_only)]
    assert obs.twins([e2e], rows)[f"{e2e.test.file}::{e2e.test.title}"]["kind"] == "name-only"
    rows = [("twin.test.ts", "shows arrival and section timing", asserted)]
    assert (
        obs.twins([e2e], rows)[f"{e2e.test.file}::{e2e.test.title}"]["kind"]
        == "literal-in-assertion"
    )


def test_cli_json_splits_active_and_fixme_and_never_makes_delete_a_class(capsys) -> None:
    assert obs.main(["--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["active"] + data["disabled"] == data["tests"]
    assert sum(data["by_class"].values()) == data["tests"]
    assert obs.CANDIDATE not in data["by_class"]
    assert all(row["final"] in obs.CLASSES for row in data["rows"])
    assert all(row["sound"] for row in data["rows"])
    fixme = [row for row in data["rows"] if row["declared_as"] == "test.fixme"]
    assert len(fixme) == data["disabled"]


def test_corpus_overrun_witnesses_and_inline_nested_declarations(tmp_path, monkeypatch) -> None:
    for path, line in (
        ("frontend/tests/curated-review.e2e.ts", 367),
        ("frontend/src/routes/papers/edition.curated.e2e.ts", 92),
    ):
        matched = next(t for t in rules.parse_tests(path) if t.line == line)
        assert matched.sound
    rows = obs.collect()
    obs.mark_candidates(rows)
    for path, line in (
        ("frontend/tests/curated-review.e2e.ts", 399),
        ("frontend/tests/curated-review.e2e.ts", 446),
        ("frontend/tests/curated-review.e2e.ts", 518),
        ("frontend/tests/curated-review.e2e.ts", 527),
        ("frontend/src/routes/papers/edition.curated.e2e.ts", 123),
        ("frontend/src/routes/papers/edition.curated.e2e.ts", 135),
        ("frontend/src/routes/papers/edition.curated.e2e.ts", 153),
        ("frontend/src/routes/papers/edition.curated.e2e.ts", 168),
        ("frontend/src/routes/papers/edition.curated.e2e.ts", 194),
        ("frontend/src/routes/papers/edition.curated.e2e.ts", 204),
    ):
        row = next(r for r in rows if r.test.file == path and r.test.line == line)
        assert not row.delete_candidate
    monkeypatch.setattr(rules, "ROOT", tmp_path)
    inline = "inline.e2e.ts"
    (tmp_path / inline).write_text(
        "test('one', () => {\n  if (on) test('inner', () => {});\n});\n"
        "test('two', () => {\n  xs.forEach(x => test(`c ${x}`, () => {}));\n});\n",
        encoding="utf-8",
    )
    assert not any(t.sound for t in rules.parse_tests(inline))
