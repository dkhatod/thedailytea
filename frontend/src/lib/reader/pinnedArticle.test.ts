/**
 * A curated edition detail carries the pinned version id and no article body
 * (`GET /v1/editions/{id}` omits the payload). Opening its excerpt must load that
 * exact saved version, not the item's newer version, and must let a stale answer
 * lose to the article the reader has since opened.
 *
 * The fixture ids are the ones the local fake API already uses: the town article's
 * older pinned version and its newer latest version. The test goes through the
 * article control and the article overlay, so a blank body or a latest-version
 * substitution is visible at the consuming surface.
 */
import { render } from 'svelte/server';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { PLACED } from '../server/fixtures';
import type { EditionItem, EditionPageData } from '../layout/types';
import { onArticleClick, onKey } from './input';
import ReaderModalArticle from './ReaderModalArticle.svelte';
import { ReaderState } from './state.svelte';

const OLD_VERSION = '11111111-1111-4111-8111-111111111111';
const NEW_VERSION = '22222222-2222-4222-8222-222222222222';
const RIVER_VERSION = '33333333-3333-4333-8333-333333333333';
const ITEM_ID = 'town-article';
const EDITION_ID = '00000000-0000-4000-8000-0000000000e1';
const TITLE = 'Town approves Main Street bike corridor after two-year debate';
const OLD_TEXT = 'Original saved wording.';
const NEW_TEXT = 'Revised saved wording.';
const RIVER_TEXT = 'The river path is open.';
const LEGACY_TEXT = 'A body the edition itself carries.';

function savedVersion(id: string, itemId: string, text: string, title = TITLE) {
	return {
		item_version_id: id,
		item_id: itemId,
		type: 'article',
		title,
		url: null,
		published_at: null,
		payload: { body: [{ kind: 'paragraph', text }] }
	};
}

const VERSIONS = new Map([
	[OLD_VERSION, savedVersion(OLD_VERSION, ITEM_ID, OLD_TEXT)],
	[NEW_VERSION, savedVersion(NEW_VERSION, ITEM_ID, NEW_TEXT)],
	[RIVER_VERSION, savedVersion(RIVER_VERSION, 'river-article', RIVER_TEXT, 'The river path')]
]);
const LATEST = new Map([[ITEM_ID, NEW_VERSION], ['river-article', RIVER_VERSION]]);

function json(body: unknown, status = 200) {
	return new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } });
}

function markDto(id: string, text: string) {
	const end = Math.min(7, text.length);
	return {
		id,
		block_index: 0,
		start_offset: 0,
		end_offset: end,
		quote: text.slice(0, end),
		colour: 'amber',
		note: null
	};
}

interface ApiOptions {
	pinnedStatus?: number;
	oldDelay?: Promise<void>;
	/** Marks are optional; holding them must never hold the article body. */
	marks?: Record<string, unknown[]>;
	marksDelay?: Record<string, Promise<void>>;
	/** A saved row that answers with no usable blocks. */
	emptyBodyFor?: string;
}

/** The version read is scoped to an id; a latest-version read is a different path. */
function api(options: ApiOptions = {}) {
	const calls: string[] = [];
	const fetchSpy = vi.fn(async (input: string | URL | Request, init?: RequestInit) => {
		const url = String(input);
		calls.push(url);
		if (url.startsWith('/api/highlights/') && init?.method === 'POST') {
			return json(markDto('local-mark', OLD_TEXT));
		}
		if (init?.method && init.method !== 'GET') return new Response(null, { status: 204 });
		const exact = url.match(/^\/api\/item-versions\/([^/]+)$/);
		if (exact) {
			const id = decodeURIComponent(exact[1]);
			if (options.oldDelay && id === OLD_VERSION) await options.oldDelay;
			if (id === OLD_VERSION && options.pinnedStatus && options.pinnedStatus !== 200) {
				return json({ code: 'not_found' }, options.pinnedStatus);
			}
			const row = VERSIONS.get(id);
			if (!row) return json({ code: 'not_found' }, 404);
			if (id === options.emptyBodyFor) {
				return json({ ...row, payload: { ...row.payload, body: [] } });
			}
			return json(row);
		}
		const latest = url.match(/^\/api\/items\/([^/]+)\/latest-version$/);
		if (latest) {
			const row = VERSIONS.get(LATEST.get(latest[1]) ?? '');
			return row ? json(row) : json({ code: 'not_found' }, 404);
		}
		if (url.startsWith('/api/highlights/')) {
			const version = url.slice('/api/highlights/'.length);
			if (options.marksDelay?.[version]) await options.marksDelay[version];
			return json({ items: options.marks?.[version] ?? [] });
		}
		return new Response(null, { status: 204 });
	});
	vi.stubGlobal('fetch', fetchSpy);
	return { calls, fetchSpy };
}

