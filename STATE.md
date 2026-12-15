# STATE — land-instrument (land/final3)

**Next command:** `make lane-start LANE=land-instrument` — done; then the red test for the
writer's `## LOG` detection (`scripts/tests/test_evidence_lane_start.py`).

**Open question:** the `## LOG` red itself is **untracked** — `worklog_log.py` and the split
`worklog_lint.py` exist only in `/tmp/wt-lstart/harness-local/agent-workflow/tools/`, which
`.gitignore:12` excludes. §71 says the tracked home is `harness/devx/`. Landing them there is a
placement decision for the owner, not a landing; the proofs below ran the lane's own modules
copied into the worktree's gitignored `tools/` (sha256 recorded in the log).

**Last thing that worked:** both lane branches merged `--no-ff` on `land/final3` @ `092d9b3c2`
with a clean `merge-tree` each; `make lane-start LANE=probe-l3` created the work log and the
sidecar with `"stamp": "observed"` and changed no byte on a second run.

**Found, not yet fixed:** `scripts/evidence.py::lane_start` decides "the block exists" with a
substring test (`LOG_HEADER in existing`), so a log that only *mentions* `## LOG` in prose is
reported `(kept)` and stays red — the writer shares the trial grep's exact foolability (§72).
