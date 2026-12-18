# STATE — lane/ci-green-after-land76-1 (floor 3b048f13b)

## Next command
reproduce + fix measured CI reds in /tmp/fc-cig76 (fresh clone at 3b048f13b).

## Last thing that worked
- fresh clone /tmp/fc-cig76: uv sync 0.97s, npm ci 4.74s, migrate.py rc=1 MultipleHeads (0043 twice) 3.94s, vitest 12 failed / 1661 passed 9.20s (3 files: why.test.ts, fixture-roundtrip.test.ts, looks.parity.test.ts), log-lint 8 red 1.61s.
- CI run 50290626044: backend migration MultipleHeads; frontend 12 failed; e2e fixtures.ts JSON import attribute; docker-boot migrate service exit 1.

## Open questions
- why.test.ts / looks.parity.test.ts read deleted composition docs/tables (cutover 18c1489d0): real fix shape.