/** A curated row: the plan prints its title, and the detail omits its body. */
function curatedItem(over: Partial<EditionItem> = {}): EditionItem {
	return {
		...PLACED.items[0],
		itemId: ITEM_ID,
		itemVersionId: OLD_VERSION,
		title: TITLE,
		body: undefined,
		...over
	};
}

function reader(items: EditionItem[] = [curatedItem()], composerVersion = 'curated/2'): ReaderState {
	return new ReaderState({
		slug: 'x',
		editionId: EDITION_ID,
		edition: { ...PLACED, composerVersion, items }
	} as EditionPageData, null);
}

function overlay(state: ReaderState): string {
	return render(ReaderModalArticle, { props: { reader: state, notebookHref: '/notes' } }).body;
}

function controlFor(id: string) {
	const control = {
		getAttribute: () => id,
		closest: (selector: string) => selector === '[data-article-control]' ? control : null,
		focus: vi.fn()
	};
	return control;
}

function deferred(): { wait: Promise<void>; release: () => void } {
	let release!: () => void;
	const wait = new Promise<void>((resolve) => { release = resolve; });
	return { wait, release };
}

beforeEach(() => {
	vi.stubGlobal('document', { activeElement: null });
});

afterEach(() => {
	vi.unstubAllGlobals();
	vi.useRealTimers();
});

