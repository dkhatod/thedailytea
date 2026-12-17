"""The obligations runner's own refusal tests: three states, a frozen digest, witnesses and scoping.

Each test drives `scripts/obligations_check.py::main` over a throwaway tree under `tmp_path` with
a real (tiny) TOML rule set, a real `scripts/sabotage_catalogue.py` for `ast` witness lookup, and a
real git repo where scoping is asked. The checkers are `sys.executable -c ...` so the three states
are produced by real child exit codes, not monkeypatched return values.

Mutations, proved red: a copy of the runner with the digest comparison disabled, the missing-tool
branch turned into `pass`, or the witness check skipped changes the verdict of the test named
beside each line below — `test_the_three_mutations_change_their_verdicts` asserts each one.
"""

from __future__ import annotations

import sys
import tomllib
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from scripts import obligations_check as oc  # noqa: E402

OK = f'"{sys.executable}" -c "import sys; sys.exit(0)"'
BAD = f'"{sys.executable}" -c "import sys; sys.exit(1)"'
NOT_MEASURED = f'"{sys.executable}" -c "import sys; sys.exit(2)"'
MISSING = "zz-no-such-obligations-checker-9c1f"

CATALOGUE = 'ENTRIES = (\n    Entry(name="known-row", target="x", gate="g"),\n)\n'


def _rule(
    ident: str,
    *,
    checker: str = OK,
    applies_to: str = '["**/*.py"]',
    witness: str | None = "fixture:witness.txt",
    owner: str = "scripts/tests/test_obligations_check.py",
    severity: str = "blocker",
) -> str:
    lines = [
        "[[obligation]]",
        f'id = "{ident}"',
        f'rule = "The {ident} rule is a plain-English acceptance criterion."',
        f"applies_to = {applies_to}",
        f'severity = "{severity}"',
        f"checker = {_toml_str(checker)}",
        f'owner = "{owner}"',
    ]
    if witness is not None:
        lines.append(f'witness = "{witness}"')
    return "\n".join(lines)


def _toml_str(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _rules_text(rows: list[str], version: int = 1, digest: str = "") -> str:
    body = f'[frozen]\nversion = {version}\nsha256 = "{digest}"\n\n' + "\n\n".join(rows) + "\n"
    if digest:
        return body
    filled = oc.digest(body)
    return oc.SHA_LINE.sub(lambda m: f'{m.group(1)}"{filled}"{m.group(3)}', body, count=1)


def _tree(tmp_path: Path, *rows: str, version: int = 1) -> Path:
    """A fixture root with a catalogue, a fixture witness and a frozen rules file."""
    root = tmp_path / "root"
    (root / "scripts").mkdir(parents=True)
    (root / "harness").mkdir(parents=True)
    (root / "scripts" / "sabotage_catalogue.py").write_text(CATALOGUE, encoding="utf-8")
    (root / "witness.txt").write_text("planted violation\n", encoding="utf-8")
    (root / "harness" / "obligations.toml").write_text(
        _rules_text(list(rows), version=version), encoding="utf-8"
    )
    return root


REAL_RULES = REPO / "harness" / "obligations.toml"
CATALOGUES = ("scripts/sabotage_catalogue.py", "scripts/sabotage_catalogue_gates.py")


def _real_tree(tmp_path: Path) -> Path:
    """A throwaway root holding the shipped rules file and the real sabotage catalogues."""
    root = tmp_path / "real"
    (root / "harness").mkdir(parents=True)
    (root / "scripts").mkdir()
    (root / "harness" / "obligations.toml").write_bytes(REAL_RULES.read_bytes())
    for rel in CATALOGUES:
        source = REPO / rel
        if source.is_file():
            (root / rel).write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    return root


def _verdict(root: Path, *extra: str, capsys: pytest.CaptureFixture[str]) -> tuple[int, str]:
    capsys.readouterr()
    code = oc.main(["--root", str(root), "--obligations", "harness/obligations.toml", *extra])
    captured = capsys.readouterr()
    return code, captured.out + captured.err


def _git(root: Path, *args: str) -> None:
    ran = proc.run(("git", *args), cwd=root, timeout=60)
    assert ran.code == 0, ran.stderr


def _commit_tree(root: Path) -> None:
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "obligations@test.invalid")
    _git(root, "config", "user.name", "Obligations Test")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")


# --- accept / reject: the three states ----------------------------------------------------------


