#!/usr/bin/env bash
# why: the codeload action tarball for setup-uv stalled backend-floor 132 s in run 52420752951 · fix-ci-floor-cache-1
set -euo pipefail
python_root="${PYTHON_TOOLCACHE_ROOT:-/opt/hostedtoolcache/Python}"
python_bin="$(find "$python_root" -maxdepth 4 -path '*/3.13.*/x64/bin/python3.13' -print -quit)"
if [ -z "$python_bin" ]; then
  echo "::error title=preinstalled Python missing::No Python 3.13 toolcache interpreter under $python_root"
  exit 1
fi
timeout 45 python3 -m pip install --user --break-system-packages \
  --disable-pip-version-check --no-cache-dir --no-warn-script-location \
  --timeout 20 --retries 2 uv==0.12.19
echo "$HOME/.local/bin" >> "$GITHUB_PATH"
echo "$(dirname "$python_bin")" >> "$GITHUB_PATH"
echo "UV_PYTHON=$python_bin" >> "$GITHUB_ENV"
"$HOME/.local/bin/uv" --version
"$python_bin" --version
