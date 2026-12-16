# Adoption sample lake (synthetic)

`receipts.jsonl` is a hand-written fixture, **not a measurement**: three invented lanes, placeholder
hashes and generic commands in the shape `scripts/memguard.sh` writes. It exists so a fresh clone
(which has no `.cache/` and therefore no real lake) can reproduce `make adoption` / `make lake`
without running a guarded command first:

```sh
VISIBILITY_HOME=evidence/adoption-sample make lake ADOPTION_ARGS="--since 2026-12-15T00:00:00Z --until 2026-12-16T23:59:59Z"
```

Two old forms (`uv run pytest` twice, `make verify-static` once), one scoped command
(`make tests`) and one corroborated guarded run (`kit: quick` beside `scripts/quick.py`), so the
page prints `1 of 3` sessions and all four fractions with their denominators, exit 0. The doc is
[`docs/harness/ADOPTION.md`](../../docs/harness/ADOPTION.md); `scripts/tests/test_adoption.py` pins
this command and its output so the sample and the page cannot drift apart.
