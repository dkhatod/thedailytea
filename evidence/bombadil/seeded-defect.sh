#!/usr/bin/env bash
# Reproduce the red half of the Bombadil seeded-defect proof without editing the tree by hand.
#
# Applies a temporary `$effect` to frontend/src/lib/settings/SourceSettingsCard.svelte that writes
# every typed secret to localStorage and console.warn, runs one 10 s Bombadil run through
# `make bombadil-sources`, and requires exit 2 with `a_secret_is_never_in_storage_or_the_console`
# violated. The card is restored from a backup on exit, so the working tree ends clean of the
# mutation (the pre-built preview still reflects the mutated build until the next build).
#
# Usage: evidence/bombadil/seeded-defect.sh
# Honest limit: Bombadil 0.8.1's ConsoleEntry records only warning/error; a console.log-only
# mutation is invisible to the property (see docs/bombadil-trial-design.md).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
CARD="$ROOT/frontend/src/lib/settings/SourceSettingsCard.svelte"
OUT="${BOMBADIL_OUT:-$ROOT/harness-local/scratch/bombadil-seeded-defect}"
VIOLATION="a_secret_is_never_in_storage_or_the_console"

backup="$(mktemp)"
cp "$CARD" "$backup"
restore() {
	cp "$backup" "$CARD"
	rm -f "$backup"
}
trap restore EXIT

python3 - "$CARD" <<'PY'
from pathlib import Path
import sys

path = Path(sys.argv[1])
text = path.read_text()
needle = "\tlet secretInputs = $state<Record<string, string>>({});\n"
mutation = (
    "\t$effect(() => {\n"
    "\t\tfor (const value of Object.values(secretInputs)) {\n"
    "\t\t\tif (!value) continue;\n"
    "\t\t\tlocalStorage.setItem('tdt_secret', value);\n"
    "\t\t\tconsole.warn('tdt secret', value);\n"
    "\t\t}\n"
    "\t});\n"
)
if needle not in text:
    raise SystemExit(f"mutation point not found in {path}")
path.write_text(text.replace(needle, needle + mutation, 1))
PY

mkdir -p "$OUT"
set +e
make -C "$ROOT" bombadil-sources \
	BOMBADIL_RUNS=1 BOMBADIL_SECONDS=10 BOMBADIL_OUT="$OUT" > "$OUT/run.log" 2>&1
rc=$?
set -e

if [ "$rc" -ne 2 ]; then
	echo "seeded-defect: expected exit 2 (red), got $rc; see $OUT/run.log" >&2
	exit 1
fi
if ! grep -q "$VIOLATION was violated" "$OUT/run.log"; then
	echo "seeded-defect: exit 2 but $VIOLATION was not the violation; see $OUT/run.log" >&2
	exit 1
fi

grep -m1 "$VIOLATION was violated" "$OUT/run.log"
echo "seeded-defect: red as expected (exit $rc); trace $OUT/run-1.trace"
