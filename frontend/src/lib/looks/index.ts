// why: LOOK_NAMES is the reader's own vocabulary for stored looks; looks.parity.test.ts pins it · ADR-0088 am.38
export const LOOK_NAMES = ['story', 'brief', 'line', 'row', 'tile', 'agenda', 'contents'] as const;

export type LookName = (typeof LOOK_NAMES)[number];

/** The stacked looks the composer places one entry at a time (design §5.3–5.6). */
export const ENTRY_LOOKS = ['line', 'row', 'tile', 'agenda', 'contents'] as const;

export type EntryLook = (typeof ENTRY_LOOKS)[number];

/**
 * The look this placement was composed with, or null when it printed none.
 *
 * why: an edition before version 8 stored no look and keeps its role-based path · docs/composition-engine.md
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
