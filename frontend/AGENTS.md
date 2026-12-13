# frontend/AGENTS.md

Root `AGENTS.md` applies. These rules cover frontend work only.

## Design intent

Keep the newspaper identity. Aim for Apple-level polish and Notion-level
coziness. Take the qualities, not UI copies.

- **Polish:** precise typography, spacing, and alignment; clear hierarchy;
  restrained motion; predictable interaction. Design focus, loading,
  empty, error, and recovery states as carefully as the happy path.
- **Coziness:** a calm, welcoming reading and writing space. Readable text,
  subtle warmth, considerate copy. No decorative clutter or visual noise.
- Keep personalization optional and reversible. Setup must not block
  reading, and essential controls must stay visible.
- Judge the result at 100 % in the real reader with real material, against
  a persona: first-time reader, daily reader scanning an edition, writer
  returning to unfinished work. Name the friction it removes. Taste alone
  is not a reason.
- Keep keyboard and touch access, visible focus, contrast, and
  reduced-motion support. Check affected viewport sizes and interaction
  states. Never trade usability for decoration.
- Prefer showing over telling on the UI.

## Responsiveness and privacy

Snappiness comes from architecture, not micro-optimisation. Give async
state one owner: the read, the reader's unconfirmed intent, and their
ordering. Split ownership lets a stale read win. Measure work per
interaction before optimising; treat responsiveness regressions as bugs to
prove, not taste. Keep perf, accessibility, and privacy work proportional
to the surface changed: render and send the minimum, log never (root
invariants), and reach for platform features before new dependencies.
