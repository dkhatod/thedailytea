# frontend/AGENTS.md
Root AGENTS.md applies. These rules cover frontend work only.

## Design intent
Keep the newspaper identity. Aim for Apple-level polish and Notion-level
coziness. Take the qualities, not UI copies.
- Test each change against a persona: first-time reader, daily edition scanner,
  returning writer. State the friction it removes. Taste alone is not a reason.
- Design every state: focus, loading, empty, error, recovery.
- Personalization is optional and reversible, with good defaults. Setup never
  blocks reading. Essential controls stay visible.
- Keep keyboard and touch access, visible focus, contrast, and reduced-motion
  support. Check the affected viewport sizes.
