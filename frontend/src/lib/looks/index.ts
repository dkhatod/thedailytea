/**
 * The look catalogue's names, mirrored from the backend (ADR-0039 §5).
 *
 * The backend table (`backend/app/composition/looks.py`) is the source of
 * truth for the closed set. `looks.parity.test.ts` reads that file and fails
 * when the two lists differ, so a look can never exist on one side only.
 *
 * The components (`Story`, `Brief`, `Line`, `Row`, `Tile`, `Agenda`) and
 * `lookFor` arrive with TASK-DK0093, when the composer starts resolving a look
 * per block. TASK-DK0092 ships the names so the parity gate exists first.
 */
export const LOOK_NAMES = ['story', 'brief', 'line', 'row', 'tile', 'agenda'] as const;

export type LookName = (typeof LOOK_NAMES)[number];

/** Whether a name is one this build can print. Tolerant, like the backend. */
export function isLookName(name: string): name is LookName {
	return (LOOK_NAMES as readonly string[]).includes(name);
}
