# STATE — lane/rg-fallback

**Status:** done, pending the owner's read. Branch `lane/rg-fallback` off `052fb1d8a`.

**What exists:** `harness/core/search.py` (one resolver: rg → `git grep --untracked` → bounded python
walk, refusing with `Unreadable`), wired into `harness/core/selftest.py`'s invoker check; the page now
prints `search: rg|git grep|python (rg absent)` and an unsearchable page is exit 2 `NOT MEASURED`.

**Next command if you continue:**
`PATH=$(echo "$PATH" | tr ':' '\n' | grep -v '/.pi/agent/bin' | paste -sd: -) make selftest ARGS="--only capacity-report"`
→ exit 0, `search: git grep`.

**Open questions (both reported, neither blocking):**
1. No doc page states selftest's exit codes; the module docstring is the single owner.
2. `scripts/fact_seeds.py:414` cites `selftest.py:382` (now 401). The seed's verify is a grep, so the
   row still holds; fixing the citation means regenerating the tracked `evidence/facts.jsonl`.

**Known reds that are the base's, not this lane's** (identical output on `052fb1d8a` in /tmp/wt-base):
`static_delta --base 1084f1eaa` (pieces.py), `check_sizes --changed 1084f1eaa` (1 over budget,
pieces.py), `selftest`'s `who` row (2 reds), `facts --check` 3 broken,
`test_primitive_duplication::test_no_file_under_scripts_gained_a_raw_runner`.
