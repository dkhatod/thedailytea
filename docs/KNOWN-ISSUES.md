# Known issues

## RESOLVED: false "Import X could not be resolved" warnings

**Status:** resolved 2026-10-07 by restarting pi. Kept for the diagnosis.
**Affected:** `lens_diagnostics` output and the editor's Problems panel.
**Never affected:** `make verify-fast`, CI, or the code.

### Symptom

Every third-party import in a Python file was reported as unresolved:

```text
L19: Import "pytest" could not be resolved
L20: Import "sqlalchemy" could not be resolved
L27: Import "app.config" could not be resolved
```

### Actual cause

The `pyright-langserver` child process that pi-lens spawns inherits
`VIRTUAL_ENV` from the pi process. There was no `.venv` in the repository when
that session's daemon started, so the variable was absent, and pyright resolved
the harness interpreter instead:

```console
# stale daemon (started before `uv sync` created .venv)
$ ps eww -p <pid> | tr ' ' '\n' | grep VIRTUAL_ENV
(absent)

# fresh daemon after restarting pi
$ ps eww -p <pid> | tr ' ' '\n' | grep VIRTUAL_ENV
VIRTUAL_ENV=/Users/USER/Documents/cs/thedailytea/.venv
```

That interpreter has none of the project's dependencies:

```console
$ /Users/USER/.pi-lens/pip-tools/bin/python3 -c "import sqlalchemy"
ModuleNotFoundError: No module named 'sqlalchemy'
```

### Correction to an earlier reading

I first blamed the daemon's working directory, which is
`/Users/USER/.pi-lens/tools/node_modules/pyright/dist` rather than the project
root. That is real, and it does mean the daemon reads `pyrightconfig.json` and
`pyproject.toml` only relative to that path. But after a restart the **new
daemon has the same cwd** and resolves everything correctly. So cwd was a
contributing factor, not the cause. The missing `VIRTUAL_ENV` was decisive.

Evidence that the code was always fine:

| Check | Result |
|---|---|
| Runtime, clean interpreter | all imports resolve |
| `uv run pyrefly check .` (the CI gate) | 0 errors |
| Fresh `pyright` CLI from the repo root | 0 errors, 0 missing imports |
| Fresh `pyright` CLI from the pyright dist dir | 4 missing imports |
| After restarting pi, `lens_diagnostics` on 7 files | 6 clean, 1 unrelated finding |

### Fix

Restart pi **after** `uv sync` has created `.venv`. The daemon then inherits the
correct `VIRTUAL_ENV`.

### Two workarounds considered and rejected

1. **Write `pyrightconfig.json` into the pyright install directory**
   (`~/.pi-lens/tools/node_modules/pyright/dist`). It works, but the directory
   is package-manager managed and would be wiped by a tool update. It would also
   apply to every repo on the machine.
2. **Add `# type: ignore` on the imports.** This would also hide a genuinely
   missing dependency, which is the one thing an import check exists to catch.

### Lesson

An editor's diagnostics are only as good as its interpreter. Before treating a
wall of unresolved imports as a code problem, check which interpreter the
language server is actually using.
