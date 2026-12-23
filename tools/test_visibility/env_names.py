"""The environment names the observer's parameter crosses under, and nothing else.

`TDT_COVERAGE_NIGHTLY` is the harness's own spelling. The **observed child** cannot read it:
`backend/app/config.py` refuses any unknown `TDT_`-prefixed name (`_reject_typoed_env_vars`),
and the FastAPI app is built inside those children, so handing it the harness spelling kills
every module that constructs `Settings` at import. On 15 Dec that was 18 collection errors in
the nightly feed, `not_run: 6569`, 0 tests executed, for 4 minutes -- the loop that should fill
the lake could not collect, and said nothing. `run_core.run_command` renames the parameter on the
way
out, so the harness keeps its spelling and the app keeps its contract.

**Why these are not in the collector.** They are names, not measurement. `coverage_collect` is
an adapter in the `cli` split's sense (it imports `coverage` on demand), and `run_core` needs
these two strings before any run starts -- so a module-top import of the collector made
`import tools.test_visibility.cli` load an adapter, which the split forbids (20 Dec, red:
`tools/test_visibility/tests/test_cli_split.py`
`::test_importing_cli_loads_no_adapter_module`). A name has one
home that is not an adapter; this is it. File deliberately stays small: a new file starts at its
ceiling, and a name module should never acquire a second reason to exist.
"""

from __future__ import annotations

#: The coverage parameter the harness sets on itself.
COVERAGE_ENV = "TDT_COVERAGE_NIGHTLY"

#: The spelling the observed child reads. `run_core.run_command` renames one to the other; see
#: the module docstring for the 15 Dec incident that fixed this spelling.
CHILD_COVERAGE_ENV = "TDTOBS_COVERAGE_NIGHTLY"
