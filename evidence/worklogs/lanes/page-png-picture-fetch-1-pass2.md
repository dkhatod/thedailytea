# page-png-picture-fetch-1-pass2 — work log

**Wall clock:** 2026-12-19T18:14:00-05:00 → ~19:00-05:00 (~46 min)   **Commands:** 27   **Guarded seconds:** ~85 s
**Tip at start:** 6c8fcb370ece7688b5478449f5095571f9a9524e   **Tip at end:** bb911359813cc595af396e1aa32a87117fa1a451   **Files touched:** code/tests/docs/worklogs/STATE + derived report/tip_stamps/context-map

## LOG

```jsonl
{"t": "2026-12-19T18:29:38-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/page-png-picture-fetch-1-pass2 /tmp/wt-pic1p2 lane/page-png-picture-fetch-1", "exit": 0, "why": "worktree at 6c8fcb370"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/edition_reel/tests/test_picture_fetch.py -q -m 'not slow'", "exit": 0, "why": "baseline 7 passed before adding red tests"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/edition_reel/tests/test_picture_fetch.py -q -m 'not slow'", "exit": 1, "why": "red first: 17 failed (127.1, decimal/hex/octal, DNS alias, private/metadata, redirect, rebinding, invalid-image)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/edition_reel/tests/test_picture_fetch.py -q -k undecodable_cached_image", "exit": 1, "why": "red first slow corrupt cache: printed 1/1 drawn broken 0 exit 0"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/edition_reel/tests/test_picture_fetch.py -q", "exit": 0, "why": "after fixes: 31 passed (29 fast + 2 slow real reader)"}
{"t": "2026-12-19T18:30:16-05:00", "stamp": "observed", "cmd": "uv run pytest scripts/edition_reel/tests/test_picture_fetch.py -q", "exit": 0, "why": "post-format 31 passed in 11.46 s"}
{"t": "2026-12-19T18:30:36-05:00", "stamp": "observed", "cmd": "mutation: _address_refusal returns None; pytest -m 'not slow'; git checkout", "exit": 1, "why": "21 failed, 8 passed when address refusal disabled; restored"}
{"t": "2026-12-19T18:30:47-05:00", "stamp": "observed", "cmd": "mutation: _valid_image returns True; pytest -k decodable_image; git checkout", "exit": 1, "why": "invalid-image fetch test failed (fetched 2 not 0); restored"}
{"t": "2026-12-19T18:30:57-05:00", "stamp": "observed", "cmd": "mutation: pictures.mjs undecoded=false; pytest -k undecodable_cached_image; git checkout", "exit": 1, "why": "corrupt cache test failed (1/1 drawn broken 0); restored"}
{"t": "2026-12-19T18:31:31-05:00", "stamp": "observed", "cmd": "mutation: page.mjs noteImage+init error capture disabled; pytest -k undecodable_cached_image; git checkout", "exit": 1, "why": "corrupt cache test failed (1/1 drawn broken 0 exit 0); restored"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed --base 6c8fcb370", "exit": 0, "why": "sizes 0 over; picture_fetch 672/700, test 665/700"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --changed 6c8fcb370", "exit": 0, "why": "comments 0 unmarked after marking why constraints"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=6c8fcb370", "exit": 1, "why": "red before ruff format and unmarked-comment cleanup"}
{"t": "2026-12-19T18:33:52-05:00", "stamp": "observed", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "clean-tree rederive: report updated; walls-refresh 2 of 4 (parameter-proofs 45.3 s, scenarios 5.7 s) green; every pin matches"}
{"t": "2026-12-19T18:36:03-05:00", "stamp": "observed", "cmd": "check_sizes --changed --base 6c8fcb370; check_comments --changed; harness check --fail-on-seam; make log-lint; make verify-static-delta BASE=6c8fcb370", "exit": 1, "why": "sizes 0 over, comments 0, seam 0, log-lint 0 red; static_delta initially red 2 pyrefly, then 1 ruff B009, both fixed"}
{"t": "2026-12-19T18:38:35-05:00", "stamp": "observed", "cmd": "make verify-changed BASE=6c8fcb370; make tip-audit; sizes; comments; seam", "exit": 2, "why": "verify-changed stopped at static context-map STALE before LAST write; tip-audit 96/97 (stale suite receipt only), 0/4 walls stale at a7a4ac97e; sizes 0 over; comments 0; seam 0"}
{"t": null, "stamp": "none", "cmd": "make verify-static-delta BASE=6c8fcb370", "exit": 0, "why": "PASS 0 introduced, 0 pre-existing, 0 fixed (ruff/format/pyrefly/sizes)"}
```

