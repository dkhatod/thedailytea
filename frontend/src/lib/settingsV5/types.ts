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
	summary: LibrarySummary;
}

export interface PaperSource {
	source_id: string;
	profile_id: string;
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

export interface QuickAddData {
	catalog: import('../paper/types').StarterSource[];
	plugins: import('../paper/types').PluginOut[];
	providers: import('../paper/types').ProviderStatus[] | null;
	connections: import('../paper/types').Connection[] | null;
}

export interface PaperSettingsData {
	slug: string;
	paperName: string;
	days: number[];
	time: string;
	timezone: string;
	sources: LibrarySource[];
	deskRows: import('./deskChoices').DeskApi[];
	summary: LibrarySummary;
	memory: MemoryReport;
	view: 'paper' | 'library';
	q: string;
	scope: 'paper' | 'all';
	latest: number | null;
	next_name: string | null;
	next_id: string | null;
	quickAdd: QuickAddData;
}

/** One source's unsaved change, keyed by source id. */
export interface SourceChange {
	desk?: string | null;
	treatment?: Treatment;
	muted?: boolean;
	remove?: boolean;
}
