/**
 * The Look gallery's mirror of the style (ADR-0126 rule 4).
 *
 * The style's `looks.json` and `tokens.json` are the source of truth. The
 * gallery is display-only: a Look draws here, but choosing one is not saved.
 * `looks.parity.test.ts` fails when this mirror and the style disagree.
 */
export interface LookChoice {
	id: string;
	name: string;
	group: string;
	sentence: string;
	stock: string;
	ink: string;
	accent: string;
	second: string;
	lead: string;
	weight: number;
}

export const LOOKS: readonly LookChoice[] = [
	{ id: 'paper', name: 'Paper', group: 'Page', sentence: 'House style', stock: '#f2eee4', ink: '#1b221f', accent: '#876223', second: '#5b6e57', lead: 'cover', weight: 600 },
	{ id: 'daylight', name: 'Daylight', group: 'Page', sentence: 'Light stock', stock: '#e6d8b6', ink: '#1b221f', accent: '#70551a', second: '#c9b27a', lead: 'cover', weight: 600 },
	{ id: 'quiet', name: 'Quiet', group: 'Page', sentence: 'Type only', stock: '#f7f4ec', ink: '#222222', accent: '#6b6b6b', second: '#cccccc', lead: 'type', weight: 400 },
	{ id: 'vivid', name: 'Vivid', group: 'Page', sentence: 'Colour and big pictures', stock: '#f2eee4', ink: '#1b221f', accent: '#876223', second: '#37605b', lead: 'full', weight: 600 },
	{ id: 'cover', name: 'Cover story', group: 'Magazine', sentence: 'Full-bleed cover', stock: '#f2eee4', ink: '#1b221f', accent: '#876223', second: '#6b4a63', lead: 'full', weight: 600 },
	{ id: 'grid', name: 'Split', group: 'Magazine', sentence: 'Title left, picture right', stock: '#f2eee4', ink: '#1b221f', accent: '#876223', second: '#b9c8e0', lead: 'split', weight: 600 },
	{ id: 'watch', name: 'Watch', group: 'Watching', sentence: 'The lights go down', stock: '#1b211c', ink: '#f2eee4', accent: '#c9b27a', second: '#5b6e57', lead: 'full', weight: 600 },
	{ id: 'showroom', name: 'Showroom', group: 'Showroom', sentence: "A room after dark: the day's own picture, and a wall of work.", stock: '#161c19', ink: '#f2ecdc', accent: '#d9b451', second: '#8ea294', lead: 'full', weight: 600 }
];
