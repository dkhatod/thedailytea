"""The edition page ceiling honours `EDITION_PAGES_MAX` in a fresh process.

Why a subprocess: `edition_pages_max()` is `lru_cache`d and resolves through
`load_settings()`, so only a fresh interpreter sees the env — and the in-pytest
ceiling tests cannot detect a dead env parameter at all. Drills D3
(`scripts/run_drills.py`) proved the parameter is live in a real process but inert
under pytest: conftest strips `DATABASE_*`/`SECRETS_KEY`, `load_settings()`
raises, and the resolver silently falls back to 100 while the `page_ceiling`
fixture pins the ceiling by monkeypatch. This probe is the detector D3 said
only a fresh-process resolver probe can be. Pattern mirrors
`test_corpus_env_parameter.py`, with one hardening: `Settings.env_file` is
`.env` relative to the cwd, so the probe runs from a `.env`-free tmp cwd with
the backend on `PYTHONPATH` (the D3 live-probe shape) — a dev machine's
`backend/.env` can never leak into the unset case.

Pinned current behaviour, not endorsed: anything that makes
`load_settings()` raise — an invalid value, or the settings env vars missing
entirely — returns the default 100 with no signal. See the strip test below.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
PROBE = "from app.composition.page_bounds import edition_pages_max\nprint(edition_pages_max())\n"
#: Placeholder settings env: `load_settings()` only constructs `Settings`
#: here (no database is contacted), so dummy values suffice — as in drills D3.
DUMMY_SETTINGS_ENV = {
    "DATABASE_URL": "postgresql+psycopg://u:pw@localhost:5432/dailytea_dummy",
    "SECRETS_KEY": "ceiling-probe-dummy-secrets-key-at-least-32-bytes",
}
DEFAULT_CEILING = 100


def _probe(extra_env: dict[str, str], *, cwd: Path, pythonpath_prefix: str) -> int:
    """Run the resolver in a fresh interpreter; return what it returned.

    The inherited env is scrubbed first — `EDITION_PAGES_MAX`, `SECRETS_KEY`
    and every `DATABASE_*` are dropped — so each case states its whole
    settings env explicitly and ambient shell/lane exports cannot leak in
    (conftest strips some of these for the pytest process itself, but the
    helper does not rely on that).
    """
    env = {
        name: value
        for name, value in os.environ.items()
        if name != "EDITION_PAGES_MAX"
        and name != "SECRETS_KEY"
        and not name.startswith("DATABASE_")
    }
    env.update(extra_env)
    parts = [pythonpath_prefix]
    if pythonpath_prefix != str(BACKEND):
        parts.append(str(BACKEND))
    if inherited := os.environ.get("PYTHONPATH"):
        parts.append(inherited)
    env["PYTHONPATH"] = os.pathsep.join(parts)
    done = subprocess.run(  # noqa: S603 - fixed interpreter + constant probe, test-controlled env
        [sys.executable, "-c", PROBE],
        capture_output=True,
        text=True,
        cwd=cwd,
        env=env,
        timeout=60,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    return int(done.stdout.strip())


def _require_ceiling(got: int, want: int) -> None:
    """The probe's core assertion, factored out so the falsifier can aim it
    at a broken resolver (see `test_probe_detects_a_resolver_that_ignores_the_env`)."""
    assert got == want, (
        f"edition_pages_max() returned {got}, expected {want} — "
        "the EDITION_PAGES_MAX env parameter may be broken (drills D3)"
    )


@pytest.mark.parametrize(
    ("raw", "want"),
    [
        ("2", 2),
        ("999", 999),
        (None, DEFAULT_CEILING),
        # Invalid input: pydantic validation fails inside load_settings()
        # and the resolver's except returns the default. Pinned as-is —
        # a misspelt parameter value fails silent, indistinguishable from unset.
        ("banana", DEFAULT_CEILING),
    ],
)
def test_ceiling_env_parameter_is_live_in_a_fresh_process(
    raw: str | None, want: int, tmp_path: Path
) -> None:
    extra = dict(DUMMY_SETTINGS_ENV)
    if raw is not None:
        extra["EDITION_PAGES_MAX"] = raw
    got = _probe(extra, cwd=tmp_path, pythonpath_prefix=str(BACKEND))
    _require_ceiling(got, want)


def test_ceiling_env_is_inert_without_the_settings_env(tmp_path: Path) -> None:
    """Conftest-strip equivalence (drills D3 FINDING): with `DATABASE_URL` /
    `SECRETS_KEY` removed, `load_settings()` raises and the resolver falls
    back to 100 even when `EDITION_PAGES_MAX=2` is set.

    The risk this pins: an operator who sets only `EDITION_PAGES_MAX` gets
    the default ceiling with no error — the parameter looks applied and is not.
    """
    got = _probe({"EDITION_PAGES_MAX": "2"}, cwd=tmp_path, pythonpath_prefix=str(BACKEND))
    _require_ceiling(got, DEFAULT_CEILING)


def test_probe_detects_a_resolver_that_ignores_the_env(tmp_path: Path) -> None:
    """Falsifier: a fake `app` shim whose resolver always returns 100, driven
    with `EDITION_PAGES_MAX=2`, must be caught by `_require_ceiling`.

    This proves the probe bites: if the assertion were vacuous (or the shim
    leaked the real backend, which would return 2), this test fails.
    """
    shim = tmp_path / "shim"
    package = shim / "app" / "composition"
    package.mkdir(parents=True)
    (shim / "app" / "__init__.py").write_text("")
    (package / "__init__.py").write_text("")
    (package / "page_bounds.py").write_text(
        "EDITION_PAGES_MAX = 100\n\n\ndef edition_pages_max() -> int:\n    return 100\n"
    )
    got = _probe(
        {**DUMMY_SETTINGS_ENV, "EDITION_PAGES_MAX": "2"},
        cwd=tmp_path,
        pythonpath_prefix=str(shim),
    )
    assert got == DEFAULT_CEILING, "shim not active: the real backend leaked through"
    _require_ceiling(2, 2)  # positive control: the assertion is not always-raising
    with pytest.raises(AssertionError, match="EDITION_PAGES_MAX"):
        _require_ceiling(got, 2)