def test_a_true_checker_accepts_and_prints_state_and_cost(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _tree(tmp_path, _rule("always-true"))
    code, out = _verdict(root, capsys=capsys)
    assert code == 0, out
    assert "always-true" in out and "pass" in out
    assert "obligations: accept" in out
    assert "0 VIOLATED" in out and "0 NOT MEASURED" in out
    assert " s  " in out  # the cost column carries a measured seconds number


def test_a_false_checker_rejects_naming_the_rule_id(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _tree(tmp_path, _rule("this-one-is-broken", checker=BAD))
    code, out = _verdict(root, capsys=capsys)
    assert code == 1, out
    assert "VIOLATED" in out and "this-one-is-broken" in out
    assert "obligations: reject" in out and "broken rule(s): this-one-is-broken" in out


def test_a_missing_checker_is_not_measured_and_never_pass(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _tree(tmp_path, _rule("checker-not-installed", checker=MISSING))
    code, out = _verdict(root, capsys=capsys)
    assert code == 2, out
    assert "NOT MEASURED" in out and "checker-not-installed" in out
    assert "missing checker" in out
    assert "accept" not in out


def test_a_checker_that_itself_says_not_measured_is_not_measured(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _tree(tmp_path, _rule("checker-exits-two", checker=NOT_MEASURED))
    code, out = _verdict(root, capsys=capsys)
    assert code == 2, out
    assert "NOT MEASURED" in out and "exit 2" in out


def test_a_rule_with_no_checker_field_is_not_measured_not_refused_as_valid(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    row = "\n".join(
        line for line in _rule("no-checker").splitlines() if not line.startswith("checker = ")
    )
    root = _tree(tmp_path, row)
    code, out = _verdict(root, capsys=capsys)
    assert code == 2, out
    assert "NOT MEASURED" in out and "no-checker" in out and "no checker command" in out


# --- the frozen digest and --freeze -------------------------------------------------------------


def test_a_digest_mismatch_refuses_the_whole_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _tree(tmp_path, _rule("moved-rule"))
    path = root / "harness" / "obligations.toml"
    path.write_text(path.read_text().replace("moved-rule", "moved-rule-edited"), encoding="utf-8")
    code, out = _verdict(root, capsys=capsys)
    assert code == 2, out
    assert "refused" in out and "the rule set moved under the run" in out


def test_freeze_without_a_version_bump_refuses(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _tree(tmp_path, _rule("bump-me"))
    path = root / "harness" / "obligations.toml"
    before = path.read_bytes()
    for argv in (["--freeze"], ["--freeze", "--version", "1"]):
        code, out = _verdict(root, *argv, capsys=capsys)
        assert code == 2, (argv, out)
        assert "refused" in out and "version bump" in out
    assert path.read_bytes() == before


def test_freeze_with_a_bumped_version_rewrites_the_digest(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _tree(tmp_path, _rule("rewrite-me"))
    path = root / "harness" / "obligations.toml"
    old = path.read_text()
    old_digest = oc.digest(old)
    path.write_text(old.replace("rewrite-me", "rewrite-me-edited"), encoding="utf-8")
    code, out = _verdict(root, "--freeze", "--version", "2", capsys=capsys)
    assert code == 0, out
    new = path.read_text()
    assert "version = 2" in new
    assert oc.digest(new) != old_digest
    code, out = _verdict(root, capsys=capsys)
    assert code == 0, out
    assert "obligations: accept" in out


def test_freeze_on_the_shipped_rules_file_bumps_version_and_rewrites_the_digest(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The real rules file has a `#   [frozen]` header comment before the table (blocker 1)."""
    root = _real_tree(tmp_path)
    path = root / "harness" / "obligations.toml"
    before = path.read_text(encoding="utf-8")
    current = tomllib.loads(before)["frozen"]["version"]
    target = current + 1
    code, out = _verdict(root, "--freeze", "--version", str(target), capsys=capsys)
    assert code == 0, out
    after = path.read_text(encoding="utf-8")
    assert after != before
    assert f"\nversion = {target}\n" in after
    assert tomllib.loads(after)["frozen"]["sha256"] == oc.digest(after)
    version, rules, _text = oc._load(root, path)
    assert version == target and len(rules) == 8
    code, out = _verdict(root, "--verify-witnesses", capsys=capsys)
    assert code == 0, out
    assert "witnesses 8/8 ok" in out


def test_freeze_on_the_shipped_rules_file_refuses_without_a_strict_bump_byte_unchanged(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _real_tree(tmp_path)
    path = root / "harness" / "obligations.toml"
    before = path.read_bytes()
    current = tomllib.loads(before.decode("utf-8"))["frozen"]["version"]
    for argv in (
        ["--freeze"],
        ["--freeze", "--version", str(current)],
        ["--freeze", "--version", str(current - 1)],
    ):
        code, out = _verdict(root, *argv, capsys=capsys)
        assert code == 2, (argv, out)
        assert "refused" in out and "version bump" in out
    assert path.read_bytes() == before


def test_trailing_whitespace_on_the_sha_line_is_covered_by_the_digest(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _tree(tmp_path, _rule("whitespace-blind-spot"))
    path = root / "harness" / "obligations.toml"
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    index = next(i for i, line in enumerate(lines) if line.startswith("sha256"))
    lines[index] = lines[index].rstrip("\n") + "  \n"
    path.write_text("".join(lines), encoding="utf-8")
    code, out = _verdict(root, capsys=capsys)
    assert code == 2, out
    assert "the rule set moved under the run" in out


def test_freeze_preserves_trailing_whitespace_on_the_sha_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _tree(tmp_path, _rule("keep-sha-whitespace"))
    path = root / "harness" / "obligations.toml"
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    index = next(i for i, line in enumerate(lines) if line.startswith("sha256"))
    lines[index] = lines[index].rstrip("\n") + "  \n"
    path.write_text("".join(lines), encoding="utf-8")
    code, out = _verdict(root, "--freeze", "--version", "2", capsys=capsys)
    assert code == 0, out
    rewritten = path.read_text(encoding="utf-8").splitlines(keepends=True)
    assert rewritten[index] == f'sha256 = "{oc.digest("".join(rewritten))}"  \n'


SHIPPED_CHECKER_INPUTS = {
    "blind-inventory-pinned": ["evidence/projection/census.json", "harness/harness.toml"],
    "size-budgets-never-raised": [
        "backend/tests/test_layout_pages.py",
        "evidence/projection/census.py",
    ],
    "lint-imports-clean": ["backend/app/core/x.py", "pyproject.toml"],
    "parameter-guards-hold": ["backend/tests/test_zz_scope_probe.py"],
    "doc-citations-resolve": [
        "README.md",
        "scripts/obligations_check.py",
        "backend/app/core/sources/names.py",
        "Makefile",
        "scripts/doc_path_ledger.json",
    ],
    "card-current": ["scripts/explain_provenance_lane.py"],
    "impact-depth-bounded": ["harness/harness.toml", "harness/core/proc.py"],
    "vocab-no-phantom-target": [
        "README.md",
        "briefs/plan.md",
        "backend/AGENTS.md",
        "harness/README.md",
    ],
}


@pytest.mark.parametrize(
    "ident,paths",
    sorted(SHIPPED_CHECKER_INPUTS.items()),
    ids=sorted(SHIPPED_CHECKER_INPUTS),
)
def test_every_shipped_rule_matches_the_inputs_its_checker_reads(
    ident: str, paths: list[str]
) -> None:
    data = tomllib.loads(REAL_RULES.read_text(encoding="utf-8"))
    row = next(r for r in data["obligation"] if r["id"] == ident)
    obligation = oc.Obligation(
        id=row["id"],
        rule=row["rule"],
        applies_to=tuple(row["applies_to"]),
        severity=row["severity"],
        checker=row.get("checker", ""),
        owner=row["owner"],
        witness=row["witness"],
    )
    missed = [path for path in paths if not oc.matches(obligation, [path])]
    assert not missed, f"{ident}.applies_to misses checker inputs: {missed}"


# --- witnesses: a rule without one is refused ---------------------------------------------------


def test_a_rule_without_a_witness_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _tree(tmp_path, _rule("no-witness", witness=None))
    code, out = _verdict(root, capsys=capsys)
    assert code == 2, out
    assert "refused" in out and "no witness" in out


def test_a_witness_id_not_in_the_catalogue_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _tree(tmp_path, _rule("bad-witness", witness="sabotage:not-a-catalogue-row"))
    code, out = _verdict(root, capsys=capsys)
    assert code == 2, out
    assert "refused" in out and "not-a-catalogue-row" in out


def test_a_fixture_witness_must_exist(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = _tree(tmp_path, _rule("missing-fixture", witness="fixture:gone.txt"))
    code, out = _verdict(root, capsys=capsys)
    assert code == 2, out
    assert "refused" in out and "gone.txt" in out


def test_a_catalogue_witness_is_accepted_and_verify_witnesses_reports_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _tree(tmp_path, _rule("catalogue-witness", witness="sabotage:known-row"))
    code, out = _verdict(root, "--verify-witnesses", capsys=capsys)
    assert code == 0, out
    assert "witness ok" in out and "known-row" in out and "witnesses 1/1 ok" in out


def test_verify_witnesses_refuses_a_missing_row(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _tree(tmp_path, _rule("bad-row", witness="sabotage:absent-row"))
    code, out = _verdict(root, "--verify-witnesses", capsys=capsys)
    assert code == 2, out
    assert "refused" in out and "absent-row" in out


# --- applies_to scoping -------------------------------------------------------------------------


def test_applies_to_scoping_skips_and_does_not_count_a_non_matching_rule(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _tree(
        tmp_path,
        _rule("python-only", applies_to='["scripts/**/*.py"]'),
        _rule("docs-only", applies_to='["docs/**/*.md"]'),
    )
    _commit_tree(root)
    (root / "docs").mkdir()
    (root / "docs" / "change.md").write_text("changed\n", encoding="utf-8")
    code, out = _verdict(root, "--base", "HEAD", capsys=capsys)
    assert code == 0, out
    assert "docs-only" in out and "python-only" not in out
    assert "1 measured" in out and "skipped" in out
    assert "1 rule(s) not matching the diff (not counted)" in out


def test_a_diff_matching_no_rule_is_not_measured(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _tree(tmp_path, _rule("python-only", applies_to='["scripts/**/*.py"]'))
    _commit_tree(root)
    (root / "docs").mkdir()
    (root / "docs" / "change.md").write_text("changed\n", encoding="utf-8")
    code, out = _verdict(root, "--base", "HEAD", capsys=capsys)
    assert code == 2, out
    assert "NOT MEASURED" in out and "0 of 1" in out


def test_all_overrides_the_base_filter(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = _tree(tmp_path, _rule("python-only", applies_to='["scripts/**/*.py"]'))
    _commit_tree(root)
    code, out = _verdict(root, "--base", "HEAD", "--all", capsys=capsys)
    assert code == 0, out
    assert "python-only" in out and "1 measured" in out


# --- the three mutations are red -----------------------------------------------------------------

MUTATIONS = (
    (
        "drop the digest check",
        "if got != stored:",
        "if False:  # mutant: digest check dropped",
        ("digest mismatch", ["--root", "{root}"], 2, 0),
    ),
    (
        "treat missing as pass",
        'return Outcome(obligation, NOT_MEASURED, seconds, f"missing checker: {detail}")',
        "return Outcome(obligation, PASSED, seconds)",
        ("missing command", ["--root", "{root}"], 2, 0),
    ),
    (
        "skip the witness check",
        "problems = witness_problems(rules, root)\n    if problems:",
        "problems = []  # mutant: witness check skipped\n    if False:",
        ("unknown witness", ["--root", "{root}"], 2, 0),
    ),
)


def _mutant_script(tmp_path: Path, old: str, new: str) -> Path:
    source = (REPO / "scripts" / "obligations_check.py").read_text(encoding="utf-8")
    assert old in source, f"mutation anchor is gone: {old!r}"
    scripts = tmp_path / "mutant" / "scripts"
    scripts.mkdir(parents=True)
    target = scripts / "obligations_check.py"
    target.write_text(source.replace(old, new, 1), encoding="utf-8")
    harness = tmp_path / "mutant" / "harness"
    harness.symlink_to(REPO / "harness", target_is_directory=True)
    return target


@pytest.mark.parametrize("name,old,new,facts", MUTATIONS, ids=[m[0] for m in MUTATIONS])
def test_the_three_mutations_change_their_verdicts(
    tmp_path: Path,
    name: str,
    old: str,
    new: str,
    facts: tuple[str, list[str], int, int],
) -> None:
    """Each mutant must turn the test's expected refusal into a wrong verdict (red, not green)."""
    _label, argv, expected, mutated = facts
    if name == "drop the digest check":
        root = _tree(tmp_path, _rule("moved"))
        path = root / "harness" / "obligations.toml"
        path.write_text(path.read_text().replace("moved", "moved-again"), encoding="utf-8")
    elif name == "treat missing as pass":
        root = _tree(tmp_path, _rule("no-binary", checker=MISSING))
    else:
        root = _tree(tmp_path, _rule("bad-witness", witness="sabotage:not-a-row"))
    args = [part.replace("{root}", str(root)) for part in argv] + [
        "--obligations",
        "harness/obligations.toml",
    ]
    clean = oc.main(["--root", str(root), "--obligations", "harness/obligations.toml"])
    assert clean == expected
    script = _mutant_script(tmp_path, old, new)
    ran = proc.run([sys.executable, str(script), *args], cwd=REPO, timeout=60)
    assert ran.code == mutated, (
        f"mutant `{name}` was expected to change the verdict from {expected} to {mutated}; "
        f"got {ran.code}: {ran.stdout}{ran.stderr}"
    )
