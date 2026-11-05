import type { Mark } from '../../reader/marks';

export type SourceRange = { blockIndex: number; startOffset: number; endOffset: number; quote: string };

/** Ephemeral reader state, owned by the notebook workspace or a standalone reader. */
export type SourceDraft = {
	composer: { range: SourceRange; text: string } | null;
	editing: { id: string; text: string } | null;
	editText: string;
	busy: boolean;
	problem: string;
	/** Successful writes that may have settled after this version was reloaded. */
	saved: Mark[];
	/** Successful deletions that may have settled after this version was reloaded. */
	removed: string[];
};

export function emptySourceDraft(): SourceDraft {
	return { composer: null, editing: null, editText: '', busy: false, problem: '', saved: [], removed: [] };
}