describe('opening a curated excerpt', () => {
	it('opens the pinned saved version, not the item’s newer version', async () => {
		const { calls } = api();
		const state = reader();
		const control = controlFor(ITEM_ID);
		vi.stubGlobal('document', { activeElement: control });
		onArticleClick(state, { target: { closest: () => control } } as unknown as MouseEvent);

		await vi.waitFor(() => expect(overlay(state)).toContain(OLD_TEXT));
		expect(overlay(state)).not.toContain(NEW_TEXT);
		expect(calls).toContain(`/api/item-versions/${OLD_VERSION}`);
		expect(calls).not.toContain(`/api/items/${ITEM_ID}/latest-version`);
	});

	it('holds a calm loading state while the pinned version is read', async () => {
		const slow = deferred();
		api({ oldDelay: slow.wait });
		const state = reader();
		const opening = state.openArticle(curatedItem());

		const waiting = overlay(state);
		expect(waiting).toMatch(/opening the saved article/i);
		expect(waiting).toContain('role="status"');
		expect(waiting).toMatch(/role="dialog"/);
		expect(waiting).toMatch(/aria-modal="true"/);
		expect(waiting).toContain(`aria-label="${TITLE}"`);
		expect(waiting).toContain('Back to the paper');
		expect(waiting).not.toContain('<div class="body');
		slow.release();
		await opening;
		expect(overlay(state)).toContain(OLD_TEXT);
	});

	it('publishes the saved body while optional marks are still pending', async () => {
		const heldMarks = deferred();
		api({
			marks: { [OLD_VERSION]: [markDto('old-mark', OLD_TEXT)] },
			marksDelay: { [OLD_VERSION]: heldMarks.wait }
		});
		const state = reader();
		const opening = state.openArticle(curatedItem());

		await vi.waitFor(() => expect(overlay(state)).toContain(OLD_TEXT));
		expect(overlay(state)).not.toContain('data-mark-id="old-mark"');
		expect(overlay(state)).not.toMatch(/opening the saved article/i);
		expect(state.articleLoad).toBe('ready');
		heldMarks.release();
		await opening;
		expect(overlay(state)).toContain('data-mark-id="old-mark"');
	});

	it('keeps a mark made while the optional marks read is still pending', async () => {
		const heldMarks = deferred();
		api({
			marks: { [OLD_VERSION]: [markDto('old-mark', OLD_TEXT)] },
			marksDelay: { [OLD_VERSION]: heldMarks.wait }
		});
		const state = reader();
		const opening = state.openArticle(curatedItem());
		await vi.waitFor(() => expect(overlay(state)).toContain(OLD_TEXT));

		const created = await state.createMark({
			blockIndex: 0,
			startOffset: 0,
			endOffset: 7,
			quote: OLD_TEXT.slice(0, 7),
			colour: 'amber',
			note: null
		});
		expect(created?.id).toBe('local-mark');
		heldMarks.release();
		await opening;

		const body = overlay(state);
		expect(body).toContain('data-mark-id="local-mark"');
		expect(body).not.toContain('data-mark-id="old-mark"');
	});

	it('leaves an unavailable pinned version unanswered by a newer version', async () => {
		const { calls } = api({ pinnedStatus: 404 });
		const state = reader();
		await state.openArticle(curatedItem());

		const body = overlay(state);
		expect(body).not.toContain(NEW_TEXT);
		expect(body).not.toContain(OLD_TEXT);
		expect(body).toMatch(/saved article.*available/i);
		expect(body).toContain('role="status"');
		expect(body).toMatch(/role="dialog"/);
		expect(body).toMatch(/aria-modal="true"/);
		expect(body).toContain(`aria-label="${TITLE}"`);
		expect(body).toContain('Back to the paper');
		expect(calls).toContain(`/api/item-versions/${OLD_VERSION}`);
	});

	it('shows an unavailable note when the saved version has no usable body', async () => {
		api({ emptyBodyFor: OLD_VERSION });
		const state = reader();
		await state.openArticle(curatedItem());

		const body = overlay(state);
		expect(body).toMatch(/saved article.*available/i);
		expect(body).not.toContain('<div class="body');
		expect(body).not.toContain(NEW_TEXT);
	});

	it('keeps a curated bodyless row with an unbacked version unavailable', async () => {
		const { calls } = api();
		const item = curatedItem({ itemVersionId: 'curated-0' });
		const state = reader([item]);
		await state.openArticle(item);

		expect(overlay(state)).toMatch(/saved article.*available/i);
		expect(calls).toContain('/api/item-versions/curated-0');
		expect(calls).not.toContain(`/api/items/${ITEM_ID}/latest-version`);
	});

	it('does not let a late pinned answer replace the article opened after it', async () => {
		const slow = deferred();
		api({ oldDelay: slow.wait });
		const state = reader([curatedItem(), curatedItem({
			itemId: 'river-article',
			itemVersionId: RIVER_VERSION,
			position: 1,
			title: 'The river path'
		})]);
		const first = state.openArticle(state.edition.items[0]);
		const second = state.openArticle(state.edition.items[1]);
		await second;
		slow.release();
		await first;

		const body = overlay(state);
		expect(body).toContain(RIVER_TEXT);
		expect(body).not.toContain(OLD_TEXT);
		expect(state.openItem?.itemVersionId).toBe(RIVER_VERSION);
	});

	it('clears marks from the previous article before a new one opens', async () => {
		api({ marks: { [OLD_VERSION]: [markDto('old-mark', OLD_TEXT)] } });
		const state = reader([curatedItem(), curatedItem({
			itemId: 'river-article',
			itemVersionId: RIVER_VERSION,
			position: 1,
			title: 'The river path'
		})]);
		await state.openArticle(state.edition.items[0]);
		expect(overlay(state)).toContain('data-mark-id="old-mark"');

		const heldMarks = deferred();
		api({
			marks: { [RIVER_VERSION]: [markDto('river-mark', RIVER_TEXT)] },
			marksDelay: { [RIVER_VERSION]: heldMarks.wait }
		});
		const opening = state.openArticle(state.edition.items[1]);
		expect(state.marks).toEqual([]);
		await vi.waitFor(() => expect(overlay(state)).toContain(RIVER_TEXT));
		expect(overlay(state)).not.toContain('data-mark-id="old-mark"');
		heldMarks.release();
		await opening;
		expect(overlay(state)).toContain('data-mark-id="river-mark"');
	});

	it('does not let late marks from an earlier open repaint the current article', async () => {
		const slowOldMarks = deferred();
		api({
			marks: {
				[OLD_VERSION]: [markDto('old-mark', OLD_TEXT)],
				[RIVER_VERSION]: [markDto('river-mark', RIVER_TEXT)]
			},
			marksDelay: { [OLD_VERSION]: slowOldMarks.wait }
		});
		const state = reader([curatedItem(), curatedItem({
			itemId: 'river-article',
			itemVersionId: RIVER_VERSION,
			position: 1,
			title: 'The river path'
		})]);
		const first = state.openArticle(state.edition.items[0]);
		const second = state.openArticle(state.edition.items[1]);
		await second;
		slowOldMarks.release();
		await first;

		const body = overlay(state);
		expect(body).toContain('data-mark-id="river-mark"');
		expect(body).not.toContain('data-mark-id="old-mark"');
	});

	it('does not let a late pinned answer reopen an article the reader closed', async () => {
		const slow = deferred();
		api({ oldDelay: slow.wait });
		const state = reader();
		const opening = state.openArticle(curatedItem());
		await state.closeArticle();
		slow.release();
		await opening;

		expect(state.openItem).toBeNull();
		expect(overlay(state)).not.toContain(OLD_TEXT);
	});

	it('returns focus to the same article control and leaves the edition where it was', async () => {
		api();
		const state = reader();
		const control = controlFor(ITEM_ID);
		vi.stubGlobal('document', { activeElement: control });
		state.host = { querySelectorAll: () => [control], focus: vi.fn() } as unknown as HTMLDivElement;
		const position = state.pos();
		const camera = { ...state.cam };

		onArticleClick(state, { target: { closest: () => control } } as unknown as MouseEvent);
		await vi.waitFor(() => expect(overlay(state)).toContain(OLD_TEXT));
		await state.closeArticle();

		expect(control.focus).toHaveBeenCalled();
		expect(state.pos()).toEqual(position);
		expect(state.cam).toEqual(camera);
	});

	it('opens an item that already carries its body without a version read', async () => {
		const { calls } = api();
		const state = reader();
		// A legacy edition detail carries the body and the same version id. Its
		// open must stay local even though the id could name a saved version.
		const item = curatedItem({ body: [{ kind: 'paragraph', text: LEGACY_TEXT }] });
		await state.openArticle(item);

		expect(overlay(state)).toContain(LEGACY_TEXT);
		expect(calls).not.toContain(`/api/item-versions/${OLD_VERSION}`);
	});

	it('does not hydrate a bodyless legacy item even when its saved version exists', async () => {
		const { calls } = api();
		const item = curatedItem();
		const state = reader([item], '3');
		await state.openArticle(item);

		// The legacy server omitted this body on purpose; a valid version id is
		// not permission to supply text it chose not to send.
		expect(state.articleLoad).toBe('ready');
		expect(overlay(state)).not.toContain(OLD_TEXT);
		expect(calls).not.toContain(`/api/item-versions/${OLD_VERSION}`);
	});

	it('leaves a bodyless non-curated item without a version id on its ordinary path', async () => {
		const { calls } = api();
		const item = curatedItem({ itemVersionId: undefined });
		const state = reader([item]);
		await state.openArticle(item);

		expect(state.articleLoad).toBe('ready');
		expect(calls).not.toContain(`/api/item-versions/${OLD_VERSION}`);
		expect(calls).not.toContain('/api/highlights/');
	});

	it('leaves the keyboard path to the native article button', () => {
		const state = reader();
		const control = controlFor(ITEM_ID);
		control.closest = (selector: string) => selector === '[data-article-control]' ? control : null;
		const preventDefault = vi.fn();
		onKey(state, {
			key: 'Enter',
			target: { closest: () => control },
			preventDefault,
			defaultPrevented: false
		} as unknown as KeyboardEvent);
		expect(preventDefault).not.toHaveBeenCalled();
	});
});
