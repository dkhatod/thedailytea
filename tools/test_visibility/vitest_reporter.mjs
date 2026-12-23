/**
 * TDT observer reporter for Vitest: skip notes + per-attempt states.
 *
 * The built-in JSON/JUnit reports cannot carry the note passed to
 * `ctx.skip(note)` nor individual retry attempts (a retried test's errors
 * are aggregated into one list). This reporter closes that gap by writing
 * one JSON array to `native/vitest-observer.json` in the observer run dir:
 *
 *   [{file, name, state, note, mode,
 *     attempts: [{state, errors: [{message}]}]}]
 *
 * `file` is the module's project-relative id, `name` the test's full name
 * (``outer > inner > passes``), `note` the `ctx.skip()` note or null
 * (declarative `test.skip` carries none), `mode` the test's
 * `options.mode`, and `attempts` is empty for tests that never ran an
 * attempt. Notes and messages are trimmed and capped at 500 chars here;
 * the lake ingestor re-scrubs and re-bounds to 120 like the pytest lane.
 * This reporter is fail-soft: any error is reported to stderr once and
 * never changes the Vitest run's exit or output.
 *
 * Invocation (direct, no observer):
 *   vitest run --reporter=/abs/path/to/vitest_reporter.mjs
 * Vitest instantiates the default export with the reporter's options, so
 * the tuple form `--reporter=[path, {outputPath}]` (config form) also
 * works. Output path resolution, in order:
 *   1. options.outputPath / options.output / options.path
 *   2. $TDT_VITEST_OBSERVER_PATH (explicit full file path)
 *   3. $TDTOBS_RUN_DIR/native/vitest-observer.json (observer runs; this
 *      is the env `run_core` already sets for pytest children)
 *   4. ./native/vitest-observer.json under the process cwd
 *
 * Lifting the run_core refusal (out of scope here): `run_command` in
 * run_core.py currently raises `runner_unavailable` for every non-pytest
 * runner before any adapter loads, and the adapter branches below it are
 * dead code — `vitest.py` is parser-only and has none of the
 * `native_path` / `configure_env` / `versions` / `finalize` /
 * `identifier` / `check_discovery` / `manifest_fields` functions those
 * branches call. Lifting needs that adapter surface implemented, plus:
 *   - append `--reporter=<TOOL_DIR>/tools.test_visibility/vitest_reporter.mjs`
 *     to the injected Vitest command (additional `--reporter` flags stack;
 *     the json/junit/list reporters are unaffected), execute mode only;
 *   - no new env is required: the reporter derives its path from the
 *     TDTOBS_RUN_DIR run_core already exports to the child (or set
 *     TDT_VITEST_OBSERVER_PATH explicitly in `configure_env`).
 * Until then this file is exercised only by direct invocation / fixtures.
 */

import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";

// Ingest re-bounds to 120; capture keeps a little context for debugging.
const CAP = 500;
let warned = false;

function warn(error) {
  if (warned) return;
  warned = true;
  const message = error instanceof Error ? error.message : String(error);
  console.error(`[tdt-observer] vitest reporter failed (run unaffected): ${message}`);
}

function bound(value) {
  if (typeof value !== "string") return null;
  const trimmed = value.trim();
  return trimmed ? trimmed.slice(0, CAP) : null;
}

function outputPath(options) {
  for (const key of ["outputPath", "output", "path"]) {
    if (typeof options?.[key] === "string" && options[key]) return options[key];
  }
  if (process.env.TDT_VITEST_OBSERVER_PATH) {
    return process.env.TDT_VITEST_OBSERVER_PATH;
  }
  if (process.env.TDTOBS_RUN_DIR) {
    return join(process.env.TDTOBS_RUN_DIR, "native", "vitest-observer.json");
  }
  return join(process.cwd(), "native", "vitest-observer.json");
}

function collectTests(collection, found) {
  const items =
    typeof collection?.array === "function" ? collection.array() : [...(collection ?? [])];
  for (const item of items) {
    if (item.type === "test") found.push(item);
    else if (item.children) collectTests(item.children, found);
  }
}

function allTests(testModule) {
  try {
    if (typeof testModule.children?.allTests === "function") {
      return [...testModule.children.allTests()];
    }
  } catch {
    // Fall through to the manual walk below.
  }
  const found = [];
  collectTests(testModule.children, found);
  return found;
}

function entryFor(test) {
  const result = typeof test.result === "function" ? test.result() : {};
  const attempts =
    typeof test.attempts === "function" ? test.attempts() : [];
  return {
    file: test.module?.relativeModuleId || test.module?.moduleId || "",
    name: test.fullName ?? test.name ?? "",
    state: result?.state ?? null,
    note: bound(result?.note),
    mode: test.options?.mode ?? null,
    attempts: [...attempts].map((attempt) => ({
      state: attempt?.state ?? null,
      errors: [...(attempt?.errors ?? [])].map((error) => ({
        message: bound(error?.message) ?? "",
      })),
    })),
  };
}

export class VitestObserverReporter {
  constructor(options = {}) {
    this.options = options && typeof options === "object" ? options : {};
  }

  onTestRunEnd(testModules) {
    try {
      const entries = [];
      for (const testModule of testModules ?? []) {
        for (const test of allTests(testModule)) {
          try {
            entries.push(entryFor(test));
          } catch (error) {
            warn(error);
          }
        }
      }
      const out = outputPath(this.options);
      mkdirSync(dirname(out), { recursive: true });
      writeFileSync(out, `${JSON.stringify(entries)}\n`, "utf8");
    } catch (error) {
      warn(error);
    }
  }
}

export default VitestObserverReporter;
