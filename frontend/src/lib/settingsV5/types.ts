/** The v5 paper settings surface's one input (ADR-0126). */

export type Treatment = 'always_feature' | 'list_only' | null;

export interface LibrarySource {
	id: string;
	name: string;
	alias: string | null;
	in_paper: boolean;
	desk: string | null;
	treatment: Treatment;
	muted: boolean;
	kinds: string[];
	tags: string[];
	health: string;
	failing: boolean;
	quiet: boolean;
	changed: boolean;
}

export interface LibraryCount {
	key: string | null;
	count: number;
}

export interface LibrarySummary {
	total: number;
	in_paper: number;
	changed: number;
	failing: number;
	quiet: number;
	by_desk: LibraryCount[];
	by_kind: LibraryCount[];
}

export interface LibraryPage {
	items: LibrarySource[];
	total: number;
	next_name: string | null;
	next_id: string | null;
	summary: LibrarySummary | null;
}

export interface PaperSource {
	source_id: string;
	paper_id: string;
	alias: string;
	desk: string | null;
	treatment: Treatment;
	muted: boolean;
}

export interface MemoryReport {
	placed: number;
	opened: number;
	editions: number;
}

export interface PaperSettingsData {
	slug: string;
	paperName: string;
	days: number[];
	time: string;
	timezone: string;
	sources: LibrarySource[];
	sectionsConfig: import('../api/generated/client').components['schemas']['SectionsOut'];
	summary: LibrarySummary;
	memory: MemoryReport;
	view: 'paper' | 'library';
	q: string;
	scope: 'paper' | 'all';
	latest: number | null;
	next_name: string | null;
	next_id: string | null;
}

/** One source's unsaved change, keyed by source id. */
export interface SourceChange {
	desk?: string | null;
	treatment?: Treatment;
	muted?: boolean;
	remove?: boolean;
}
