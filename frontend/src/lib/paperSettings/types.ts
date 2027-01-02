import { KIND_ROWS } from '../generated/kindPolicy';
import type { Room } from '../settingsV5/deskChoices';
import type { LibrarySource } from '../settingsV5/types';
import type { components } from '../api/generated/client';

type Schemas = components['schemas'];

export type { LibrarySource, Room };

export interface AddNewResult {
	ok: boolean;
	message?: string;
}

export interface SectionRow {
	id: string;
	name: string;
	parent: string | null;
	room: Room;
	hidden: boolean;
	position: number | null;
	cloth?: string | null;
	isReader?: boolean;
	origin?: 'style' | 'custom';
	intent?: Schemas['SectionIntent'];
	mode?: 'derived' | 'arranged';
	constraints?: Schemas['SectionConstraints'];
	priority?: number;
	cap?: number | null;
	fallback?: boolean;
}

export interface SourceRow {
	id: string;
	name: string;
	alias: string | null;
	inPaper: boolean;
	desk: string | null;
	treatment: 'always_feature' | 'list_only' | null;
	muted: boolean;
	kinds: string[];
	tags: string[];
	health: string;
	failing: boolean;
	quiet: boolean;
	changed: boolean;
	later?: { why: 'look' | 'fix' };
	recentTitles: string[];
	url?: string | null;
}

export const essentialsOf = (s: SourceRow): boolean => s.treatment === 'always_feature';

export const KIND_LABELS: Record<string, string> = Object.fromEntries(
	KIND_ROWS.map((row) => [row.kind, row.label])
);

export function sourceFromApi(row: LibrarySource): SourceRow {
	return {
		id: row.id,
		name: row.name,
		alias: row.alias,
		inPaper: row.in_paper,
		desk: row.desk,
		treatment: row.treatment,
		muted: row.muted,
		kinds: row.kinds ?? [],
		tags: row.tags ?? [],
		health: row.health,
		failing: row.failing,
		quiet: row.quiet,
		changed: row.changed,
		recentTitles: []
	};
}
