/**
 * Shelf colours. Choices are data: a designer retunes a hue here and the
 * whole Atlas changes (docs: AGENTS.md, "Choices are data").
 *
 * The set starts from a colour-vision-safe categorical base, warmed toward
 * tea, with the lightness of neighbouring hues separated so no pair relies on
 * hue alone. Fills sit at low alpha over rag paper; the brick accent is
 * reserved for emphasis and is never a shelf.
 */
export interface Hue {
	/** On rag paper #f5efe3. */
	day: string;
	/** On the night ground #171310. */
	night: string;
	/** Plain name, for the legend and for people who cannot tell hues apart. */
	name: string;
}

export const HUES: Record<string, Hue> = {
	sencha: { day: '#5f7434', night: '#93a95e', name: 'Sencha green' },
	matcha: { day: '#2e7d6b', night: '#5fa88f', name: 'Matcha teal' },
	sky: { day: '#4e7fa6', night: '#82a9cc', name: 'Sky blue' },
	persimmon: { day: '#b5522d', night: '#d97e52', name: 'Persimmon' },
	hojicha: { day: '#8a5a2b', night: '#b98a52', name: 'Hojicha brown' },
	gold: { day: '#b9902a', night: '#d9b45b', name: 'Gold' },
	indigo: { day: '#2f5d8a', night: '#6e97c4', name: 'Indigo' },
	plum: { day: '#8e4a6b', night: '#bc7a9b', name: 'Plum' },
	aubergine: { day: '#6c4a8a', night: '#9a7fbc', name: 'Aubergine' },
	slate: { day: '#6b6f73', night: '#9aa0a3', name: 'Slate' }
};

export const HUE_ORDER = Object.keys(HUES);

/** The reader's four highlighter colours, as marks on the chart. */
export const KEEP_INK = {
	amber: { day: '#e0a82e', night: '#f0c45c' },
	sky: { day: '#5ba3d6', night: '#8cc4ec' },
	rose: { day: '#e07a8e', night: '#f0a0b0' },
	sage: { day: '#93b07a', night: '#b3cc9c' }
} as const;

export const GROUND = {
	day: { paper: '#f5efe3', ink: '#1f1a14', accent: '#7a2a18', muted: '#6f6656' },
	night: { paper: '#171310', ink: '#f0e6d2', accent: '#d97b5a', muted: '#a8977d' }
} as const;

/** A hue key for any shelf index, so any number of shelves gets a colour. */
export function hueKeyFor(index: number): string {
	return HUE_ORDER[index % HUE_ORDER.length];
}