## 1. Where I started, and why there

Read the pass2 brief, docs/harness/HEAD.md, the review JSON (2 blockers + 4 followups), the parent brief/worklog/STATE, and the be-ambitious and test-driven-development skills. The parent lane made visual comparison fetch missing plan URLs into the hash cache, but two guards were falsified: `validate_url` accepted IPv4 shorthand/numeric aliases and DNS aliases/internal ranges (and redirect inherited that), and a served cache file whose bytes did not decode was reported drawn/broken 0 while the reader already drew its missing plate. I reproduced both falsifiers red-first on the exact review inputs before touching production code: 17 safety/fetch tests failed and the slow corrupt-`.jpg` reader run printed `pictures 1/1 drawn broken 0` with exit 0.

## 2. The recon that paid, and the recon that did not

- Paid: reading `picture_fetch.validate_url` and `_SafeRedirect` showed both relied on only `localhost` + one `ipaddress.ip_address` parse; `127.1`, `2130706433`, `0x7f000001`, `0177.0.0.1`, `[::ffff:127.0.0.1]`, private/link-local/metadata literals and DNS aliases all passed. The fix had to live in one shared host/address policy used by validation, redirects and the connection itself.
- Paid: reviewing `Picture.svelte` and `page.mjs` showed a corrupt `<img>` is hidden by the reader (`onerror -> broken=true`), so settle alone can miss an element already removed; captured resource error events plus decode outcomes, then made `pictureTally` require evidence that served URLs actually decoded.
- Paid: `PIL` 13 is a dependency and verifies PNG/JPEG/WebP/GIF/AVIF; magic sniff + Pillow `verify()` rejects HTML and truncated magic-positive bytes before any cache write.
- Did not pay: running full `make verify-changed` before formatting/comment cleanup; the scoped static check named both immediately.
- Did not pay: mutating either failure capture alone — with only settle `noteImage` disabled the init-script error listener still catches the corrupt image (slow test passes), and with only the init-script listener disabled settle's `naturalWidth===0` catches it (slow test passes); only disabling both fails (1 failed, 30 passed). The test proves the combined capture, not either path individually.

## 3. Decisions, and what decided them

- One address policy: canonicalize numeric IPv4 (WHATWG-style decimal/octal/hex/short), parse IPv6 and embedded mapped/sixtofour/teredo addresses, resolve hostnames via `socket.getaddrinfo`, refuse if any resolved address is loopback/private/link-local/metadata/CGNAT/unique-local/unspecified/multicast/documentation/reserved; loopback allowed only by explicit `allow_loopback=True` test seam. Reversible: policy constants live in one module.
- Every redirect target goes through the same `validate_url`; the opened connection re-resolves, validates and pins one resolved IP at connect time (not just at URL validation) to guard DNS rebinding/TOCTOU. `_SafeRedirect` refuses before `super().redirect_request`; connection refusal is `_Refusal`, named cause per URL.
- Fetch rejects non-image/wrong-kind/undecodable bytes as `invalid-image` after magic sniff and Pillow `verify()`; no temp or cache file is written on failure. This does not retry corrupt bytes (permanent failure).
- Decode truth is two-sided: `page.mjs` records `image.decode()` rejection, `naturalWidth===0`, background probe failures, and init-script `img` error events; `pictures.mjs pictureTally` accepts a failed-URL set and excludes those served URLs from `printed`, counting them in `broken`/`missing`. `page_png` already failed on `broken` and existing `--allow-missing-pictures` keeps tolerance explicit.
- Docs now state exact bounds (2 attempts, 15 s per attempt, 32 MiB, 600-address budget, invalid-image and blocked causes); parent worklog followups corrected (pre-watching bytes 3,151,792, real pass1 tip sha, base baseline provenance 6 vs 8 primitives / 3 vs 5 uncached); no product code touched.

