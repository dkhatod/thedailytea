"""The perf-loop gate's own sabotage rows: the four clauses of `scripts/check_perf.py`.

Split from `sabotage_catalogue_gates.py` when that file (ceiling 700) took the perf rows;
data only: one `Entry` per clause the gate can drop, the proof that a dropped clause reds a
test instead of going green.
"""

from __future__ import annotations

from sabotage import Entry  # pyrefly: ignore[missing-import]

PERF_ENTRIES: tuple[Entry, ...] = (
    # --- perf-loop C: the gate's own four clauses, mutated so a dropped clause is a red test ---
    Entry(
        name="check-perf-drop-share-check",
        guard="scripts/check_perf.py share check",
        target="scripts/check_perf.py",
        find=(
            "        if float(current) > float(pinned) + 1e-9:\n"
            "            reds.append(\n"
            '                f"family {family}: share {float(current):.1f} % > pin '
            '{float(pinned):.1f} %"\n'
            "            )\n"
        ),
        replace="        if False:  # sabotaged: drop the share check\n            pass\n",
        gate="uv run pytest scripts/tests/test_check_perf.py -q",
        expect="test_family_share_above_pin_reds_naming_the_family",
        note="a family share above its pin is the load-robust half of the gate; dropping the "
        "comparison must red its test, never green.",
    ),
    Entry(
        name="check-perf-drop-pool-refusal",
        guard="scripts/check_perf.py pool refusal",
        target="scripts/check_perf.py",
        find='    if measured["pool_sha"] != pin["pool_sha"]:',
        replace="    if False:  # sabotaged: drop the pool refusal",
        gate="uv run pytest scripts/tests/test_check_perf.py -q",
        expect="test_pool_sha_mismatch_not_comparable_exit_2",
        note="a re-frozen pool is NOT COMPARABLE; dropping the refusal compares two different "
        "pools and calls the answer green.",
    ),
    Entry(
        name="check-perf-allow-raise-without-row",
        guard="scripts/check_perf.py raise door",
        target="scripts/check_perf.py",
        find=(
            "        if isinstance(old, (int, float)) and float(value) > float(old) + 1e-9:\n"
            "            if key not in raises:\n"
            '                refused.append(f"{key}: pin {old} -> measured {value} (raise has '
            'no reason row)")\n'
        ),
        replace=(
            "        if isinstance(old, (int, float)) and float(value) > float(old) + 1e-9:\n"
            "            if False:  # sabotaged: allow a raise without a row\n"
            '                refused.append(f"{key}: pin {old} -> measured {value} (raise has '
            'no reason row)")\n'
        ),
        gate="uv run pytest scripts/tests/test_check_perf.py -q",
        expect="test_write_raise_refused_without_a_reason_row",
        note="only-falls is the pin's ratchet: a raise without {reason, owner, expiry} must be "
        "refused, not written into the baseline.",
    ),
    Entry(
        name="check-perf-treat-missing-as-zero",
        guard="scripts/check_perf.py missing not measured",
        target="scripts/check_perf.py",
        find=(
            "    missing = [key for key in REQUIRED_MEASURED if key not in measured]\n"
            "    if missing:\n"
            "        return [f\"snapshot is missing {', '.join(missing)}\"]\n"
        ),
        replace="    return []  # sabotaged: treat a missing/partial snapshot as measured\n",
        gate="uv run pytest scripts/tests/test_check_perf.py -q",
        expect="test_partial_bench_not_measured_exit_2",
        note="a missing or partial snapshot must exit 2 NOT MEASURED; treating absence as a "
        "zero reading makes a deleted bench section green.",
    ),
)
