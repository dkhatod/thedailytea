import { readFileSync } from 'node:fs';
import path from 'node:path';
import type { components } from '../api/generated/client';

type EditionDetailResponse = components['schemas']['EditionDetailResponse'];
type EditionItemEntry = components['schemas']['EditionItemEntry'];

// why: the stored fixture predates generated required fields local_date, owed_pictures and paper_generation, and its items lack required open_at (adapt defaults that to reader), after the intent-composer test removal · docs/data-model.md §5
export type StoredItem = Omit<EditionItemEntry, 'open_at'> & {
	open_at?: 'reader' | 'source';
	page?: string | null;
	part?: number | null;
	display?: Record<string, unknown> | null;
	sketch?: boolean;
};

// why: fixture bytes stay frozen evidence after the intent-composer test removal, so missing generated fields are optional here · docs/data-model.md §5
export type StoredEditionFixture = Omit<
	EditionDetailResponse,
	'items' | 'local_date' | 'owed_pictures' | 'paper_generation'
> & {
	local_date?: string;
	owed_pictures?: number;
	paper_generation?: number;
	items: StoredItem[];
};

export const STORED_EDITION_FIXTURE = JSON.parse(
	readFileSync(
		path.join(process.cwd(), 'src/lib/layout/fixtures/edition-shared-page.json'),
		'utf8'
	)
) as StoredEditionFixture;

// why: adapt reads legacy stored fields through its unknown seam and recomputes localDate from composed_at · docs/data-model.md §5
export function storedEditionResponse(
	fixture: StoredEditionFixture = STORED_EDITION_FIXTURE
): EditionDetailResponse {
	return fixture as unknown as EditionDetailResponse;
}