## 4. Dead ends, with their price

- First implementation used `is_site_local` on both address families; `check_sizes` not reached, pytest failed with AttributeError for IPv4 `100.64.0.1`; fixed with IPv6-only guard (~1 min).
- One full-file slow run hit another lane's stale Vite on port 4193 and got `no page plan stubday-a4 (404)`; rerunning alone and after that server moved passed. The lane's own port selection was already `free_port`; concurrent lanes on the shared machine can still race the ready probe (~3 s lost).
- Initially added multi-line explanatory comments in JS/Python; `check_comments --changed` redded 11 unmarked comments; converted them to one-line `why: ... · page-png-picture-fetch-1-pass2` markers and ruff-formatted the two Python files (~2 min).

## 5. What I could not find

No live dead/404/invalid image URL was fetched in pass2; real network corpus attempts are still the pass1 7+12 fetched / 0 unavailable recorded in the parent worklog, and the safety/decode falsifiers are local stub + real SvelteKit reader tests. A real dead-link probe day (or cache of fetched failure causes) would exercise the network failure path in the corpus. Neither page failure-capture path is individually forced by the slow corrupt-cache test: it passes with only settle `noteImage` disabled (the init-script error listener catches the error) and with only the init-script listener disabled (settle `naturalWidth===0` catches it), failing only when both are disabled (1 failed, 30 passed). The test proves the combined capture; forcing the reader to remove an `img` before settle would need a separate test.

## 6. Where I waited

No >= 30 s waits in pass2 except running the full owning test file twice (11.46 s + earlier red/green runs); compose was not used, reader slow tests took ~2.4-3.9 s each. Shared-lane Vite on port 4193 caused one 3 s flake as noted above.

## 7. What I would delete, and what I would keep

Delete the habit of accepting a content-type header or a single `ipaddress.ip_address` parse as URL safety; keep the one `_address_refusal` policy used by validation, redirect and connection, and the separate failure cause per URL so a stale cache file is named broken instead of silently counted drawn.

## 8. What I would tell the next lane, in three lines

1. Never validate a URL once at plan time and trust DNS later: reuse `_address_refusal` in validation, every redirect and connect-time pinning; keep `allow_loopback=True` only in tests.
2. A served file is not a drawn picture: capture browser decode/error outcomes and pass them to `pictureTally`; corrupt cached bytes must count broken and fail `page_png` unless allowed.
3. Run `uv run pytest scripts/edition_reel/tests/test_picture_fetch.py -q` (31 nodes, 2 slow) and re-run the mutations if touching address refusal, `_valid_image`, `settle` or `pictureTally`.

## 9. Honest numbers

- Owning tests: 31 passed (29 fast + 2 slow) in 11.46 s; baseline before red tests 7 passed; red-first 17 fast failures + 1 slow failure. `evidenced` by pytest output and LOG rows.
- Mutations: address refusal disabled -> 21 failed / 8 passed; `_valid_image` bypassed -> 1 failed; `pictureTally` failure ignored -> 1 failed; both page failure captures disabled -> 1 failed (either capture alone leaves the slow test passing). `evidenced` by mutation rows above.
- Final `make verify-changed BASE=6c8fcb370` at bb9113598: green 94 passed, 0 failed, 0 error, 0 skipped; static 8.6 s + tests 57.8 s = 68.7 s over 8 selected test files (reproduced by review). `evidenced` by review checks and pass2 report.
- Diff: fix commit 15675614e (8 files, +662/-70) + typing commit 6b391bb44 + worklog/report/tip_stamps/context-map derived commits; no backend/app or frontend file changed (0 product code). `evidenced` by `git diff --stat 6c8fcb370..HEAD` in Checks.
- Time cost: SSRF policy canonicalization + DNS pinning and decode error instrumentation were the bulk; no controlled benchmark claimed. `unevidenced`.

