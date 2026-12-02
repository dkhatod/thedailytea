export interface ArchivePaper {
	id: string;
	name: string;
	accent: string;
	style: string;
}

export interface ArchiveEdition {
	id: string;
	paper_id: string;
	number: number;
	composed_at: string;
	archive_date: string;
	item_count: number;
	headline: string | null;
	source: string | null;
	reading_minutes: number | null;
}

export interface ArchivePage {
	items: ArchiveEdition[];
	next_cursor: string | null;
	total: number;
}

export interface ArchiveMonths {
	total: number;
	months: { month: string; count: number }[];
}
