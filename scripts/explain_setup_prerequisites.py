"""The SETUP steps that may block: named prerequisites, by identity only.
Split from `scripts/tests/test_explain_setup_steps.py` on 16 Dec when that file reached its 88/88
budget and the nightly-reds merge added two disposable-database steps and `Install ripgrep`.
Identity is (workflow, job, step name), so an inline token in `run:` text is never exempt.
"""

from __future__ import annotations

ALLOWED_BLOCKING = frozenset(
    {
        ("audit", "advisories", "npm ci --no-audit --no-fund"),
        (
            "bombadil-night-dispatch",
            "dispatch",
            "Dispatch nightly.yml on land/final5 for the Bombadil trial",
        ),
        ("nightly", "e2e", "Install"),
        ("nightly", "e2e", "Install Chromium and WebKit"),
        ("nightly", "bombadil-sources", "Install"),
        ("nightly", "coverage", "Install"),
        ("nightly", "coverage", "Create disposable test database"),
        ("nightly", "coverage", "Apply migrations to the disposable test database"),
        ("nightly", "coverage", "Install frontend tree (nightly vitest coverage)"),
        ("nightly", "coverage", "Coverage verdict (observed rc)"),
        ("nightly", "drills", "Install"),
        ("nightly", "drills", "Create disposable test database"),
        ("nightly", "schemathesis", "Install"),
        ("nightly", "schemathesis", "Create disposable test database"),
        ("nightly", "schemathesis", "Provision scratch database"),
        ("nightly", "schemathesis", "Mint fuzz-user session cookie"),
        ("nightly", "schemathesis", "Drop scratch database"),
        ("nightly", "vulture-triage", "Install"),
        ("nightly", "guards", "Install"),
        ("nightly", "guards", "Install ripgrep"),
        ("nightly", "guards", "Instrument registry (make selftest)"),
        ("nightly", "guards", "Parameter proofs (own 90 s budget)"),
        ("nightly", "deps", "Install"),
        ("nightly", "scripts-tests", "Install"),
        ("nightly", "scripts-tests", "Install ripgrep"),
        ("nightly", "slow-tests", "Install"),
        ("nightly", "slow-tests", "Create disposable test database"),
        ("nightly", "slow-tests", "Apply migrations to the disposable test database"),
        ("nightly", "nightly-lake-gc", "Delete all but the newest three nightly-lake artifacts"),
        ("verify", "backend-floor", "Install"),
        ("verify", "backend-floor", "Compute verify-changed selection plan"),
        (
            "verify",
            "backend-floor",
            "Install frontend tree (verify-changed frontend/fallback selection)",
        ),
        ("verify", "backend-floor", "Install ripgrep"),
        (
            "verify",
            "backend-floor",
            "Install Chromium and WebKit (verify-changed tests-fe/fallback selection)",
        ),
        ("verify", "backend-floor", "Verify verify-changed selection install witness"),
        ("verify", "backend-floor", "Create disposable test database"),
        ("verify", "backend-floor", "Apply migrations to the disposable test database"),
        ("verify", "drills", "Install"),
        ("verify", "drills", "Create disposable test database"),
        ("verify", "drills", "Apply migrations to the disposable test database"),
        ("verify", "telemetry", "Install"),
        ("verify", "frontend", "Install"),
        ("verify", "frontend", "Install (Python toolchain for the observer)"),
        ("verify", "frontend", "Test gate verdict (observed rc)"),
        ("verify", "e2e", "Install"),
        ("verify", "e2e", "Install Chromium"),
        ("verify", "env-matrix", "Install"),
        ("verify", "static", "Install"),
        ("verify", "land-suite", "Install"),
        ("verify", "land-suite", "Install frontend tree (harness/tests vitest cases)"),
        ("verify", "land-suite", "Install Chromium (edition_reel shots)"),
        ("verify", "land-suite", "Create disposable test database"),
        ("verify", "land-suite", "Apply migrations to the disposable test database"),
        ("verify", "land-suite", "Install ripgrep"),
        ("verify", "docker-boot", "Stack logs (on failure)"),
    }
)