## 10. Tools I did not use, and why

- `make find`: `not_known` — located files by brief paths and grep.
- `make explain`: `not_used` — read source and checks directly.
- `make cost`: `not_run` — no heavy suite started.
- `make verdict`: `not_run` — no merge/push; lane report names checks.
- `make lanes`: `not_used` — single worktree.

## Ambition and reframe

**Goal beyond the goal:** a visual evidence renderer must treat both network origins and decoded pixels as untrusted inputs, so every refusal or failed decode becomes a named, counted state before or after the cache rather than a silent placeholder or drawn count. **Types that fit:** Altitude and Depth; Range skipped as a narrow two-blocker fix with security/rendering borrowings noted below. **Altitude ladder:** rung 1 would string-blacklist `127.1`/validate headers; rung 2 (reached) makes one canonical address policy (weird IPv4/IPv6, DNS, redirects, connect-time pinning) and decode-truthful tally with red-first local stub, real Playwright reader and mutation proofs; rung 3 (not built) is a shared rejected-address/fetch-failure policy for every rehearsal tool plus product runtime fetch-on-miss, out of scope here. **Depth:** worked from the reviewer's exact falsifiers and raw browser/DOM behavior (`Picture.svelte` removes failed `<img>`, `page.mjs` settle promise), added WHATWG numeric-IPv4 canonicalization, embedded IPv6, any-resolved-address refusal, DNS rebinding re-validation/pinning, magic+Pillow byte verification, and independent judges in pytest mutations and the red-pixel real-reader shot. **Range:** borrowed from SSRF egress defense (canonicalize, resolve, check all addresses, pin), browser decoder semantics (resource error events + decode promise), and evidence provenance (named causes, counts agree with pixels). **Reframe:** the defect is not "missing validation lines" but **untrusted-input truthfulness in an evidence instrument** — URL identity is not a string check and a served cache entry is not a drawn pixel; both must be proved at their real boundary. **Honest limits:** no product code touched; no live unavailable URL fetched in pass2; init-script error capture remains defense-in-depth without an individual forced-removal test; retries/budget are documented exactly but not benchmarked.

## 11. Checks

- `make verify-static-delta BASE=6c8fcb370`: PASS — ruff 0 introduced, format 0, pyrefly 0 introduced, sizes 0 (after fixing B009/pyrefly typing in 6b391bb44).
- `uv run python scripts/check_sizes.py --changed --base 6c8fcb370`: 0 over budget, 0 over ceiling; picture_fetch 678/700, test_picture_fetch 665/700.
- `uv run python scripts/check_comments.py --changed 6c8fcb370`: 0 unmarked comments added (11 initially red -> why-markers in one-line constraints).
- `uv run harness/bin/harness.py check --fail-on-seam --base 6c8fcb370`: no seam touches detected (doc-change gate only).
- `make log-lint`: 0 red enforced tracked logs (235 tracked log(s), 0 of 235 opening-only).
- `make tip-audit`: 96/97 checks pass, sole red = stale lander suite receipt `evidence/suite_green.json` read at f3dab3b70fdc; 0 of 4 walls stale at a7a4ac97e.
- `uv run python scripts/rederive.py`: clean tree every pin matches; refreshed report and walls (parameter-proofs 45.3 s, scenarios 5.7 s green; later 0 of 4 walls to re-read after typing/report commits).
- `make verify-static-changed BASE=6c8fcb370`: first run red only at context-map STALE before the LAST `context_map.py --write`; final run green after LAST write and final worklog commit (see final LOG/report).
- `make verify-changed BASE=6c8fcb370` at bb9113598: first run stopped at static context-map STALE (suite not run); final run after LAST write is green 94 passed, 0 failed, 0 skipped in 68.7 s (static 8.6 s + tests 57.8 s) with owning tests 31 passed included.
- No merge/push; review is queued separately as `page-png-picture-fetch-1-pass2`.
