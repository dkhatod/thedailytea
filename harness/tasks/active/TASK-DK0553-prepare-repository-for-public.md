---
id: TASK-DK0553
title: "Prepare repository for public release"
owner: "Dhruv Khatod"
branch: ""
base: "8453bc9daa51d03ee10c09290834242a1982524d"        # HEAD sha at task creation; the gate diffs base..HEAD
status: BLOCKED
subproject: "foundation"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-05"
updated: "2026-12-05"
---

## Goal

Prepare the repository for publication with AGPL-3.0, documented attribution, and checksum-verified model downloads.

## Non-goals

Do not force-push or rewrite shared history without a verified backup and coordinated branch migration. Do not disturb unrelated work.

## Definition
- **Assumptions and readings:** The owner wants AGPL, small core models downloaded during image build, shared agent tools kept, and personal or disposable files removed; the owner later waived history migration.
- **Questions asked:** The owner chose AGPL, build-time model downloads and shared tools; the owner later chose to skip history migration.
- **Beyond the ask:** Verify complete provenance, use atomic checksum-checked downloads, preserve development setup, and prepare a safe history migration.
- **Raw material:** Model files and upstream records, Dockerfile, setup scripts, repo history and tracked artifacts.
- **Method and tools:** Failing tests, SHA-256 verified downloads, clean Docker build, targeted security and history inventory.
- **Independent proof:** Fresh Docker image downloads and runs models; tampered or missing files fail clearly; public-ready tree passes targeted checks.
- **Rewritten ask:** Prepare a safe public release, retain usable self-hosting, use AGPL, obtain the required models verifiably and plan the explicitly requested history rewrite.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** A self-hoster builds a fresh Docker image containing verified models; contributors can see license and reporting instructions.
- **Plausible failure:** A download changes or disappears, or the developer setup silently loses essential models.
- **Falsifier:** Fresh builds and checksum mismatch tests; verify each downloaded model against the known file digest.

## Plan
1. Inventory upstream models, existing setup, history and active worktrees.
2. Add a pinned fetch path with falsifying tests; remove tracked weights and disposable artifacts.
3. Add license, contribution and security guidance; verify the actual consumers.
4. Record the owner’s decision to retain history and scan the existing branch and tag refs.

## Progress
- Prepared AGPL-3.0-only, contribution and security guidance. Added pinned, SHA-256-checked model downloads and built a real Docker stack. Removed model binaries, Pi config and scratch scripts from the index while keeping local copies.
- Recorded model and screenshot rights questions in `docs/third-party-assets.md` and added seven upstream SIL Open Font License notices.
- Created an untouched local bare mirror and an isolated rewritten mirror. Removed private artifact paths, Pi files, tracked model weights and scratch scripts from the latter. Preserved rewritten copies of 25 remote-tracking branch tips under `refs/public-backup/`; no remote was changed.

## Recall
### 2026-12-05T00:05:59+00:00 deployment: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-12-05T00:05:59+00:00 tooling: RULE-016, RULE-013, RULE-011, RULE-008, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `LICENSE`, `CONTRIBUTING.md`, `SECURITY.md`, `docs/third-party-assets.md`
- `frontend/static/fonts/licenses/`
- `scripts/fetch_core_models.py`, `scripts/tests/test_fetch_core_models.py`
- `harness-local/public-release/original.git`, `harness-local/public-release/filtered-all.git` (local private mirrors; not tracked)

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Fresh Docker builds fetch verified models. | `docker compose --env-file /tmp/tdt-final-check/.env -p tdt-final-check --profile app up -d --build` | Three downloads verified; worker reports three models available; Docker smoke passed. | Future availability of upstream hosts. |
| Model fetch rejects invalid files and non-HTTPS URLs. | `uv run pytest scripts/tests/test_fetch_core_models.py -q` | 3 passed. | Model license rights. |
| Rewritten mirror excludes selected paths. | `git --git-dir=harness-local/public-release/filtered-all.git log --all --name-only -- harness-local/ .pi/ backend/app/core/models/*.onnx` | No selected paths remain reachable; fsck passed. | Paths not selected, active refs, or GitHub remote state. |
| Configured secret scan found no matches in rewritten mirror. | `docker run ... gitleaks git /repo --config=/config.toml --log-opts=--all --redact=100` | 2,595 commits scanned, no findings. | False negatives, uncommitted changes and unreviewed content. |
| Existing branch and tag history passed the configured secret scan. | `gitleaks git` against the original mirror with `--branches --tags --remotes` | 2,595 commits scanned; zero findings. | False negatives, historical privacy and asset rights. |

<!-- Legacy shape, still accepted:
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>
- kind: criterion_not_met
  criterion: <text from Goal>
-->

## Blockers
- Third-party model and screenshot rights, modified font naming, and private vulnerability reporting remain to be verified before publication. The owner chose to retain existing history, including previously removed private artifacts.

## Terminal Status
- **Current state:** Preparation and targeted checks complete; history migration waived by owner; third-party review remains open.
- **Next action:** Verify outstanding asset rights and enable private vulnerability reporting before publication.
- **PR:** None.
- **Merge commit:** None.

## Verification

``` bash
make verify-fast
```
