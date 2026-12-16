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

ROOT = Path(__file__).resolve().parents[2]
NIGHTLY = ROOT / ".github" / "workflows" / "nightly.yml"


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


def test_nightly_guards_job_has_history_and_ripgrep_for_make_selftest() -> None:
    section = _nightly_job("guards")
    guards_checkout = section[: section.index("setup-uv")]
    assert "fetch-depth: 0" in guards_checkout
    install = _step_block(section, "Install ripgrep")
    assert "ripgrep" in install
    assert section.index("- name: Install ripgrep") < section.index(
        "- name: Instrument registry (make selftest)"
    )
