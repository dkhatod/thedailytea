/**
 * The paper settings surface's data, as both containers read it (ADR-0043;
 * TASK-DK0104).
 *
 * The page's loader and the dialog's JSON endpoint answer with this shape, so
 * the surface has one input and there is no second way to load a paper.
 */
import type { Layout } from '../paper/layout';
import type { PaperSchedule } from '../paper/schedule';

export interface SourceChoice {
	id: string;
	alias: string;
	name: string;
	tags: string[];
	/** The channels the reader named for this source; a section routes by one. */
	channels: string[];
}

export interface SearchPage<T> {
	items: T[];
	next_cursor: string | null;
}

export interface DraftCoverage {
	total: number;
	routed: number;
	silent: number;
	sections: { key: string; sources: number }[];
}

export interface PaperSettingsData {
	slug: string;
	/** The paper's own name, which the surface prints in its header. */
	paperName: string;
	schedule: PaperSchedule;
	layout: Layout;
	presets: Record<string, Layout>;
	sources: SourceChoice[];
	sourceCursor?: string | null;
	sourceQuery?: string;
	selectedSources?: SourceChoice[];
	tags?: string[];
	tagCursor?: string | null;
	coverage?: DraftCoverage | null;
}
