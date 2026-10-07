# Known environment issue: false "Import X could not be resolved" warnings

**Status:** open, environment only. No code change can fix it.
**Affects:** `lens_diagnostics` output and the editor's Problems panel.
**Does not affect:** `make verify-fast`, CI, or the code.

## Symptom

Every third-party import in a Python file is reported as unresolved:

```
L19: Import "pytest" could not be resolved
L20: Import "sqlalchemy" could not be resolved
L27: Import "app.config" could not be resolved
```

## Cause

The `pyright-langserver` child process that pi-lens spawns has its **working
directory set to the pyright install directory**, not the project root:

```
$ lsof -a -p <pid> -d cwd
node  <pid>  cwd  DIR  ...  /Users/dkat/.pi-lens/tools/node_modules/pyright/dist
```

Because the cwd is not the repo root:

- `pyrightconfig.json` is never found (`"venvPath": "."` would resolve to the
  pyright install directory).
- `[tool.pyright]` in the repo's `pyproject.toml` is never found.
- The daemon therefore resolves the harness interpreter
  (`/Users/dkat/.pi-lens/pip-tools/bin/python3`), which has none of the
  project's dependencies installed.

Confirmed directly:

```
$ /Users/dkat/.pi-lens/pip-tools/bin/python3 -c "import sqlalchemy"
ModuleNotFoundError: No module named 'sqlalchemy'

$ .venv/bin/python -c "import sqlalchemy"
# fine
```

A second contributing factor: the daemon started before `.venv` existed, and
pyright resolves its Python environment once at initialization.

## Evidence that the code is fine

The same imports resolve four independent ways:

| Check | Result |
|---|---|
| Runtime, from a clean interpreter | all imports resolve |
| `uv run pyrefly check .` (the CI gate) | 0 errors |
| Fresh `pyright` CLI, `.pi-lens` binary, 7 files | **0 errors, 0 missing imports** |
| Editable install (`hatchling`, `packages = ["backend/app"]`) | `app.*` importable from anywhere |

The fresh CLI run is the decisive one: the same pyright version, the same files,
different cwd — and zero findings.

Controlled experiment, same pyright binary, same file, only the cwd differs:

```
$ cd <repo> && pyright --outputjson backend/app/db.py
  reportMissingImports: 0

$ cd /Users/dkat/.pi-lens/tools/node_modules/pyright/dist && pyright --outputjson <repo>/backend/app/db.py
  reportMissingImports: 4
```

That isolates the cause to the working directory, nothing else.

## Workaround

Restart pi (or the pi-lens LSP) **after** `uv sync` has created `.venv`. The
daemon then resolves the project configuration correctly.

Do not silence these findings in code. An import suppression would also hide a
genuine missing dependency.

## Why this is not fixed from the repo

Two tempting workarounds, both rejected:

1. **Write `pyrightconfig.json` into the pyright install directory**
   (`~/.pi-lens/tools/node_modules/pyright/dist`). It works — verified, 0
   findings — but that directory is package-manager managed and would be wiped
   by any tool update. It would also apply to every repo on the machine, not
   just this one. A cosmetic warning is not worth a fragile global side effect.
2. **Add `# type: ignore` on the imports.** This would also hide a genuinely
   missing dependency, which is the one thing an import check exists to catch.

The real fix is a pi-lens launcher setting: spawn `pyright-langserver` with the
project root as its cwd, or pass `--project <repo>/pyrightconfig.json`. Failing
that, restart pi after `uv sync`.
