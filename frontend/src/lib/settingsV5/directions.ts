export type PaperDirectionId =
	| 'primary-construct'
	| 'laminated-playroom'
	| 'safelight-proof'
	| 'paste-up-manifesto';

export interface PaperDirection {
	id: PaperDirectionId;
	name: string;
	thesis: string;
}

export const ACTIVE_PAPER_DIRECTION: PaperDirectionId = 'primary-construct';

export const PAPER_DIRECTIONS: Record<PaperDirectionId, PaperDirection> = {
	'primary-construct': {
		id: 'primary-construct',
		name: 'The Primary Construct',
		thesis: 'The composing room as a construction sheet: warm drafting ground, ink-black rules, flat primary planes and a measuring spine.'
	},
	'laminated-playroom': {
		id: 'laminated-playroom',
		name: 'The Laminated Playroom',
		thesis: 'A clean composing room built from laminate samples: candy colour blocks, black outlines and hard offset shadows.'
	},
	'safelight-proof': {
		id: 'safelight-proof',
		name: 'The Safelight Proof',
		thesis: 'A darkroom: carbon-black shell, luminous exposure-strip spine and proof-paper sheets that hold dark ink.'
	},
	'paste-up-manifesto': {
		id: 'paste-up-manifesto',
		name: 'The Paste-Up Manifesto',
		thesis: 'A newsprint paste-up: halftone ground, fluorescent flats and condensed overprint display over disciplined rows.'
	}
};

export type DeskInkRole = 'red' | 'blue' | 'yellow' | 'green' | 'black' | 'bronze' | 'grey';

export const DESK_INK: Record<string, DeskInkRole> = {
	substack: 'yellow',
	news: 'black',
	world: 'black',
	nation: 'black',
	business: 'bronze',
	technology: 'blue',
	science: 'blue',
	health: 'blue',
	sports: 'red',
	entertainment: 'red',
	anime: 'red',
	local: 'yellow',
	watching: 'red',
	youtube: 'red',
	listening: 'green',
	long_reads: 'yellow',
	more: 'grey',
	practical: 'yellow'
};

export function deskInk(id: string | null): DeskInkRole {
	return (id && DESK_INK[id]) || 'grey';
}
