"""Session telemetry this repository accepts, and the only two things it will parse itself.

`make session-report` answers "how did agents and humans actually spend their turns on this
repository" without owning a harness. The contract is `harness/session/README.md`: one
content-free row per turn, produced by a telemetry plugin and dropped at a path we read.
This package is the **reader** of that file, plus the one producer that is legitimately ours --
`receipts_rows` folds the guarded runs the guard already wrote, which is also the only signal a
human who runs commands without an agent ever emits.

There is deliberately no `pi` or `claude-code` emitter here. A harness-specific writer in this
repository would force one harness on every contributor and go stale the moment a real plugin
exists; the adapter belongs to the harness. The first pass's pi parse was a one-off and is not in
this repository: the worked example is `README.md`'s acceptance test, which needs no code here.
"""
