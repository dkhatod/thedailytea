---
governs: scripts/test_value.py scripts/value_report.py scripts/mutation_probe.py scripts/defect_replay.py
verified: 2026-12-22
---

# What is a test worth?

`make test-value` reads four signals and classifies every test; green means all four signals were read and every row names its rule. Exit 2 means a signal is missing and names the command that builds it — an absence is never a zero. Nothing is deleted by the tool: it prints candidates, and a deletion is a separate reviewed act.

## The four signals

| It earns its place because | Measured by | How it can be wrong |
|---|---|---|
| It kills a mutant no other test kills | `scripts/mutation_probe.py <module> --keep-kills <dir>` | The map is only as good as its sample; `-x` makes every kill look unique, so it runs without `-x`. |
| It catches a shipped defect replayed from an old fix | `scripts/defect_corpus.json` (`defect_replay.py`) | Stale node ids are counted `stale`, never a catch. |
| It pins a refusal code a reader is shown | the closed refusal-code registry | A code no surface prints earns nothing. |
| It declares why it exists | `# test-value: declare <class> — <reason>` | A reason with no class is unproven. |

A test with none of these is `unproven`, the deletion-queue candidate; `redundant` is a test whose unique value another test already covers. Classes are defined by this model, not a second taxonomy.

## Deletion queue and ratchet

The queue is a reviewed committed file (`harness/report/test-taxonomy-queue.json`), not a live-generated list; the headline is read at its own denominator (unmeasured vs judged rows), and `make test-taxonomy ARGS=--check` is a shrink-only ratchet over it.

```sh
make test-value                         # value report from the lake
make test-taxonomy                      # signals, classes, headline, queue, controls
make test-taxonomy ARGS=--queue         # rewrite the committed queue (map-needing)
make test-taxonomy ARGS=--check         # ratchet only; exit 1 on red
make test-taxonomy ARGS=--propose       # modules to map next with measured cost
```

Cost, kill maps and peak memory are machine-local by design; a fresh runner reports missing signals as exit 2, not fake zeros. Validity/freshness: `make test-health`. If a run is killed, the marker and `--restore` resume it. Lake schema/retention: [testing visibility](testing-visibility.md).
