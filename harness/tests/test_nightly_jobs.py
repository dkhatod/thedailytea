"""The nightly jobs' runner environment: the database, the history and `rg` a job needs.

`test_verification_workflow.py` owns the gates the jobs run and sits at its 782-line budget;
these are the facts about the *runner* that made a green tree red in CI (nightly 49819398551):

- the postgres service creates only `POSTGRES_DB=dailytea`, while `drills` D4 and
  `schemathesis`'s provision/mint connect through `TEST_DATABASE_URL` (`.../dailytea_test`);
- `guards`' `make selftest` reads git history (`impact-base`, `life`, `parameter-proofs`,
  `escapes`) and runs `search-selftest`, which shells out to `rg` — a default depth-1
  checkout on a runner with no ripgrep failed on the runner, not the tree.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
NIGHTLY = ROOT / ".github" / "workflows" / "nightly.yml"
VERIFY = ROOT / ".github" / "workflows" / "verify.yml"


def _workflow_header(text: str) -> str:
    """A workflow's prologue: everything above the top-level `jobs:` key.

    The cut is the first line that *is* `jobs:` at column 0, never the first
    substring `jobs:` — `verify.yml`'s own header comment says `# Seven jobs:` on
    line 3, so `text.split("jobs:", 1)[0]` returned a 70-char, 3-line stub and
    every doc assertion over it passed whether or not the old sentence came back
    (review blocker, 16 Dec). A workflow with no top-level `jobs:` key fails
    loudly instead of handing an assertion a stub to pass over.
    """
    match = re.search(r"^jobs:[ \t]*(?:#.*)?$", text, re.M)
    assert match, "workflow has no top-level `jobs:` key"
    return text[: match.start()]


def _nightly_job(job: str) -> str:
    """One job's section of nightly.yml: its header to the next job (or EOF)."""
    text = NIGHTLY.read_text()
    match = re.search(rf"^  {job}:\n.*?^(?=  [\w-]+:\n|\Z)", text, re.M | re.S)
    assert match, job
    return match.group(0)


def _step_block(section: str, name: str) -> str:
    """One named step of a job section, up to the next step (or section end)."""
    match = re.search(
        rf"^      - name: {re.escape(name)}\n.*?^(?=      - (?:name|uses):|\Z)",
        section,
        re.M | re.S,
    )
    assert match, name
    return match.group(0)


def test_nightly_jobs_create_the_disposable_test_database_they_connect_to() -> None:
    for job in ("drills", "schemathesis"):
        section = _nightly_job(job)
        assert "PSQL_URL" in section, job
        assert 'psql "$PSQL_URL" -c "CREATE DATABASE dailytea_test;"' in section, job
        create_at = section.index("- name: Create disposable test database")
        if job == "drills":
            assert create_at < section.index("- name: Fault drills D1-D4")
        else:
            assert create_at < section.index("- name: Provision scratch database")


def test_nightly_runs_the_slow_python_lane_against_postgres() -> None:
    """Owner ruling (16 Dec): the whole proof belongs in CI nightly, not in a PR.

    `coverage` runs `-m "not slow"`; the slow half of `make verify-full`
    (`pytest backend/tests harness/tests -m slow`) ran nowhere in this
    workflow. Postgres 17, the disposable TEST_DATABASE_URL and the migrations
    are the three things those tests need to *execute* rather than skip: the
    queue, lock and retention invariants are Postgres-only, and a skipped slow
    test is a green row that proved nothing.
    """
    section = _nightly_job("slow-tests")
    assert "uv run pytest backend/tests harness/tests -q -m slow" in section
    assert "image: postgres:17" in section
    assert "TEST_DATABASE_URL" in section
    assert 'psql "$PSQL_URL" -c "CREATE DATABASE dailytea_test;"' in section
    assert "uv run python scripts/migrate.py" in section
    assert "uv sync --locked" in section
    assert "timeout-minutes:" in section
    assert "contents: read" in _workflow_header(NIGHTLY.read_text())
    # Migrations before the run, and the run before nothing that gates it: the
    # DB has to exist with the schema at head before a slow test connects.
    assert section.index("- name: Create disposable test database") < section.index(
        "- name: Apply migrations to the disposable test database"
    )
    assert section.index("- name: Apply migrations") < section.index("- name: Run slow tests")
    # Nightly-only by construction: a PR runs verify.yml's jobs and the floor,
    # never this lane, so it cannot become a second merge gate by accident.
    assert "slow-tests" not in VERIFY.read_text()


def test_the_docs_place_the_full_verification_in_nightly() -> None:
    """One ruling, four pages: the full proof runs in CI nightly, not locally
    before every integration, and `make verify-full` is the local equivalent."""
    tooling = (ROOT / "docs" / "tooling.md").read_text()
    assert "Run `make verify-full` on the final" not in tooling
    assert "`make verify-full` is its local equivalent" in tooling
    agents = (ROOT / "AGENTS.md").read_text()
    assert "the weekly soak (`make verify-full` on the" not in agents
    # The workflow headers that named the machine making the change.
    nightly_head = _workflow_header(NIGHTLY.read_text())
    assert "it runs on the machine\n# making the change" not in nightly_head
    verify_head = _workflow_header(VERIFY.read_text())
    assert "on the machine making the change" not in verify_head
    # Positive control: a header assertion over a stub proves nothing. Both cuts
    # must reach the `name:` line, which sits past the whole comment block —
    # verify.yml's own header says `# Seven jobs:` on line 3, so a substring cut
    # returns three lines and every `not in` above stays green when the old
    # sentence comes back.
    assert "name: nightly" in nightly_head, nightly_head
    assert "name: verify" in verify_head, verify_head


def test_the_workflow_header_cuts_at_the_top_level_jobs_key_not_a_comment() -> None:
    """The cut is the line that *is* `jobs:` at column 0.

    A header comment that says `jobs:` — verify.yml's `# Seven jobs:` — does not
    truncate it, a job body is not read as header, and a workflow with no
    top-level `jobs:` key fails loudly rather than returning a stub.
    """
    header = _workflow_header(
        "# Two jobs:\n"
        "#   e2e  a header comment that mentions jobs: inside a sentence\n"
        "name: demo\n"
        "\n"
        "jobs:\n"
        "  e2e:\n"
        "    runs-on: ubuntu-latest\n"
        "    steps:\n"
        "      - run: echo jobs:\n"
    )
    assert "# Two jobs:" in header
    assert "a header comment that mentions jobs: inside a sentence" in header
    assert "name: demo" in header
    assert "runs-on" not in header
    assert "echo jobs:" not in header
    with pytest.raises(AssertionError, match="no top-level"):
        _workflow_header("  jobs:\n    e2e: {}\n")  # indented only: not the key


def test_nightly_guards_job_has_history_and_ripgrep_for_make_selftest() -> None:
    section = _nightly_job("guards")
    guards_checkout = section[: section.index("setup-uv")]
    assert "fetch-depth: 0" in guards_checkout
    install = _step_block(section, "Install ripgrep")
    assert "ripgrep" in install
    assert section.index("- name: Install ripgrep") < section.index(
        "- name: Instrument registry (make selftest)"
    )
