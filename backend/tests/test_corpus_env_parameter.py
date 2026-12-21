"""Corpus locations honour env parameters, so a lane can simulate absence.

The private corpus is absent in CI and present on dev machines; tests that
gate on its presence must be runnable in both worlds on either machine.
`TDT_CORPUS_DIR` / `TDT_REFETCHED_CORPUS` / `TDT_MEASURED_CORPUS` point the
app-side constants (and, through them, the tests importing them) elsewhere —
e.g. an empty directory — without editing paths. Import-time read, like
`MATTE_TOOLS`; the env must be set before the process imports the modules,
so these probes run in a subprocess.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
PROBE = (
    "from app.curated.probes.day_source import MEASURED;"
    "from app.curated.probes.review import CORPUS, REFETCHED;"
    "import sys; sys.stdout.write(f'{CORPUS}\\n{REFETCHED}\\n{MEASURED}')"
)


def _probe(extra_env: dict[str, str]) -> list[Path]:
    env = {**os.environ, **extra_env}
    env.pop("TDT_CORPUS_DIR", None) if "TDT_CORPUS_DIR" not in extra_env else None
    done = subprocess.run(  # noqa: S603 - fixed interpreter + constant probe, test-controlled env
        [sys.executable, "-c", PROBE],
        capture_output=True,
        text=True,
        cwd=BACKEND,
        env=env,
        timeout=60,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    return [Path(line) for line in done.stdout.splitlines()]


def test_corpus_dirs_default_to_the_repo_corpus() -> None:
    corpus, refetched, measured = _probe({})
    assert corpus.parts[-3:] == ("harness-local", "corpus", "real")
    assert refetched.parts[-3:] == ("harness-local", "corpus", "refetched")
    assert measured.parts[-3:] == ("harness-local", "corpus", "measured")


def test_corpus_dirs_honour_env_overrides(tmp_path: Path) -> None:
    real = tmp_path / "elsewhere-real"
    refetched = tmp_path / "elsewhere-refetched"
    measured = tmp_path / "elsewhere-measured"
    got = _probe(
        {
            "TDT_CORPUS_DIR": str(real),
            "TDT_REFETCHED_CORPUS": str(refetched),
            "TDT_MEASURED_CORPUS": str(measured),
        }
    )
    assert got == [real, refetched, measured]
