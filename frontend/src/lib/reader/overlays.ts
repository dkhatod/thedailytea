/**
 * The two transient overlays, as data.
 *
 * They live here, not in the component that draws them, because the reader's
 * state has to hold them and a `.svelte` module cannot export a type to a
 * plain TypeScript module.
 */
import type { Camera, Pad } from './camera';
import type { Axis, Direction } from './gestures';
import type { PageRef } from './readerModel';

/**
 * A directional turn in flight: the spread leaving and the spread arriving,
 * each drawn at its own camera.
 */
export interface Slide {
	from: string[];
	to: string[];
	oldCamera: Camera;
	newCamera: Camera;
	axis: Axis;
	dir: Direction;
	/** Where the gesture left the paper; the slide leaves from there. */
	pull: Pad;
}

/** The cover-open flight: the joined spread flying from the tapped thumbnail. */
export interface CoverFlight {
	/** The spread this flight is opening, for the settle guard. */
	gi: number;
	/** The joined spread's rect in stage px, at the landing camera. */
	rect: { x: number; y: number; w: number; h: number };
	dx: number;
	dy: number;
	k: number;
	tapped: 'left' | 'right' | 'solo';
	/** The spread's pages, in book order. */
	spread: [PageRef, PageRef];
	flying: boolean;
}
