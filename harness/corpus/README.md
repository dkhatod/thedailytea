# Corpus

Replayable failure scenarios. Each scenario is a JSON file:

```json
{"id": "C-001", "title": "Import-linter catches service import",
 "command": "make verify-fast", "expect_returncode": 0}
```

`harness corpus run` executes every scenario and reports pass/fail. Scenarios
capture a failure we have hit before so that the fix stays fixed: when a bug
is repaired, add a scenario whose command would have failed before the fix.
