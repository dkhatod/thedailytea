# Writing that earns its bytes — the substance lint

**Slop is confident prose without a source.** Length is not the enemy: a 6 KB brief that saves a lane an hour is cheap, and a
200-word page of hedged generalities is expensive no matter how short it is. So the rules are about *claims*, not bytes.

## The five tests (every report, brief, evidence page)

1. **The deletion test.** Delete each sentence; if no decision, command, number or owner changes, it was slop.
2. **The provenance test.** A number without a unit is a typo; a number without a command is a rumour. `NOT MEASURED (<reason>)`
   beats a plausible integer.
3. **The owner test.** Every recommendation names a person/role *and* a reversibility cost ("one row", "a message change",
   "a design change"). "Should be improved" is not a recommendation.
4. **The tense test.** Present tense for what runs (`make verdict` prints …), past for what was run (`ran at 14:02, exit 0`),
   future only for what is explicitly proposed. Nothing is written as done that was not executed.
5. **The hedge test.** `may`, `might`, `could`, `generally`, `should consider` are legal **only** where the sentence also says
   what would settle it. Otherwise delete the hedge and the claim.

## `make writing-lint` (planned, not built; declared non-gate; runs on changed docs in `verify-docs`)

Mechanical checks, each with a line number:

- **banned filler** (case-insensitive): `it's important to note`, `it should be noted`, `in order to`, `comprehensive`,
  `leverage`, `robust`, `seamless`, `delve`, `landscape`, `holistic`, `best practices` (without a citation), `various`,
  `numerous`, `a wide range of`, `plays a crucial role`, `in today's`, `when it comes to`.
- **assertion paragraph**: a paragraph of > 80 words containing **no digit, no backticked command, and no `file:line`** →
  finding. (Prose that explains is fine; prose that *asserts* without evidence is the pattern.)
- **orphan number**: a sentence with a bare integer and no unit within it (`3` vs `3 runs`, `6.3 s`, `14 of 19`) → finding.
- **unsourced superlative**: `fastest|slowest|better|best|worst|significantly` in a sentence without a comparative figure →
  finding.
- **report shape**: a lane report missing `performance`, `efficiency`, `extensibility`, `flexibility`, `future-proofing`, or the
  five-commands section → finding (this already exists in `briefs-lint`; keep one implementation).

## What the lint must NOT do

- It must not cap file size (see `HEAD.md`: the read cut is the only mechanical length).
- It must not flag jargon that this repo defines (`lane`, `receipt`, `lake`, `stratum`, `refusal`, `étude`) — a glossary
  exception list, one line each, in the script.
- It must not reward brevity: a page that fails the deletion test and passes the word count is still slop.
