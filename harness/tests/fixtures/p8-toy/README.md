# p8-toy

A project that shares nothing with the daily tea. `docs/harness/FRAMEWORK.md` §11 names the adapter:
`harness/harness.toml` and `pyproject.toml` + `harness/bin/env.py::configure(root)` + `harness/selftest.toml`.

`harness/tests/test_p8_toy.py` copies `harness/core/` and `harness/bin/` top level beside this
fixture — never `tools/test_visibility/`, which is the tea's product — and runs the
portability probes: `proc.run`, `ids.parse`, `env.configure`, the seam gate, and `selftest`.
