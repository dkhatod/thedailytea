#!/usr/bin/env bash
# Bootstrap for `make setup`: ensure uv exists, then hand over to setup.py.
#
# setup.py runs under `uv run`, so it cannot install uv itself — this wrapper
# is the one piece that must exist first. It installs uv only when it is
# missing (brew when present, the official installer otherwise), then execs
# the full setup with all arguments passed through.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

have_uv() {
  command -v uv >/dev/null 2>&1 ||
    # The uv installer writes to these without updating the current shell's PATH.
    [ -x "$HOME/.local/bin/uv" ] ||
    [ -x "$HOME/.cargo/bin/uv" ]
}

if ! have_uv; then
  echo "uv is not installed — installing it now..."
  if command -v brew >/dev/null 2>&1; then
    brew install uv
  elif command -v curl >/dev/null 2>&1; then
    curl -LsSf https://astral.sh/uv/install.sh | sh
  else
    echo "Install uv (https://docs.astral.sh/uv/) and re-run: make setup" >&2
    exit 1
  fi
  export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
  echo "uv installed ($(command -v uv))"
fi

# --check is report-only: run under a Python already present, never let `uv run`
# create a .venv as a side effect of a health check.
if [ "${1:-}" = "--check" ]; then
  if [ -x "$ROOT/.venv/bin/python" ]; then
    exec "$ROOT/.venv/bin/python" "$ROOT/scripts/setup.py" "$@"
  fi
  if command -v python3 >/dev/null 2>&1 && python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then
    exec python3 "$ROOT/scripts/setup.py" "$@"
  fi
fi

uv run python "$ROOT/scripts/fetch_core_models.py"
exec uv run python "$ROOT/scripts/setup.py" "$@"
