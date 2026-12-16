# Session telemetry — the contract, not the emitter

`make session-report` says what this repository can say about agent and human turns **without
owning a harness**. The contract below is what a telemetry plugin must produce; `harness/session/`
reads it and nothing more. No `pi` or `claude-code` emitter lives here on purpose: a
harness-specific writer would force one harness on every contributor and go stale the moment a real
plugin exists. The first pass's pi parse was a one-off and is not in this repository: the worked
example a plugin's output is checked against is the acceptance test in item 7 below, which needs
nothing but the plugin's own output and the harness log it came from.

Run: `make session-report` · `ARGS=--json` · `ARGS=--check` · `ARGS=--scope=repo` ·
`TDTOBS_TELEMETRY=/path/to/telemetry.jsonl`.

## The row contract (v1) — one line per turn, JSONL, content-free

```json
{"schema": 1,
 "source": {"harness": "pi", "host": "<12 hex>", "user_hash": "<12 hex>", "session": "<id>",
            "bytes": 35190392, "sha256": "<16 hex>"},
 "rev": {"repo": "tea-pgstack", "cwd": null, "branch": null},
 "ts": "2026-12-14T15:44:54Z", "turn": 17, "role": "assistant",
 "tokens": {"input": 21550, "output": 564, "cache_read": 3956, "cache_write": null},
 "tool": "bash", "tool_ok": true, "lane": "scorecard", "seconds": null,
 "missing": ["tokens.cache_write", "lane"]}
```

| field | rule |
|---|---|
| `schema` | `1`. Any other value is rejected, never guessed. |
| `source.harness` | `pi · claude-code · codex · receipts · other`. Anything else is rejected: an unlabelled harness is `unknown`, not a guess. |
| `source.host`, `source.user_hash` | hashes, never names. They are the namespace `--scope=me|repo` filters on. |
| `source.bytes`, `source.sha256` | the pin of the file the rows came from, so aggregates commit and logs never do. |
| `ts`, `role` | ISO-8601 UTC; `user · assistant · system · operator` (`operator` = a human or lane that ran a guarded run). |
| `turn`, `tokens`, `tool`, `tool_ok`, `lane`, `seconds` | nullable. **A null is a measurement you do not have, never a zero.** |
| `tokens.*` | four counts; a harness that exposes three names the fourth `tokens.cache_write`. |
| `missing[]` | every null's reason. Naming a field that *has* a value is a contract breach (`schema.problems`). |

Three rules the reader enforces, each with a test named after the accident: a `0` where `missing`
says the count was unmeasured is rejected; an unexplained null is rejected; an unknown harness
is rejected. `lane` is the **join key** — sessions are per-developer and ephemeral, lanes are the
unit of work — so an unresolved lane stays `null` and is counted, not filed under "other".

## The plugin evaluation checklist (what an installed plugin must expose)

1. One JSONL line per turn, `schema: 1`, matching the table above — **no prompt, response, file
   body or command line**, since `cmd` can carry a path or a token.
2. Per-turn `tokens.input/output`; `cache_read`/`cache_write` only if the harness knows them —
   otherwise `null` + `tokens.cache_read` in `missing`.
3. `tool` name and `tool_ok` per tool call; `role` distinguishing the manager from a subagent turn.
4. `lane` resolved from branch/claim where the harness can see it, else `null` + `missing`.
5. The pin: `source.bytes` + `source.sha256` of its own output file, so `--check` can reprocess it.
6. Append-only, one file, path given to us (`TDTOBS_TELEMETRY`); never rewrite history.
7. **Acceptance test:** run it over one real session, then compare its turn count against
   `grep -c '"type":"turn"'` (or the harness's own equivalent) on that session's log — equal, or
   the plugin is not ready. Both numbers come from the plugin and the log, so the test needs no
   code from this repo.

## What this cannot see

Subagent internals (a manager's notice is one row, not the subagent's turns); a lane that ignored
the kit entirely (counted as `silent_lanes`, never dropped); and any contributor whose harness has
no plugin installed — which is exactly why the page prints `NOT MEASURED` instead of a zero.

## Provenance and rollback

`evidence/session/aggregate.json` is the committed aggregate `--check` compares against; it carries
each source's pin and the study's totals. Delete it and the report still prints — `--check` then
says it has nothing to compare, which is a state, not a failure.
