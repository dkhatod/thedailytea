/**
 * The look catalogue's names, mirrored from the backend (ADR-0039 §5).
 *
 * The backend table (`backend/app/composition/looks.py`) is the source of
 * truth for the closed set. `looks.parity.test.ts` reads that file and fails
 * when the two lists differ, so a look can never exist on one side only.
 *
 * `Line`, `Row`, `Tile`, `Agenda` and `Contents` are the stacked looks; `Story`
 * and `Brief` keep the page's own paths, which measure a body block
 * (TASK-DK0093). `Contents` prints pointers at other sections (ADR-0045).
 */
export const LOOK_NAMES = ['story', 'brief', 'line', 'row', 'tile', 'agenda', 'contents'] as const;

export type LookName = (typeof LOOK_NAMES)[number];

/** The stacked looks the composer places one entry at a time (design §5.3–5.6). */
export const ENTRY_LOOKS = ['line', 'row', 'tile', 'agenda', 'contents'] as const;

export type EntryLook = (typeof ENTRY_LOOKS)[number];

/**
 * The look this placement was composed with, or null when it printed none.
 *
 * Null means an edition composed before version 8, which stored no look: the
 * page keeps the role-based path it printed then, so an old paper is unchanged
 * (ADR-0039 D5).
 */
export function lookFor(display: { look?: string } | undefined): LookName | null {
	const name = display?.look;
	return name !== undefined && isLookName(name) ? name : null;
}

/** Whether a look is one of the stacked entry looks. */
export function isEntryLook(name: LookName | null): name is EntryLook {
	return name !== null && (ENTRY_LOOKS as readonly string[]).includes(name);
}

/** Whether a name is one this build can print. Tolerant, like the backend. */
export function isLookName(name: string): name is LookName {
	return (LOOK_NAMES as readonly string[]).includes(name);
}
