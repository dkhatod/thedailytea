// @ts-nocheck -- a plain .mjs stand-in server, imported by fixture-roundtrip.test.ts only;
// it was never in the tsconfig include, so it stays unchecked as it was before.
/**
 * A stand-in for the edition endpoints, for the Playwright suite only.
 *
 * It answers like `backend/app/api/v1/editions.py` (PR #28): a newest-first,
 * cursor-paginated list, a detail by edition id, 401 without a session
 * cookie and 404 for anything it does not know. One list page holds one
 * edition on purpose, so the loader's paging is exercised.
 *
 * It also answers `GET`/`PUT /v1/profiles/{id}/schedule` (TASK-U0003) from
 * in-memory state. It does not compute slots (the backend tests own that): a
 * `PUT` returns a fixed `next_compose_at`. `SETTINGS_PROFILE` is a second
 * paper the settings test may change, so it cannot disturb the edition tests.
 *
 *   node tests/fake-api.mjs        # listens on FAKE_API_PORT (default 4180)
 */
import http from 'node:http';
import { createHash } from 'node:crypto';
import { gzipSync } from 'node:zlib';
import { readFileSync, realpathSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { FIXTURES } from '../src/lib/server/fixtures.ts';

const PORT = Number(process.env.FAKE_API_PORT ?? 4180);

/**
 * The plugin's **real** config schema, read from the repo.
 *
 * A hand-written copy drifted once already (a different title, a different
 * maximum), so the e2e proved the card rendered *a* schema, not the plugin's.
 * Reading the file makes schema drift a test failure.
 */
const ALL_EVENTS_SCHEMA = JSON.parse(
	readFileSync(
		fileURLToPath(new URL('../../plugins/all_events/config.schema.json', import.meta.url)),
		'utf8'
	)
);
/** The Spotify plugin's real schema, for the same reason: no drift. */
const SPOTIFY_SCHEMA = JSON.parse(
	readFileSync(
		fileURLToPath(new URL('../../plugins/spotify/config.schema.json', import.meta.url)),
		'utf8'
	)
);
export const PROFILE = '00000000-0000-4000-8000-000000000001';
export const SETTINGS_PROFILE = '00000000-0000-4000-8000-000000000002';
/** A paper of its own for the save-path spec (TASK-DK0108). */
export const SAVE_PROFILE = '00000000-0000-4000-8000-000000000003';
/** A paper of its own for the layout editor spec (TASK-DK0098, DK0108). */
export const LAYOUT_PROFILE = '00000000-0000-4000-8000-000000000004';
/** A paper of its own for the tag spec (TASK-DK0102). */
export const TAGS_PROFILE = '00000000-0000-4000-8000-000000000005';
/** A paper of its own for the outline spec (TASK-DK0104). */
export const OUTLINE_PROFILE = '00000000-0000-4000-8000-000000000006';
/** A paper of its own for the page-settings spec (TASK-DK0121). */
export const PAGE_PROFILE = '00000000-0000-4000-8000-000000000007';
/** The v5 settings spec's paper: the only one the v5 fixture writes (ADR-0126). */
export const V5_PROFILE = '00000000-0000-4000-8000-00000000000b';
/** Papers of their own for the two other specs that WRITE a layout: parallel
 *  files cannot reset one another's paper mid-test (TASK-DK0098). */
export const WORKSPACE_PROFILE = '00000000-0000-4000-8000-000000000009';
export const PREVIEW_PROFILE = '00000000-0000-4000-8000-00000000000a';
/** A paper saved before ADR-0046: it still carries `feed.types`, which the
 *  validator refuses and the preview must not send. */
export const LEGACY_PROFILE = '00000000-0000-4000-8000-000000000008';

// Separate mutable settings for enhanced and native form submissions.
/** Sources the setup card created in this fake: the e2e asserts the create. */
const createdSources = [];

const sourceSettings = Object.fromEntries(
	[
		'30000000-0000-4000-8000-000000000001',
		'30000000-0000-4000-8000-000000000002',
		'30000000-0000-4000-8000-000000000003'
	].map((id, index) => [id, {
		id,
		name: ['Settings test source', 'Second test source', 'Tag test source'][index],
		plugin_id: 'test.feed',
		tags: ['test'],
		channels: [],
		health: 'ok',
		config_schema: {
			type: 'object',
			title: 'Feed settings',
			additionalProperties: false,
			required: ['url'],
			properties: {
				url: { type: 'string', format: 'uri', title: 'Feed URL', readOnly: true },
				full_text: { type: 'boolean', title: 'Full article text', default: true },
				include_images: { type: 'boolean', title: 'Include images', default: true },
				display_label: { type: 'string', title: 'Display label' },
				max_items: { type: 'integer', title: 'Max items', default: 20, minimum: 1, maximum: 500 },
				refresh: { type: 'string', title: 'Refresh', default: 'auto', enum: ['auto', 'hourly', 'daily'] },
				api_key: { type: 'string', title: 'API key', secret: true, writeOnly: true },
				filters: { type: 'object', title: 'Filters' }
			}
		},
		config: { url: 'https://example.com/feed.xml', include_images: false },
		secrets: { api_key: { set: true } }
	}])
);

const defaultSchedule = () => ({
	days: [1, 2, 3, 4, 5],
	time: '07:00',
	timezone: 'America/New_York',
	next_compose_at: '2026-10-13T11:00:00Z'
});

const schedules = {
	[PROFILE]: {
		days: [1, 2, 3, 4, 5],
		time: '07:00',
		timezone: 'America/New_York',
		next_compose_at: '2026-10-13T11:00:00Z'
	},
	[SETTINGS_PROFILE]: {
		days: [1, 2, 3, 4, 5],
		time: '07:00',
		timezone: 'America/New_York',
		next_compose_at: '2026-10-13T11:00:00Z'
	},
	// A paper of its own for the save-path spec, so no other file's reset can
	// land in the middle of a save (TASK-DK0108).
	[SAVE_PROFILE]: {
		days: [1, 2, 3, 4, 5],
		time: '07:00',
		timezone: 'America/New_York',
		next_compose_at: '2026-10-13T11:00:00Z'
	},
	[LAYOUT_PROFILE]: {
		days: [1, 2, 3, 4, 5],
		time: '07:00',
		timezone: 'America/New_York',
		next_compose_at: '2026-10-13T11:00:00Z'
	},
	[TAGS_PROFILE]: {
		days: [1, 2, 3, 4, 5],
		time: '07:00',
		timezone: 'America/New_York',
		next_compose_at: '2026-10-13T11:00:00Z'
	},
	[WORKSPACE_PROFILE]: {
		days: [1, 2, 3, 4, 5],
		time: '07:00',
		timezone: 'America/New_York',
		next_compose_at: '2026-10-13T11:00:00Z'
	},
	[PREVIEW_PROFILE]: {
		days: [1, 2, 3, 4, 5],
		time: '07:00',
		timezone: 'America/New_York',
		next_compose_at: '2026-10-13T11:00:00Z'
	},
	[PAGE_PROFILE]: {
		days: [1, 2, 3, 4, 5],
		time: '07:00',
		timezone: 'America/New_York',
		next_compose_at: '2026-10-13T11:00:00Z'
	},
	[LEGACY_PROFILE]: {
		days: [1, 2, 3, 4, 5],
		time: '07:00',
		timezone: 'America/New_York',
		next_compose_at: '2026-10-13T11:00:00Z'
	},
	[OUTLINE_PROFILE]: {
		days: [1, 2, 3, 4, 5],
		time: '07:00',
		timezone: 'America/New_York',
		next_compose_at: '2026-10-13T11:00:00Z'
	},
	[V5_PROFILE]: {
		days: [1, 2, 3, 4, 5],
		time: '07:00',
		timezone: 'America/New_York',
		next_compose_at: '2026-10-13T11:00:00Z'
	}
};
// What a PUT answers with: Saturday 2026-10-17 09:30 in New York.
const NEXT_AFTER_PUT = '2026-10-17T13:30:00Z';

// The onboarding first-paper flow: a starter catalog, one job to create, and
// jobs to poll. Job 1 stays `running` for two polls before it succeeds, so the
// preparing scene's pour is on screen; job 2 succeeds at once; job 3 fails.
const ONBOARDING_CATALOG = [
	{ alias: 'the-verge', name: 'The Verge', genre: 'technology', feed_url: 'https://www.theverge.com/rss/index.xml' },
	{ alias: 'wired', name: 'Wired', genre: 'technology', feed_url: 'https://www.wired.com/feed/rss' },
	{ alias: 'nautil-us', name: 'Nautilus', genre: 'science', feed_url: 'https://nautil.us/rss' },
	{ alias: 'stratechery', name: 'Stratechery', genre: 'business', feed_url: 'https://stratechery.com/feed/' },
	{ alias: 'hacker-news', name: 'Hacker News', genre: 'technology', feed_url: 'https://hnrss.org/frontpage' },
	{ alias: 'ft-technology', name: 'FT Technology', genre: 'business', feed_url: 'https://www.ft.com/rss/technology' }
];
const ONBOARDING_JOB = 7;
/** Job ids for the paper controls' Generate button (never 1, 2 or 3). */
let generatedJobId = 500;
/**
 * How long a job stays `running` after its first poll. Time, not a poll count:
 * the server load and the client's first poll can consume a count in one frame,
 * so a counting job flipped to `succeeded` before a spec could look at the
 * preparing scene. The first poll of a job starts its clock.
 */
const RUNNING_MS = 1500;
const onboardingJobStarted = new Map();
/** Track a job's age per session, so one spec's reset cannot stall another's. */
function onboardingJobStatus(id, session) {
	if (id === 2) return { status: 'succeeded', error: null };
	if (id === 3) return { status: 'failed', error: 'the worker stopped' };
	const key = `${session ?? ''}:${id}`;
	const started = onboardingJobStarted.get(key) ?? Date.now();
	onboardingJobStarted.set(key, started);
	if (Date.now() - started < RUNNING_MS) return { status: 'running', error: null };
	return { status: 'succeeded', error: null };
}

/**
 * The notebook (ADR-0025), in memory.
 *
 * The SvelteKit server load reads this store and the browser's proxy writes to it,
 * so a kept passage is visible to both without the tests mocking anything: the
 * journey exercises the real proxies on the way through.
 */
const defaultNotebookPreferences = { theme: 'light', accent: 'default', font: 'serif', size: 19, width: 'focused', density: 'comfortable', source_mode: false };

const MARK_QUOTES = { 'mark-1': 'The Town Council voted 5–2' };
const ARTICLE_TITLE = 'Town approves Main Street bike corridor after two-year debate';
const OLD_VERSION = '11111111-1111-4111-8111-111111111111';
const NEW_VERSION = '22222222-2222-4222-8222-222222222222';
const RIVER_VERSION = '33333333-3333-4333-8333-333333333333';
const FOREST_VERSION = '44444444-4444-4444-8444-444444444444';
const WETLAND_VERSION = '55555555-5555-4555-8555-555555555555';
const latestVersions = new Map([['town-article', NEW_VERSION], ['river-article', RIVER_VERSION], ['forest-article', FOREST_VERSION], ['wetland-article', WETLAND_VERSION]]);
const savedVersion = (id, body) => ({ item_version_id: id, item_id: 'town-article', type: 'article', title: ARTICLE_TITLE, url: null, published_at: null, payload: { body } });
const savedVersions = new Map([
	[OLD_VERSION, savedVersion(OLD_VERSION, [
		{ kind: 'paragraph', text: 'The Town Council voted 5–2. Original saved wording.' },
		{ kind: 'list', ordered: false, items: ['First step', 'Second step'] },
		{ kind: 'image', url: 'https://example.invalid/photo.jpg', alt: 'Saved photograph' },
		{ kind: 'paragraph', text: 'The third text block keeps its index.' },
		{ kind: 'code', text: 'first line\nsecond line' }
	])],
	[NEW_VERSION, savedVersion(NEW_VERSION, [{ kind: 'paragraph', text: 'Revised saved wording.' }])],
	[RIVER_VERSION, { ...savedVersion(RIVER_VERSION, [{ kind: 'paragraph', text: 'The river path is open.' }]), item_id: 'river-article', title: 'The river path' }],
	[FOREST_VERSION, { ...savedVersion(FOREST_VERSION, [{ kind: 'paragraph', text: 'Forest ecosystem recovery takes time.' }]), item_id: 'forest-article', title: 'Forest recovery' }],
	[WETLAND_VERSION, { ...savedVersion(WETLAND_VERSION, [{ kind: 'paragraph', text: 'Wetland ecosystem recovery supports wildlife.' }]), item_id: 'wetland-article', title: 'Wetland recovery' }]
]);
// The saved pool exists independently of edition placements and note relationships.
const catalog = [
	['forest-article', 'Woodland Journal', '2026-10-20T10:00:00Z'],
	['wetland-article', 'Water Review', '2026-10-19T10:00:00Z'],
	['town-article', 'Town Gazette', '2026-10-18T10:00:00Z'],
	['river-article', 'River Dispatch', '2026-10-17T10:00:00Z']
];
for (let n = 0; n < 22; n++) {
	const id = `archive-${n}`;
	const version = `archive-version-${n}`;
	latestVersions.set(id, version);
	savedVersions.set(version, { ...savedVersion(version, [{ kind: 'paragraph', text: `Archive reading ${n}.` }]), item_id: id, title: `Archive reading ${n}` });
	catalog.push([id, 'Archive Press', '2026-01-01T10:00:00Z']);
}
const initialAnnotation = { id: 'mark-1', item_version_id: OLD_VERSION, block_index: 0, start_offset: 0, end_offset: MARK_QUOTES['mark-1'].length, quote: MARK_QUOTES['mark-1'], colour: 'amber', note: 'A saved comment.' };
function emptyNotebook() {
	return {
		preferences: new Map(),
		weatherPreferences: new Map(),
		appearancePreferences: new Map(),
		preferenceStatus: 200,
		notes: new Map(),
		keptMarks: new Map(),
		keptSources: new Map(),
		/** Set-aside judgments, by note id: the account's third judgment on a passage. */
		asideMarks: new Map(),
		noteSeq: 0,
		annotations: new Map([[initialAnnotation.id, { ...initialAnnotation }]]),
		annotationSeq: 0
	};
}

const notebooks = new Map();

/** The session token a spec file sets; the second account is the same token with `-b`. */
const sessionOf = (req) => (/tdt_session=([^;\s]+)/.exec(req.headers.cookie ?? '') ?? [])[1] ?? null;

/**
 * Notebook state belongs to a spec file, not to the process. Playwright runs files
 * in parallel, and every file resets the store before its first case, so a single
 * shared store lets one file wipe another's fixtures mid-test. The store key is the
 * session token; both accounts of one file (`-b`, and the bare `y` the appearance
 * cases use) read the same store, exactly as one global store used to.
 */
const storeKeyOf = (token) => (!token ? 'x' : token === 'y' ? 'x' : token.replace(/-(?:b|again)$/, ''));

function notebookFor(req) {
	const key = storeKeyOf(sessionOf(req));
	if (!notebooks.has(key)) notebooks.set(key, emptyNotebook());
	return notebooks.get(key);
}

const keptFor = (map, id) => map.get(id) ?? new Set();

async function readJson(req) {
	let raw = '';
	for await (const chunk of req) raw += chunk;
	try {
		return JSON.parse(raw);
	} catch {
		return null;
	}
}

const reason = (alias) => [
	{ kind: 'included', code: 'matched_feed', params: { alias } },
	{ kind: 'included', code: 'rank_newest', params: {} }
];

const layout = {
	schema: 1,
	name: 'Front page',
	sections: [
		{ key: 'front', title: 'Front Page', span: 12, style: 'lead' },
		{ key: 'more', title: 'Also today', span: 12, style: 'list' }
	]
};
const sources = {
	'long-margin': { name: 'The Long Margin', priority: 3, fresh: true },
	'new-river': { name: 'New River Dispatch', priority: 3, fresh: true }
};

/**
 * The keys schema 3 no longer reads, reported the way the validator reports them
 * (`docs/adr/0046-tags-replace-item-kinds.md`). `feed.types` is the only one a
 * paper can still carry: it was in every preset before the filter was dropped.
 */
function deadKeys(layout) {
	const out = [];
	(layout.sections ?? []).forEach((section, index) => {
		if (section && typeof section === 'object') {
			if ('types' in section) out.push({ field: `sections[${index}].types`, code: 'unknown_key' });
			if (section.feed && 'types' in section.feed) {
				out.push({ field: `sections[${index}].feed.types`, code: 'unknown_key' });
			}
			(section.blocks ?? []).forEach((block, at) => {
				if (block?.selection && 'types' in block.selection) {
					out.push({ field: `sections[${index}].blocks[${at}].selection.types`, code: 'unknown_key' });
				}
			});
		}
	});
	return out;
}

/**
 * Paper layouts (ADR-0038; TASK-DK0098). The page saves through the SvelteKit
 * action, which merges the form into the stored layout and PUTs it. This double
 * stores what is saved and refuses a section titled "taken" so a test can see
 * the field sentence the API's `{field, code}` list produces. It does not
 * re-implement the rules: `backend/tests/test_layout_service.py` owns those.
 */
const paperLayout = () => ({
	schema: 3,
	name: 'Front page',
	// A preset paper fills its pages (ADR-0047): a section past its allowance
	// continues at the back instead of being cut.
	overflow: 'continue',
	sections: [
		{
			key: 'front',
			title: 'Front Page',
			pages: 1,
			// No `types`: ADR-0046 dropped the item-kind filter, and the validator
			// refuses the key. The legacy paper below keeps it on purpose.
			feed: {},
			window: '7d',
			rank: 'newest_first',
			cap: 20,
			empty: 'Nothing new since your last edition.',
			blocks: [
				{ key: 'lead', style: 'lead', max: 1 },
				{ key: 'rail', style: 'brief', max: 4 }
			]
		},
		{
			key: 'latest',
			title: 'Latest',
			feed: {},
			window: '7d',
			rank: 'newest_first',
			cap: 20,
			empty: 'Nothing else in this window.',
			// One block names a source, so a source card has somewhere to point
			// at (TASK-DK0094: the look shortcut).
			blocks: [
				// The source card's look shortcut needs a block that names a source
				// this fake can also open a settings card for (TASK-DK0094).
				{ key: 'picks', selection: { aliases: ['Settings test source'] }, max: 4 }
			]
		}
	]
});
/**
 * A paper saved before ADR-0046 dropped the item-kind filter: the stored layout
 * still carries `feed.types` and a block's `selection.types`. The real validator
 * refuses that key and the composer ignores it, so this shape is what proves the
 * preview strips it instead of answering 422.
 */
const legacyLayout = () => {
	const layout = paperLayout();
	layout.sections[0].feed = { ...layout.sections[0].feed, types: ['article'] };
	layout.sections[1].blocks[0].selection = {
		...layout.sections[1].blocks[0].selection,
		types: ['article']
	};
	return layout;
};
const presets = { front_page: paperLayout() };
const paperLayouts = {
	[PROFILE]: paperLayout(),
	[SETTINGS_PROFILE]: paperLayout(),
	[SAVE_PROFILE]: paperLayout(),
	[LAYOUT_PROFILE]: paperLayout(),
	[TAGS_PROFILE]: paperLayout(),
	[OUTLINE_PROFILE]: paperLayout(),
	[PAGE_PROFILE]: paperLayout(),
	[WORKSPACE_PROFILE]: paperLayout(),
	[PREVIEW_PROFILE]: paperLayout(),
	[LEGACY_PROFILE]: legacyLayout()
};
/**
 * The v5 settings fixture (ADR-0126). One paper, in memory: a treatment or
 * desk write changes this paper's row only, and Forget changes this reader's
 * opens on this paper only. Only this id resolves; every other paper is a 404,
 * as it is in the API. `__layout-reset` restores the whole fixture.
 */
const V5_ROOMS = ['less', 'usual', 'more'];
const v5Desks = () => [
	{ desk_id: 'news', name: 'News', room: 'usual', hidden: false, position: null, parent: null, default_hidden: false, stated: false },
	{ desk_id: 'science', name: 'Science', room: 'usual', hidden: false, position: null, parent: 'news', default_hidden: false, stated: false }
];
const v5Paper = () => ({
	memory: { placed: 41, opened: 6, editions: 14 },
	desks: v5Desks(),
	sources: [
		{
			id: '30000000-0000-4000-8000-000000000001',
			name: 'The Long Margin', alias: 'long-margin', in_paper: true,
			desk: 'news', treatment: null, muted: false,
			kinds: ['article'], tags: ['local'], health: 'ok',
			failing: false, quiet: false, changed: false
		},
		{
			id: '30000000-0000-4000-8000-000000000002',
			name: 'New River Dispatch', alias: 'new-river', in_paper: true,
			desk: null, treatment: null, muted: false,
			kinds: ['article'], tags: [], health: 'ok',
			failing: false, quiet: true, changed: false
		},
		{
			id: '30000000-0000-4000-8000-000000000003',
			name: 'Harbour Watch', alias: 'harbour-watch', in_paper: false,
			desk: null, treatment: null, muted: false,
			kinds: ['article'], tags: [], health: 'ok',
			failing: false, quiet: false, changed: false
		}
	]
});
const v5Papers = { [V5_PROFILE]: v5Paper() };

function v5LibraryPage(paper, url) {
	const all = url.searchParams.get('all_sources') === 'true';
	const q = (url.searchParams.get('q') ?? '').toLowerCase();
	const inScope = paper.sources.filter((source) => all || source.in_paper);
	const matched = inScope.filter((source) => !q || [source.name, source.alias, ...source.kinds, ...source.tags]
		.some((value) => (value ?? '').toLowerCase().includes(q)));
	const count = (key) => matched.filter((source) => key(source)).length;
	return {
		items: matched.slice(0, 100).map((source) => ({ ...source, kinds: [...source.kinds], tags: [...source.tags] })),
		total: matched.length,
		next_name: null,
		next_id: null,
		summary: {
			total: matched.length,
			in_paper: count((source) => source.in_paper),
			changed: count((source) => source.changed),
			failing: count((source) => source.failing),
			quiet: count((source) => source.quiet),
			by_desk: [...new Set(matched.map((source) => source.desk).filter(Boolean))]
				.map((key) => ({ key, count: count((source) => source.desk === key) })),
			by_kind: [...new Set(matched.flatMap((source) => source.kinds))]
				.map((key) => ({ key, count: count((source) => source.kinds.includes(key)) }))
		}
	};
}

const paperSources = {
	[SETTINGS_PROFILE]: [
		{ id: '50000000-0000-4000-8000-000000000001', alias: 'long-margin', name: 'The Long Margin', tags: [], channels: [] },
		{ id: '50000000-0000-4000-8000-000000000002', alias: 'new-river', name: 'New River Dispatch', tags: [], channels: [] }
	],
	[SAVE_PROFILE]: [
		{ id: '50000000-0000-4000-8000-000000000001', alias: 'long-margin', name: 'The Long Margin', tags: [], channels: [] },
		{ id: '50000000-0000-4000-8000-000000000002', alias: 'new-river', name: 'New River Dispatch', tags: [], channels: [] }
	],
	// One source carries a channel, so a section's tag can reach it and the
	// settings surface can prove its grouping (TASK-DK0107).
	[LAYOUT_PROFILE]: [
		{ id: '50000000-0000-4000-8000-000000000001', alias: 'long-margin', name: 'The Long Margin', tags: ['substack'], channels: [] },
		{ id: '50000000-0000-4000-8000-000000000002', alias: 'new-river', name: 'New River Dispatch', tags: [], channels: [] }
	]
};


/**
 * A deterministic stand-in for the composer's preview (TASK-DK0103, DK0104).
 *
 * The real endpoint composes the draft through the solver; this one places the
 * draft's own blocks on a page so the drawn preview has frozen placements to
 * render. It is a double, so it does not try to be clever: a block's look and
 * width decide its span and height, which is enough to prove that a control
 * changes the drawing. The solver's arithmetic is proved in the backend tests.
 */
const PREVIEW_COLUMNS = 12;
const PREVIEW_ROWS = 37;
const PREVIEW_ROW_PX = 26;

function previewEdition(draft, mode = 'today') {
	const letters = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ';
	const items = [];
	// One section's blocks, packed into pages from `pageOffset`. Pulled out so
	// the sketch can draw the same section again on the next sheet: the real
	// composer copies the pool to fill an allowance, and the double mimics that
	// by repeating the section until the allowance is spent.
	const draw = (section, letter, pageOffset) => {
		const drawn = [];
		let page = 1 + pageOffset;
		let row = 0;
		for (const block of section.blocks ?? []) {
			const look = block.look ?? 'auto';
			const width = block.width ?? 'auto';
			const span =
				width === 'half' || look === 'tile' || look === 'row' ? 6 : width === 'third' ? 4 : 12;
			const high =
				look === 'line' ? 2 : look === 'tile' ? 8 : look === 'agenda' ? 6 : block.style === 'lead' ? 8 : 3;
			const count = Math.max(1, Math.min(block.max ?? 1, 3));
			let col = 0;
			for (let at = 0; at < count; at += 1) {
				if (col + span > PREVIEW_COLUMNS) {
					col = 0;
					row += high;
				}
				if (row + high > PREVIEW_ROWS) {
					page += 1;
					row = 0;
					col = 0;
				}
				drawn.push({
					section_key: section.key,
					// Renumbered after every sheet is drawn: a sketch repeats a
					// section, so a per-sheet index would collide.
					position: 0,
					title: `${section.title}: ${block.key} ${at + 1}`,
					url: `https://example.com/${section.key}/${block.key}/${at + 1}?sketch=${pageOffset}`,
					type: 'article',
					// A sketch sends no prose: the pane draws placeholders in the
					// rows the composer measured (ADR-0047 §4).
					body:
						mode === 'sketch'
							? []
							: [{ kind: 'paragraph', text: 'A paragraph of the composed draft.' }],
					sketch: mode === 'sketch',
					reasons: [{ kind: 'source', code: 'section', params: { alias: 'long-margin' } }],
					display: { look },
					page: `${letter}${page}`,
					row,
					col,
					col_span: span,
					row_span: high,
					lines: high,
					block_key: block.key,
					role: block.style ?? 'story',
					part: 1,
					parts: 1
				});
				col += span;
				if (col >= PREVIEW_COLUMNS) {
					col = 0;
					row += high;
				}
			}
			if (col > 0) row += high;
		}
		return drawn;
	};

	draft.sections.forEach((section, sectionIndex) => {
		const letter = letters[sectionIndex] ?? 'Z';
		// The form sends numbers as strings, as the real API's model coerces them.
		const allowance = Math.min(Number(section.pages) || 1, 20);
		const sheets = mode === 'sketch' ? allowance : 1;
		for (let sheet = 0; sheet < sheets; sheet += 1) {
			items.push(...draw(section, letter, sheet));
		}
	});
	items.forEach((one, at) => (one.position = at));
	// The fill reading (`docs/paper-flow-design.md` §5). The double cannot
	// compose, so it counts what it drew: pages a section starts a unit on, and
	// the items it placed. `fullest` answers with one more item per section, which
	// is how a test sees that the two tabs ask two different questions.
	const fill = draft.sections.map((section) => {
		const own = items.filter((one) => one.section_key === section.key);
		const pages = new Set();
		for (const one of own) {
			if (!one.row || one.row === 0) pages.add(one.page);
		}
		const placed = own.length;
		return {
			section_key: section.key,
			title: section.title ?? section.key,
			pages_allowance: Number(section.pages) || null,
			pages_used: pages.size,
			items_placed: placed,
			items_available: placed + (mode === 'fullest' ? 1 : 0),
			quiet: placed === 0
		};
	});
	return {
		id: '',
		profile_id: PROFILE,
		number: 0,
		composed_at: '2026-11-01T11:00:00+00:00',
		status: 'preview',
		mode,
		fill,
		frozen_layout: draft,
		frozen_sources: sources,
		cut_window_count: 0,
		cut_seen_count: 0,
		items,
		page_count: new Set(items.map((one) => one.page)).size || 1,
		geometry: {
			columns: PREVIEW_COLUMNS,
			gutter_px: 12,
			content_width_px: 674,
			content_height_px: PREVIEW_ROWS * PREVIEW_ROW_PX
		},
		type_spec: { size_px: 17, leading_px: PREVIEW_ROW_PX },
		composer_version: 'e2e',
		ms: 120
	};
}

const DETAILS = {
	'10000000-0000-4000-8000-000000000002': {
		id: '10000000-0000-4000-8000-000000000002',
		profile_id: PROFILE,
		number: 2,
		composed_at: '2026-10-13T10:02:00+00:00',
		status: 'ready',
		frozen_layout: layout,
		quiet_sections: [{ section_key: 'latest', title: 'Latest', empty: 'Nothing else in this window.' }],
		// The same section as the printed line the composer charged (ADR-0047):
		// below the Front Page's blocks, in one row of its own.
		notes: [
			{ section_key: 'latest', title: 'Latest', text: 'Nothing else in this window.', page: 'A1', row: 14 }
		],
		frozen_sources: sources,
		cut_window_count: 0,
		cut_seen_count: 0,
		items: [
			{
				section_key: 'front',
				position: 0,
				type: 'article',
				title: 'Second edition lead story',
				url: 'https://example.com/second',
				published_at: '2026-10-13T09:30:00+00:00',
				source: 'New River Dispatch',
				summary: 'A one-line deck for the lead.',
				author: 'Jordan Pike',
				image: { url: 'https://example.com/lead.jpg', alt: 'The lead photograph' },
				body: [
					{ kind: 'paragraph', text: 'The opening paragraph of the lead story.' },
					{ kind: 'image', url: 'https://example.com/lead.jpg', alt: 'The lead photograph' },
					{ kind: 'heading', level: 2, text: 'What happens next' },
					{ kind: 'list', ordered: false, items: ['First step', 'Second step'] },
					{ kind: 'quote', text: 'A line worth quoting.' },
					{ kind: 'code', text: 'run --now' },
					{ kind: 'video', url: 'https://example.com/ignored' }
				],
				reasons: reason('new-river')
			},
			{
				section_key: 'more',
				position: 0,
				title: 'Second edition side story',
				url: 'https://example.com/side',
				reasons: reason('long-margin')
			}
		]
	},
	'10000000-0000-4000-8000-000000000001': {
		id: '10000000-0000-4000-8000-000000000001',
		profile_id: PROFILE,
		number: 1,
		composed_at: '2026-10-12T10:02:00+00:00',
		status: 'partial',
		frozen_layout: layout,
		frozen_sources: sources,
		cut_window_count: 0,
		cut_seen_count: 0,
		items: [
			{
				section_key: 'front',
				position: 0,
				title: 'First edition lead story',
				url: 'https://example.com/first',
				reasons: reason('long-margin')
			}
		]
	}
};

const summary = (d) => ({
	id: d.id,
	number: d.number,
	composed_at: d.composed_at,
	status: d.status,
	item_count: d.items.length,
	cut_window_count: 0,
	cut_seen_count: 0,
	cut_count: 0
});

/**
 * The curated edition (`edition.curated.e2e.ts`, ADR-0089 §6, §7).
 *
 * `src/lib/curated/fixtures/lead.json` is the curated engine's own page plan for the
 * mockup's `reading` day (written by `flow.book.compose`, not by hand). This stand-in
 * serves it unchanged, and derives the edition's items from the plan's own title
 * primitives, so a title on the drawn page names an item the reader can open. Nothing
 * here edits the plan.
 */
const CURATED_ID = '10000000-0000-4000-8000-000000000003';
const CURATED_PLAN = JSON.parse(
	readFileSync(new URL('../src/lib/curated/fixtures/lead.json', import.meta.url), 'utf8')
);

/**
 * One picture of one of the reader's own items (ADR-0090 §4).
 *
 * A white 1x1 PNG at any width: the suite pins the request the reader makes and the box the page
 * drew, not the resized bytes, and a picture that fails to load would be replaced by its alt box
 * before the eager/lazy assertion could look at it.
 */
const PIXEL = Buffer.from(
	'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR42mP4//8/AAX+Av4zEpUUAAAAAElFTkSuQmCC',
	'base64'
);

/** One item per item the plan prints, in document order, named by the plan's item id. */
function curatedItems(plan) {
	const named = plan.pages.flatMap((page) =>
		page.primitives.filter((primitive) => primitive.item_id && primitive.lines?.length)
	);
	const seen = new Set();
	return named
		.filter((primitive) => {
			if (seen.has(primitive.item_id)) return false;
			seen.add(primitive.item_id);
			return true;
		})
		.map((title, index) => ({
			section_key: '',
			position: index,
			type: 'article',
			item_id: title.item_id,
			item_version_id: `curated-${index}`,
			title: (title.lines ?? []).map((line) => line.text).join(' '),
			url: `https://example.com/curated/${index}`,
			published_at: '2026-11-13T07:00:00+00:00',
			source: 'New River Dispatch',
			author: 'Ana Ruiz',
			body: [{ kind: 'paragraph', text: 'The harbour board met on Tuesday and voted.' }],
			reasons: [{ kind: 'limit', code: 'printed', params: { section: 'read' } }]
		}));
}

DETAILS[CURATED_ID] = {
	...DETAILS['10000000-0000-4000-8000-000000000002'],
	id: CURATED_ID,
	number: 3,
	// The claim the loader reads: `curated/<schema>` is written only with a stored plan.
	composer_version: 'curated/1',
	items: curatedItems(CURATED_PLAN),
	page_count: CURATED_PLAN.pages.length,
	plan_index_rows: null
};

/**
 * A session-scoped fixture for the pinned-article browser proof (DK0477).
 *
 * The ordinary curated detail carries a body, so a reader can show the harbour text without ever
 * asking for a saved version. This session serves the same edition with that body removed and the
 * item bound to the notebook's older town version. Nothing is mutated: the default `e2e` and
 * legacy sessions keep the rows they have always had. The spec supplies the 404 case itself.
 */
const PINNED_SESSION = 'e2e-pinned';
const PINNED_ITEM = DETAILS[CURATED_ID].items[0];

function pinnedCuratedDetail() {
	const detail = DETAILS[CURATED_ID];
	return {
		...detail,
		items: detail.items.map((item) => item.item_id === PINNED_ITEM.item_id
			? { ...item, body: undefined, item_version_id: OLD_VERSION, title: PINNED_ITEM.title }
			: item)
	};
}

const PAGES = {
	'': {
		items: [summary(DETAILS[CURATED_ID]), summary(DETAILS['10000000-0000-4000-8000-000000000002'])],
		next_cursor: 'page2'
	},
	page2: { items: [summary(DETAILS['10000000-0000-4000-8000-000000000001'])], next_cursor: null }
};

/**
 * The reader's hand-built edition fixtures (`src/lib/server/fixtures.ts`), served by slug.
 *
 * The app's own loader no longer has a fixture path; the stand-in API answers for these
 * editions like any other paper, one edition each under its own slug. The conversion restates
 * `src/lib/layout/adapt.ts` in reverse so the production loader maps them back unchanged.
 */
function fixtureContract(contract) {
	const snake = (name) => name.replace(/[A-Z]/g, (letter) => `_${letter.toLowerCase()}`);
	const brief = contract.brief ?? {};
	return {
		masthead_rows: contract.mastheadRows,
		section_band_rows: contract.sectionBandRows,
		shared_label_rows: contract.sharedLabelRows,
		panel_header_rows: contract.panelHeaderRows,
		panel_footer_rows: contract.panelFooterRows,
		entry_max: contract.entryMax,
		type_px: contract.typePx,
		type_ladder: contract.typeLadder,
		text_columns_min_span: contract.textColumnsMinSpan,
		plate_aspect: contract.plateAspect,
		brief: {
			headline_lines: brief.headlineLines,
			body_lines: brief.bodyLines,
			source_rows: brief.sourceRows
		},
		...(contract.figure ? { figure: Object.fromEntries(Object.entries(contract.figure).map(([k, v]) => [snake(k), v])) } : {})
	};
}

function fixtureFacets(facets) {
	if (!facets) return null;
	return {
		title: facets.title,
		subtitle: facets.subtitle,
		art: facets.art ?? null,
		when: facets.when,
		when_kind: facets.whenKind ?? facets.when_kind,
		duration_s: facets.durationS ?? facets.duration_s,
		place: facets.place,
		badge: facets.badge,
		summary: facets.summary
	};
}

function fixtureItem(item) {
	const placed = item.placement;
	return {
		section_key: item.sectionKey,
		position: item.position,
		type: item.type,
		title: item.title,
		url: item.url,
		open_at: item.openAt,
		published_at: item.publishedAt ?? null,
		source: item.source ?? null,
		summary: item.summary ?? null,
		author: item.byline ?? null,
		body: item.body ?? null,
		image: item.image ?? null,
		facets: fixtureFacets(item.facets),
		display: item.display ?? null,
		item_version_id: item.itemVersionId ?? null,
		item_id: item.itemId ?? null,
		sketch: item.sketch === true ? true : undefined,
		reasons: item.reasons ?? [],
		...(placed
			? {
					page: placed.page,
					row: placed.row,
					col: placed.col,
					col_span: placed.colSpan,
					row_span: placed.rowSpan,
					lines: placed.lines,
					block_key: placed.blockKey,
					role: placed.role,
					part: placed.part,
					parts: placed.parts,
					block_start: placed.blockStart,
					block_end: placed.blockEnd,
					continues_on_page: placed.continuesOnPage ?? null,
					continued_from_page: placed.continuedFromPage ?? null
				}
			: {})
	};
}

export function fixtureDetail(slug, edition) {
	const geometry = edition.geometry;
	return {
		id: `fixture-${slug}`,
		profile_id: slug,
		number: edition.number,
		composed_at: edition.composedAt ?? `${edition.localDate}T10:00:00Z`,
		status: edition.status,
		frozen_layout: edition.layout,
		frozen_sources: {},
		cut_window_count: 0,
		cut_seen_count: 0,
		items: edition.items.map(fixtureItem),
		...(edition.quietSections?.length
			? {
					quiet_sections: edition.quietSections.map((one) => ({
						section_key: one.key,
						title: one.title,
						empty: one.empty
					}))
				}
			: {}),
		...(edition.notes?.length
			? {
					notes: edition.notes.map((one) => ({
						section_key: one.key,
						title: one.title,
						text: one.text,
						page: one.page,
						row: one.row
					}))
				}
			: {}),
		page_count: edition.pageCount ?? null,
		...(geometry
			? {
					geometry: {
						page: geometry.page,
						columns: geometry.columns,
						gutter_px: geometry.gutterPx,
						width_px: geometry.widthPx,
						height_px: geometry.heightPx,
						content_width_px: geometry.contentWidthPx,
						content_height_px: geometry.contentHeightPx,
						...(geometry.contract ? { contract: fixtureContract(geometry.contract) } : {})
					}
				}
			: {}),
		...(edition.typeSpec
			? {
					type_spec: {
						family: edition.typeSpec.family,
						weight: edition.typeSpec.weight,
						size_px: edition.typeSpec.sizePx,
						leading_px: edition.typeSpec.leadingPx,
						column_px: edition.typeSpec.columnPx
					}
				}
			: {}),
		composer_version: edition.composerVersion ?? null
	};
}

export const FIXTURE_DETAILS = Object.fromEntries(
	Object.entries(FIXTURES).map(([slug, edition]) => [slug, fixtureDetail(slug, edition)])
);
for (const detail of Object.values(FIXTURE_DETAILS)) DETAILS[detail.id] = detail;

/**
 * The composed-edition slice (`tests/reader-slice.e2e.ts`).
 *
 * The document served here is **the production adapter's own output**, not a plan and not a
 * hand-written edition: `src/lib/layout/fixtures/edition-shared-page.json` is the `EditionDetailDto`
 * body of a real `ComposeService.compose` (`composer_version: "intent/1"`), normalised and bound to
 * the endpoint by `backend/tests/test_compose_intent_fixture.py::test_the_reader_fixture_is_the_api_body`,
 * and its own `_source` key records that. This file only serves those bytes and derives one
 * deliberate fault from them; it never edits the document.
 *
 * What it is **not**: a mixed day, and not a live reopen. A reader drawing this page is drawing a
 * stored document over a mocked API, which is why `GET /__slice` reports the sha256 of the bytes it
 * actually served and the spec prints it.
 */
const SLICE_FIXTURE = fileURLToPath(
	new URL('../src/lib/layout/fixtures/edition-shared-page.json', import.meta.url)
);
// A missing fixture must fail this slice, not the whole suite: every other spec talks to this
// server, so a module-level throw here would take the reader, archive and home specs with it.
let SLICE_BYTES = null;
let SLICE_PROBLEM = null;
try {
	SLICE_BYTES = readFileSync(SLICE_FIXTURE);
} catch (error) {
	SLICE_PROBLEM = `the slice document could not be read: ${error.code ?? 'unknown'}`;
}
const SLICE_SHA256 = SLICE_BYTES ? createHash('sha256').update(SLICE_BYTES).digest('hex') : null;
const SLICE_PROFILE = '00000000-0000-4000-8000-0000000000a1';
const SLICE_CONTROL = '20000000-0000-4000-8000-0000000000c1';
const SLICE_FAULT = '20000000-0000-4000-8000-0000000000f1';
const SLICE_MIXED_PROFILE = '00000000-0000-4000-8000-0000000000a2';
const SLICE_MIXED_ID = '20000000-0000-4000-8000-0000000000d1';

/**
 * One slice document. `fault` cuts the row the composer charged for A1's lead down to a single
 * row: six body blocks cannot print in 26 px, so the cell walk that passes on the control has to
 * report it. The mutation lives here, in code, and is never committed as a document.
 */
function sliceDetail(id, number, fault) {
	const document = JSON.parse(SLICE_BYTES.toString('utf8'));
	document.id = id;
	document.profile_id = SLICE_PROFILE;
	document.number = number;
	if (fault) {
		const lead = document.items.find((item) => item.page === 'A1');
		lead.row_span = 1;
	}
	return document;
}

DETAILS[SLICE_CONTROL] = SLICE_BYTES ? sliceDetail(SLICE_CONTROL, 1, false) : null;
DETAILS[SLICE_FAULT] = SLICE_BYTES ? sliceDetail(SLICE_FAULT, 2, true) : null;

/**
 * An **independently generated** mixed-day document, when a run supplies one.
 *
 * `READER_SLICE_MIXED_DAY_DTO` names a directory holding `mixed-day.edition.json` and its
 * `provenance.json`, as written by
 * `harness-local/agent-workflow/scratch/reader-slice/generate_mixed_day_dto.py`. Nothing is
 * generated here and nothing is committed: the slice is off unless a caller supplies the path, so
 * the collected suite never depends on it. The document is served **unmodified** — its sha256 is
 * computed from the bytes on disk and reported by `GET /__slice` so a run can say which document
 * it drew and which production modules produced it.
 */
const SLICE_MIXED_DIR = process.env.READER_SLICE_MIXED_DAY_DTO ?? null;
const SLICE_MIXED = (() => {
	if (!SLICE_MIXED_DIR) return null;
	try {
		const dtoPath = path.join(SLICE_MIXED_DIR, 'mixed-day.edition.json');
		const bytes = readFileSync(dtoPath);
		const provenancePath = path.join(SLICE_MIXED_DIR, 'provenance.json');
		let provenance = null;
		try {
			provenance = JSON.parse(readFileSync(provenancePath, 'utf8'));
		} catch {
			provenance = null;
		}
		const document = JSON.parse(bytes.toString('utf8'));
		document.id = SLICE_MIXED_ID;
		document.profile_id = SLICE_MIXED_PROFILE;
		document.number = 1;
		return {
			bytes,
			sha256: createHash('sha256').update(bytes).digest('hex'),
			// The provenance records the document's own sha256 over the *file it wrote*; the row above
			// is the same bytes only if the file was not edited by hand, which is the point of it.
			provenance,
			document
		};
	} catch (error) {
		return { problem: `the supplied mixed-day document could not be read: ${error.code ?? 'unknown'}` };
	}
})();
DETAILS[SLICE_MIXED_ID] = SLICE_MIXED?.document ?? null;

function send(res, status, body) {
	res.writeHead(status, { 'content-type': 'application/json' });
	res.end(JSON.stringify(body));
}

// Per-session state keeps profile browser cases independent of archive/home.
const accounts = new Map();
// What the reader posted as opened (ADR-0096 §3c). One flat list: the spec reads it back as
// ids and clears it with `__reset`.
const reads = [];
let inspections = 0;
let probes = 0;
const RECIPES = [
	{
		id: '11111111-1111-4111-8111-111111111111',
		name: 'The Harbour Times',
		recipe: {
			url: 'https://example.com/news',
			items: 'article',
			mode: 'http',
			limit: 50,
			fields: {
				title: { selector: 'h2 a' },
				url: { selector: 'h2 a', attr: 'href' },
				body: { selector: 'p', html: true, required: false },
				author: { selector: '.byline', required: false }
			}
		},
		created_at: new Date(0).toISOString(),
		updated_at: new Date(0).toISOString()
	}
];

/**
 * Connected accounts (ADR-0118), per session, so each spec owns its own. It
 * answers like `backend/app/api/v1/connections.py`: a one-time `state`, a
 * connection that keeps its id when the same account connects again, and a
 * disconnect that keeps the row as `needs_reconnect`. The backend tests own the
 * real rules (PKCE, encryption, refresh); this only lets the page be driven.
 */
const connectionStores = new Map();
function connectionsFor(req) {
	const key = sessionOf(req) ?? 'none';
	if (!connectionStores.has(key)) {
		connectionStores.set(key, { configured: true, connections: [], states: new Set(), sources: [], n: 0 });
	}
	return connectionStores.get(key);
}
const ACCOUNT = { external: 'spotify_ada', display_name: 'Ada' };

const server = http.createServer(async (req, res) => {
	const url = new URL(req.url ?? '/', 'http://localhost');
	if (url.pathname === '/healthz') return send(res, 200, { status: 'ok' });
	// What the reader recorded as opened (ADR-0096 §3c). Ids only, so a spec can prove the
	// writer ran once per open: the counter is the assertion, not the payload.
	if (url.pathname === '/__reads') {
		return send(res, 200, { reads: reads.map((read) => ({ ...read })) });
	}
	// Which document a slice run actually drew: bytes, not intent. Read before the session guard
	// because it names no user data.
	if (url.pathname === '/__slice') {
		// The mixed day is reported even when it is absent, so a run can say *why* a slice test could
		// not measure rather than mistaking a missing document for a clean page.
		const mixed = SLICE_MIXED?.document
			? {
					available: true,
					profile: SLICE_MIXED_PROFILE,
					edition: { number: 1, id: SLICE_MIXED_ID, variant: 'mixed-day' },
					sha256: SLICE_MIXED.sha256,
					provenance: SLICE_MIXED.provenance
				}
			: { available: false, reason: SLICE_MIXED?.problem ?? 'READER_SLICE_MIXED_DAY_DTO is not set' };
		if (!SLICE_BYTES) return send(res, 503, { code: 'slice-unavailable', message: SLICE_PROBLEM });
		return send(res, 200, {
			profile: SLICE_PROFILE,
			source: 'frontend/src/lib/layout/fixtures/edition-shared-page.json',
			sha256: SLICE_SHA256,
			editions: [
				{ number: 1, id: SLICE_CONTROL, variant: 'control' },
				{ number: 2, id: SLICE_FAULT, variant: 'fault' }
			],
			mixed_day: mixed
		});
	}
	if (!(req.headers.cookie ?? '').includes('tdt_session=')) {
		return send(res, 401, { code: 'authentication_required' });
	}
	const db = notebookFor(req);
	// Each spec file owns one session, so a reset clears only the store of the
	// session that asked for it: parallel files cannot wipe one another's fixtures.
	if (url.pathname === '/__reset' && req.method === 'POST') {
		notebooks.set(storeKeyOf(sessionOf(req)), emptyNotebook());
		reads.length = 0;
		// The onboarding job counter is per session, and only the caller's counts
		// are cleared: a spec that resets its own fixtures mid-run must not stall
		// another spec's reveal, which is still polling the same job id.
		const prefix = `${sessionOf(req) ?? ''}:`;
		for (const key of [...onboardingJobStarted.keys()]) {
			if (key.startsWith(prefix)) onboardingJobStarted.delete(key);
		}
		return send(res, 200, { reset: true });
	}
	// `__reset` clears the shared onboarding job counter, so a spec that only
	// needs a fresh layout must ask for that alone: clearing the counter while
	// the onboarding reveal polls stalls its first paper forever.
	if (url.pathname === '/__layout-reset' && req.method === 'POST') {
		// `?profile=` resets one paper, so a spec that owns its own paper cannot
		// disturb another file mid-test.
		const only = url.searchParams.get('profile');
		const ids = only
			? [only]
			: [
					PROFILE,
					SETTINGS_PROFILE,
					SAVE_PROFILE,
					LAYOUT_PROFILE,
					TAGS_PROFILE,
					OUTLINE_PROFILE,
					PAGE_PROFILE,
					WORKSPACE_PROFILE,
					PREVIEW_PROFILE,
					LEGACY_PROFILE,
					V5_PROFILE
				];
		for (const id of ids) {
			if (paperLayouts[id]) paperLayouts[id] = paperLayout();
			// The schedule is settings too, and a spec that saves one must not
			// change what another file reads next (TASK-DK0108).
			if (schedules[id]) schedules[id] = defaultSchedule();
			if (v5Papers[id]) v5Papers[id] = v5Paper();
		}
		return send(res, 200, { reset: ids });
	}
	// Test-only fault switch: browser routing cannot intercept the SSR load.
	if (url.pathname === '/__notebook-prefs-status' && req.method === 'POST') {
		db.preferenceStatus = (await readJson(req))?.get ?? 200;
		return send(res, 200, { updated: true });
	}
	if (url.pathname === '/v1/me/appearance') {
		const session = sessionOf(req) ?? '';
		const account = /-b$|^y$/.test(session) ? 'b' : 'a';
		const write_token = `appearance-${session}`;
		if (req.method === 'PUT') {
			if (req.headers['x-appearance-token'] !== write_token) return send(res, 409, { code: 'appearance_session_mismatch' });
			if (req.headers['if-none-match'] === '*' && db.appearancePreferences.has(account)) return send(res, 412, { code: 'appearance_already_saved' });
			const body = await readJson(req);
			if (!body || !['auto', 'day', 'night'].includes(body.time_preference)) return send(res, 422, { code: 'validation_error' });
			db.appearancePreferences.set(account, body);
		}
		if (req.method === 'GET' || req.method === 'PUT') return send(res, 200, {
			user_id: account, write_token, saved: db.appearancePreferences.has(account),
			preferences: db.appearancePreferences.get(account) ?? { time_preference: 'auto' }
		});
	}
	if (url.pathname === '/v1/me/weather') {
		const session = sessionOf(req) ?? '';
		const account = /-b$|^y$/.test(session) ? 'b' : 'a';
		const write_token = `weather-${session}`;
		if (req.method === 'PUT') {
			if (req.headers['x-weather-token'] !== write_token) return send(res, 409, { code: 'weather_session_mismatch' });
			const body = await readJson(req);
			if (!body || !('location' in body) || !['F', 'C'].includes(body.unit)) return send(res, 422, { code: 'validation_error' });
			db.weatherPreferences.set(account, body);
		}
		if (req.method === 'GET' || req.method === 'PUT') return send(res, 200, {
			user_id: account, write_token,
			saved: db.weatherPreferences.has(account),
			preferences: db.weatherPreferences.get(account) ?? { location: null, unit: 'F' }
		});
	}
	if (url.pathname === '/v1/notebook/prefs') {
		// Two fixture accounts, NOT token-derived cache keys: the second is the
		// session token with a `-b` suffix, or the bare `y` the appearance cases use.
		// Backend tests, not this stand-in, prove authentication.
		const secondAccount = /-b$|^y$/.test(sessionOf(req) ?? '');
		const user_id = secondAccount ? 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb' : 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa';
		if (req.method === 'GET') {
			if (db.preferenceStatus !== 200) return send(res, db.preferenceStatus, { code: 'unavailable' });
			return send(res, 200, { user_id, saved: db.preferences.has(user_id), preferences: db.preferences.get(user_id) ?? defaultNotebookPreferences });
		}
		if (req.method === 'PUT') {
			const body = await readJson(req);
			if (!body || !Object.keys(defaultNotebookPreferences).every((key) => key in body)) return send(res, 422, { code: 'validation_error' });
			if (url.searchParams.get('only_if_unset') !== 'true' || !db.preferences.has(user_id)) db.preferences.set(user_id, body);
			return send(res, 200, { user_id, saved: true, preferences: db.preferences.get(user_id) });
		}
	}
	if (url.pathname === '/v1/items/search' && req.method === 'POST') {
		const body = await readJson(req);
		if (!body || typeof body.query !== 'string' || body.query.length > 200 || body.query.trim().split(/\s+/).filter(Boolean).length > 12 || !Number.isInteger(body.limit) || body.limit < 1 || body.limit > 50) return send(res, 422, { code: 'validation_error' });
		const query = body.query.trim().replace(/\s+/g, ' ').toLocaleLowerCase();
		let offset = 0;
		if (body.cursor) {
			try {
				const cursor = JSON.parse(Buffer.from(body.cursor, 'base64url').toString());
				if (cursor.query !== query || !Number.isInteger(cursor.offset) || cursor.offset < 0) throw new Error();
				offset = cursor.offset;
			} catch { return send(res, 400, { code: 'invalid_cursor' }); }
		}
		const matches = catalog.filter(([id, name]) => {
			const version = savedVersions.get(latestVersions.get(id));
			const text = [version.title, name, version.payload.summary, ...version.payload.body.flatMap(block => [block.text, ...(block.items ?? [])])].filter(value => typeof value === 'string').join(' ').toLocaleLowerCase();
			return query.split(' ').filter(Boolean).every(term => text.includes(term));
		});
		const rows = matches.slice(offset, offset + body.limit);
		return send(res, 200, { items: rows.map(([id, name, fetched]) => {
			const version = savedVersions.get(latestVersions.get(id));
			return { item_id: id, item_version_id: version.item_version_id, source_id: name, source_name: name, type: version.type, title: version.title, url: version.url, published_at: version.published_at, fetched_at: fetched };
		}), next_cursor: offset + rows.length < matches.length ? Buffer.from(JSON.stringify({ query, offset: offset + rows.length })).toString('base64url') : null });
	}
	const exactVersion = url.pathname.match(/^\/v1\/item-versions\/([^/]+)$/);
	const latestVersion = url.pathname.match(/^\/v1\/items\/([^/]+)\/latest-version$/);
	if (req.method === 'GET' && (exactVersion || latestVersion)) {
		const pinnedSession = sessionOf(req) === PINNED_SESSION;
		const pinnedLatest = pinnedSession && latestVersion?.[1] === PINNED_ITEM.item_id;
		const version = exactVersion?.[1] ?? (pinnedLatest ? NEW_VERSION : latestVersions.get(latestVersion[1]));
		let row = savedVersions.get(version);
		// Both versions belong to the curated item in this session, so an incorrect
		// latest-version fallback would return the newer body rather than a 404.
		if (row && pinnedSession && (version === OLD_VERSION || version === NEW_VERSION)) {
			row = { ...row, item_id: PINNED_ITEM.item_id, title: PINNED_ITEM.title };
		}
		return send(res, row ? 200 : 404, row ?? { code: 'not_found' });
	}
	const versionMarks = url.pathname.match(/^\/v1\/items\/([^/]+)\/highlights$/);
	if (versionMarks && req.method === 'GET') {
		if (!savedVersions.has(versionMarks[1])) return send(res, 404, { code: 'not_found' });
		return send(res, 200, { items: [...db.annotations.values()].filter((row) => row.item_version_id === versionMarks[1]) });
	}
	if (url.pathname === '/v1/highlights' && req.method === 'POST') {
		const body = await readJson(req);
		if (!body || !savedVersions.has(body.item_version_id)) return send(res, 404, { code: 'not_found' });
		const row = { ...body, id: `annotation-${++db.annotationSeq}` };
		db.annotations.set(row.id, row);
		return send(res, 201, row);
	}
	const oneAnnotation = url.pathname.match(/^\/v1\/highlights\/([^/]+)$/);
	if (oneAnnotation) {
		const row = db.annotations.get(oneAnnotation[1]);
		if (!row) return send(res, 404, { code: 'not_found' });
		if (req.method === 'PATCH') {
			const stored = { ...row, ...await readJson(req) };
			db.annotations.set(row.id, stored);
			return send(res, 200, stored);
		}
		if (req.method === 'DELETE') {
			db.annotations.delete(row.id);
			for (const kept of db.keptMarks.values()) kept.delete(row.id);
			res.writeHead(204);
			return res.end();
		}
	}
	const noteMark = url.pathname.match(/^\/v1\/notes\/([^/]+)\/(marks|sources|aside)\/([^/]+)$/);
	if (noteMark) {
		const [noteId, kind, target] = [noteMark[1], noteMark[2], noteMark[3]];
		if (!db.notes.has(noteId)) return send(res, 404, { code: 'not_found' });
		const map = kind === 'marks' ? db.keptMarks : kind === 'sources' ? db.keptSources : db.asideMarks;
		const set = keptFor(map, noteId);
		if (req.method === 'PUT') {
			set.add(target);
			map.set(noteId, set);
			res.writeHead(204);
			return res.end();
		}
		if (req.method === 'DELETE') {
			if (!set.delete(target)) return send(res, 404, { code: 'not_found' });
			map.set(noteId, set);
			res.writeHead(204);
			return res.end();
		}
	}
	const noteKept = url.pathname.match(/^\/v1\/notes\/([^/]+)\/kept$/);
	if (noteKept && req.method === 'GET') {
		const noteId = noteKept[1];
		if (!db.notes.has(noteId)) return send(res, 404, { code: 'not_found' });
		return send(res, 200, {
			marks: [...keptFor(db.keptMarks, noteId)].map((highlightId) => {
				const mark = db.annotations.get(highlightId);
				const version = savedVersions.get(mark?.item_version_id);
				return {
					highlight_id: highlightId,
					item_version_id: mark?.item_version_id ?? OLD_VERSION,
					block_index: mark?.block_index ?? 0,
					quote: mark?.quote ?? MARK_QUOTES[highlightId] ?? 'A kept passage',
					colour: mark?.colour ?? 'amber',
					item_title: version?.title ?? ARTICLE_TITLE,
					item_url: version?.url ?? null
				};
			}),
			sources: [...keptFor(db.keptSources, noteId)].map((itemId) => ({
				item_id: itemId,
				item_title: savedVersions.get(latestVersions.get(itemId))?.title ?? ARTICLE_TITLE,
				item_url: null
			})),
			aside: [...keptFor(db.asideMarks, noteId)]
		});
	}
	const noteOne = url.pathname.match(/^\/v1\/notes\/([^/]+)$/);
	if (noteOne) {
		const found = db.notes.get(noteOne[1]);
		if (!found) return send(res, 404, { code: 'not_found' });
		if (req.method === 'GET') return send(res, 200, found);
		if (req.method === 'PATCH') {
			const patch = (await readJson(req)) ?? {};
			const taken = [...db.notes.values()].some(
				(n) => n.id !== found.id && n.title === (patch.title ?? found.title)
			);
			if (taken) return send(res, 409, { code: 'title_taken' });
			const stored = { ...found, ...patch, updated_at: new Date().toISOString() };
			db.notes.set(stored.id, stored);
			return send(res, 200, stored);
		}
		if (req.method === 'DELETE') {
			db.notes.delete(found.id);
			res.writeHead(204);
			return res.end();
		}
	}
	if (url.pathname === '/v1/notes') {
		// The contract is newest-edited first (lib/api/notes.ts); Map order is creation order.
		if (req.method === 'GET') return send(res, 200, { items: [...db.notes.values()].sort((a, b) => b.updated_at.localeCompare(a.updated_at)) });
		if (req.method === 'POST') {
			const body = (await readJson(req)) ?? {};
			if (!body.title) return send(res, 422, { code: 'validation_error' });
			if ([...db.notes.values()].some((n) => n.title === body.title)) {
				return send(res, 409, { code: 'title_taken' });
			}
			db.noteSeq += 1;
			const now = new Date().toISOString();
			const note = {
				id: `note-${db.noteSeq}`,
				title: body.title,
				body: body.body ?? '',
				properties: body.properties ?? [],
				created_at: now,
				updated_at: now
			};
			db.notes.set(note.id, note);
			return send(res, 201, note);
		}
	}
	if (url.pathname === '/v1/me' || url.pathname.startsWith('/v1/me/')) {
		const key = req.headers.cookie;
		if (!accounts.has(key)) accounts.set(key, { username: 'reader', timezone: 'UTC', avatar: null });
		const account = accounts.get(key);
		res.setHeader('Cache-Control', 'private, no-store');
		if (url.pathname === '/v1/me/avatar') {
			if (req.method === 'PUT') {
				const chunks = [];
				for await (const chunk of req) chunks.push(chunk);
				const bytes = Buffer.concat(chunks);
				if (req.headers['content-type'] !== 'image/png' || !bytes.subarray(0, 8).equals(Buffer.from('89504e470d0a1a0a', 'hex'))) return send(res, 422, { code: 'invalid_avatar' });
				account.avatar = bytes;
				res.writeHead(204); return res.end();
			}
			if (req.method === 'DELETE') { account.avatar = null; res.writeHead(204); return res.end(); }
			if (!account.avatar) return send(res, 404, { code: 'not_found' });
			res.writeHead(200, { 'Content-Type': 'image/png' }); return res.end(account.avatar);
		}
		if (url.pathname === '/v1/me/password') {
			const body = await readJson(req);
			if (body?.current_password !== 'old-password-value') return send(res, 401, { code: 'invalid_credentials' });
			res.writeHead(204); return res.end();
		}
		if (req.method === 'PATCH') {
			const body = await readJson(req);
			if (body?.username === 'taken') return send(res, 409, { code: 'username_taken' });
			Object.assign(account, body);
		}
		return send(res, 200, { id: '40000000-0000-4000-8000-000000000001', username: account.username, timezone: account.timezone, role: 'user', onboarded: true, avatar_url: account.avatar ? '/v1/me/avatar' : null });
	}
	// Test-only: set what this session's instance and account look like.
	if (url.pathname === '/__connections' && req.method === 'POST') {
		const store = connectionsFor(req);
		const body = (await readJson(req)) ?? {};
		if (typeof body.configured === 'boolean') store.configured = body.configured;
		if (body.reset) Object.assign(store, { connections: [], states: new Set(), sources: [], n: 0 });
		return send(res, 200, { ok: true });
	}
	if (url.pathname === '/__connections' && req.method === 'GET') {
		const store = connectionsFor(req);
		return send(res, 200, { connections: store.connections, sources: store.sources });
	}
	if (url.pathname === '/v1/connections/providers') {
		return send(res, 200, [{ provider: 'spotify', configured: connectionsFor(req).configured }]);
	}
	if (url.pathname === '/v1/connections' && req.method === 'GET') {
		return send(res, 200, connectionsFor(req).connections.map(({ external, ...shown }) => shown));
	}
	if (url.pathname === '/v1/connections/spotify/start' && req.method === 'POST') {
		const store = connectionsFor(req);
		if (!store.configured) return send(res, 404, { code: 'provider_not_configured' });
		const state = `state-${++store.n}`;
		store.states.add(state);
		const redirect = encodeURIComponent('http://localhost:4173/connect/spotify/callback');
		return send(res, 200, {
			authorize_url: `https://accounts.spotify.com/authorize?client_id=fake&response_type=code&redirect_uri=${redirect}&state=${state}`
		});
	}
	if (url.pathname === '/v1/connections/spotify/callback' && req.method === 'POST') {
		const store = connectionsFor(req);
		const body = (await readJson(req)) ?? {};
		const fresh = store.states.delete(body.state);
		if (!fresh) return send(res, 400, { code: 'invalid_state' });
		if (body.error || !body.code) return send(res, 400, { code: 'connection_refused' });
		// The same Spotify account again is the same connection: its sources come back.
		let connection = store.connections.find((c) => c.external === ACCOUNT.external);
		if (!connection) {
			connection = {
				id: `50000000-0000-4000-8000-00000000000${store.connections.length + 1}`,
				external: ACCOUNT.external,
				provider: 'spotify',
				display_name: ACCOUNT.display_name,
				scopes: ['user-follow-read', 'user-library-read'],
				connected_at: '2026-11-10T12:00:00Z'
			};
			store.connections.push(connection);
		}
		connection.status = 'connected';
		const { external, ...shown } = connection;
		return send(res, 200, { connection: shown, return_to: '/sources' });
	}
	const disconnect = url.pathname.match(/^\/v1\/connections\/([^/]+)\/disconnect$/);
	if (disconnect && req.method === 'POST') {
		const connection = connectionsFor(req).connections.find((c) => c.id === disconnect[1]);
		if (!connection) return send(res, 404, { code: 'not_found' });
		connection.status = 'needs_reconnect';
		const { external, ...shown } = connection;
		return send(res, 200, shown);
	}
	if (url.pathname === '/v1/profiles/default') return send(res, 200, { id: PROFILE, name: 'Popup test paper' });
	const paper = url.pathname.match(/^\/v1\/profiles\/([^/]+)$/);
	if (paper && req.method === 'GET') {
		const id = paper[1];
		if (![PROFILE, TAGS_PROFILE, OUTLINE_PROFILE, PAGE_PROFILE, WORKSPACE_PROFILE, PREVIEW_PROFILE, LEGACY_PROFILE, V5_PROFILE].includes(id) && !paperSources[id]) return send(res, 404, { code: 'not_found' });
		return send(res, 200, { id, name: 'Popup test paper' });
	}
	const settingsSearch = url.pathname.match(/^\/v1\/profiles\/([^/]+)\/settings\/(sources(?:\/lookup)?|tags|coverage)$/);
	if (settingsSearch) {
		const [, id, kind] = settingsSearch;
		if (![PROFILE, TAGS_PROFILE, OUTLINE_PROFILE, PAGE_PROFILE, WORKSPACE_PROFILE, PREVIEW_PROFILE, LEGACY_PROFILE].includes(id) && !paperSources[id]) return send(res, 404, { code: 'not_found' });
		const sources = paperSources[id] ?? Object.values(sourceSettings).map((source) => ({
			id: source.id, alias: source.name, name: source.name, tags: source.tags, channels: source.channels
		}));
		if (kind === 'sources/lookup' && req.method === 'POST') {
			const body = await readJson(req);
			return send(res, 200, { items: sources.filter((source) => body.aliases.includes(source.alias)) });
		}
		if (kind === 'coverage' && req.method === 'POST') {
			const body = await readJson(req);
			const matches = (section, source) => (!section.aliases.length && !section.tags.length) ||
				section.aliases.includes(source.alias) || section.tags.some((tag) => source.tags.some((channel) => channel.toLowerCase() === tag.toLowerCase()));
			const routed = sources.filter((source) => body.sections.some((section) => matches(section, source))).length;
			return send(res, 200, { total: sources.length, routed, silent: sources.length - routed,
				sections: body.sections.map((section) => ({ key: section.key, sources: sources.filter((source) => matches(section, source)).length })) });
		}
		if (req.method === 'GET') {
			const q = (url.searchParams.get('q') ?? '').toLowerCase();
			const offset = Number(url.searchParams.get('cursor') ?? 0);
			const choices = kind === 'tags'
				? [...new Set(sources.flatMap((source) => source.channels))].filter((tag) => tag.toLowerCase().includes(q)).sort()
				: sources.filter((source) => `${source.name} ${source.alias} ${source.channels.join(' ')}`.toLowerCase().includes(q));
			return send(res, 200, { items: choices.slice(offset, offset + 25), next_cursor: choices.length > offset + 25 ? String(offset + 25) : null });
		}
	}
	const paperSourceList = url.pathname.match(/^\/v1\/profiles\/([^/]+)\/sources$/);
	if (paperSourceList && paperSources[paperSourceList[1]]) return send(res, 200, paperSources[paperSourceList[1]]);
	const anySources = url.pathname.match(/^\/v1\/profiles\/([^/]+)\/sources$/);
	if (anySources && [PROFILE, TAGS_PROFILE, OUTLINE_PROFILE, PAGE_PROFILE, WORKSPACE_PROFILE, PREVIEW_PROFILE, LEGACY_PROFILE].includes(anySources[1])) return send(res, 200,
		[
			...Object.values(sourceSettings).map((source) => ({ id: source.id, alias: source.name, name: source.name, plugin_id: source.plugin_id, health: source.health, tags: source.tags, channels: source.channels })),
			// Sources a connected Spotify account added in this session (ADR-0118).
			...(anySources[1] === PROFILE ? connectionsFor(req).sources : [])
		]);
	if (url.pathname === '/v1/onboarding/catalog') return send(res, 200, [
		{ alias: 'platformer', name: 'Platformer', genre: 'technology', description: 'Technology and the platforms that shape it.', feed_url: 'https://platformer.news/feed' },
		{ alias: 'doomberg', name: 'Doomberg', genre: 'finance', description: 'Energy, markets and geopolitics, explained plainly.', feed_url: 'https://newsletter.doomberg.com/feed' }
	]);
	// --- the recipe box: one page, read once, asked many times (ADR-0069) ---
	if (url.pathname === '/v1/recipes' && req.method === 'GET') return send(res, 200, RECIPES);
	if (url.pathname === '/v1/recipes/inspect' && req.method === 'POST') {
		inspections += 1;
		return send(res, 200, {
			token: 'tab-e2e',
			live: true,
			page_url: 'https://example.com/news',
			status: 200,
			mode: 'http',
			fetched_at: new Date(0).toISOString(),
			elapsed_ms: 18,
			bytes: 24_000,
			items: [
				{
					selector: 'article',
					count: 12,
					sample: 'The council votes on the harbour plan',
					fragile: false,
					reason: {
						code: 'repeated_blocks',
						params: { count: 12, with_links: 12, with_headline: 12, sampled: 8, text_chars: 140 }
					}
				},
				{
					selector: 'li.headline',
					count: 4,
					sample: 'Letters to the editor',
					fragile: false,
					reason: {
						code: 'repeated_blocks',
						params: { count: 4, with_links: 4, with_headline: 0, sampled: 4, text_chars: 60 }
					}
				}
			]
		});
	}
	if (url.pathname === '/v1/recipes/probe' && req.method === 'POST') {
		probes += 1;
		const body = await readJson(req);
		const recipe = body?.recipe ?? {};
		// The stand-in answers like a page would: the right selectors read twelve
		// stories, anything else reads none. No selector engine needed to prove
		// that the surface shows what the API said.
		const reads = recipe.items === 'article' && recipe.fields?.title?.selector === 'h2 a';
		return send(res, 200, {
			token: body?.token ?? 'tab-e2e',
			page_url: 'https://example.com/news',
			status: 200,
			mode: 'http',
			fetched_at: new Date(0).toISOString(),
			elapsed_ms: 2,
			item_count: reads ? 3 : 0,
			page_item_count: reads ? 12 : 0,
			items: reads
				? [0, 1, 2].map((index) => ({
						title: `Harbour plan, story ${index + 1}`,
						url: `https://example.com/story-${index + 1}`,
						body_text: 'The council met on Tuesday and voted seven to four.',
						summary: '',
						author: 'Ada Lovelace',
						published_at: '2026-11-09',
						image: '',
						found: { title: true, url: true, body: true, author: true }
					}))
				: [],
			fields: reads ? ['title', 'url', 'body', 'author'] : [],
			field_status: reads
				? {
						title: { matched: 12, total: 12 },
						url: { matched: 12, total: 12 },
						body: { matched: 11, total: 12 },
						author: { matched: 12, total: 12 }
					}
				: { title: { matched: 0, total: 0 }, url: { matched: 0, total: 0 } },
			outline: body?.outline
				? {
						items: [
							{
								selector: 'article',
								count: 12,
								sample: 'The council votes on the harbour plan',
								fragile: false,
								reason: {
									code: 'repeated_blocks',
									params: { count: 12, with_links: 12, with_headline: 12, sampled: 8, text_chars: 140 }
								}
							},
							{
								selector: 'li.headline',
								count: 4,
								sample: 'Letters to the editor',
								fragile: false,
								reason: {
									code: 'repeated_blocks',
									params: { count: 4, with_links: 4, with_headline: 0, sampled: 4, text_chars: 60 }
								}
							}
						],
						fields: {
							title: [
								{
									key: 'title',
									selector: 'h2 a',
									attr: null,
									html: false,
									sample: 'The council votes on the harbour plan',
									fragile: false,
									matched: 12,
									sampled: 12,
									reason: { code: 'role_match', params: { tag: 'a', matched: 12, sampled: 12 } }
								},
								{
									key: 'title',
									selector: 'h2',
									attr: null,
									html: false,
									sample: 'The council votes on the harbour plan',
									fragile: false,
									matched: 12,
									sampled: 12,
									reason: { code: 'role_match', params: { tag: 'h2', matched: 12, sampled: 12 } }
								}
							],
							url: [
								{
									key: 'url',
									selector: 'h2 a',
									attr: 'href',
									html: false,
									sample: 'https://example.com/harbour',
									fragile: false,
									matched: 12,
									sampled: 12,
									reason: { code: 'role_match', params: { tag: 'a', matched: 12, sampled: 12 } }
								}
							]
						}
					}
				: null
		});
	}
	// The recipe page counts its own reads, so a browser case can prove that a
	// keystroke never fetched the page again.
	if (url.pathname === '/__recipe-calls') return send(res, 200, { inspections, probes });

	if (url.pathname === '/v1/plugins') return send(res, 200, [
		{
			id: 'all_events',
			name: 'AllEvents city',
			version: '1.0.0',
			config_schema: ALL_EVENTS_SCHEMA,
			timeout_s: 180
		},
		{
			id: 'spotify',
			name: 'Spotify',
			version: '1.0.0',
			config_schema: SPOTIFY_SCHEMA,
			timeout_s: 45,
			auth_provider: 'spotify'
		}
	]);
	if (url.pathname === '/v1/sources/plugin' && req.method === 'POST') {
		const body = await readJson(req);
		if (body?.plugin_id === 'spotify') {
			const store = connectionsFor(req);
			const owned = store.connections.find((c) => c.id === body?.config?.connection_id);
			if (!owned) return send(res, 404, { code: 'not_found' });
			const existing = store.sources.find((s) => s.connection_id === owned.id);
			if (!existing) {
				store.sources.push({
					id: `60000000-0000-4000-8000-00000000000${store.sources.length + 1}`,
					connection_id: owned.id,
					alias: 'spotify',
					name: body.name,
					plugin_id: 'spotify',
					health: 'unknown',
					tags: []
				});
			}
			return send(res, 201, {
				source_id: '60000000-0000-4000-8000-000000000001',
				profile_id: PROFILE,
				alias: 'spotify',
				name: body.name,
				feed_url: null,
				created: !existing,
				already_following: Boolean(existing),
				checked: false
			});
		}
		const city = body?.config?.city;
		// The backend validates the config against the plugin schema; the fake
		// checks the identity it would store and records the create.
		if (typeof city !== 'string' || !/^[a-z0-9][a-z0-9-]*$/.test(city)) {
			return send(res, 422, {
				code: 'invalid_config',
				errors: [{ field: 'city', code: 'pattern' }]
			});
		}
		// A city the worker cannot read: the real backend removes the source and
		// answers with a typed reason (the e2e's failure path).
		if (city === 'unreadable') {
			return send(res, 422, { code: 'source_unreachable' });
		}
		createdSources.push(city);
		return send(res, 201, {
			source_id: '30000000-0000-4000-8000-0000000000aa',
			profile_id: PROFILE,
			alias: city,
			name: body?.name ?? city,
			feed_url: null,
			created: true,
			already_following: false,
			checked: true
		});
	}
	if (url.pathname === '/v1/jobs/popup-working') return send(res, 200, { id: 'popup-working', status: 'running' });
	const oneTags = url.pathname.match(/^\/v1\/sources\/([^/]+)\/tags$/);
	if (oneTags && req.method === 'PUT') {
		const body = await readJson(req);
		const source = sourceSettings[oneTags[1]] ?? Object.values(paperSources).flat().find((entry) => entry.id === oneTags[1]);
		if (!source) return send(res, 404, { code: 'not_found' });
		if (!Array.isArray(body?.tags) || body.tags.some((tag) => typeof tag !== 'string')) {
			return send(res, 422, { code: 'validation_error' });
		}
		const next = [...new Set(body.tags.map((tag) => tag.trim()).filter(Boolean))];
		if (next.length > 12) return send(res, 422, { code: 'too_many_channels' });
		if (next.some((tag) => tag.length > 40)) return send(res, 422, { code: 'invalid_channel' });
		source.channels = next;
		source.tags = [...(source.tags ?? []).filter((tag) => tag.toLowerCase() === 'substack'), ...next];
		// The real API answers with the reader's channels, not the markers.
		return send(res, 200, { source_id: source.id, channels: next });
	}
	if (url.pathname === '/v1/sources/tags' && req.method === 'PUT') {
		const body = await readJson(req);
		const ids = Array.isArray(body?.source_ids) ? body.source_ids : [];
		const all = [...Object.values(sourceSettings), ...Object.values(paperSources).flat()];
		const found = all.filter((entry) => ids.includes(entry.id));
		if (found.length !== ids.length) return send(res, 404, { code: 'not_found' });
		const add = Array.isArray(body?.add) ? body.add : [];
		const remove = new Set((Array.isArray(body?.remove) ? body.remove : []).map((tag) => tag.toLowerCase()));
		let updated = 0;
		for (const source of found) {
			const kept = (source.channels ?? []).filter((tag) => !remove.has(tag.toLowerCase()));
			const merged = [...kept, ...add.filter((tag) => !kept.some((one) => one.toLowerCase() === tag.toLowerCase()))];
			if (merged.join(',') !== (source.channels ?? []).join(',')) updated += 1;
			source.channels = merged;
			source.tags = [...(source.tags ?? []).filter((tag) => tag.toLowerCase() === 'substack'), ...merged];
		}
		return send(res, 200, { updated });
	}
	const settings = url.pathname.match(/^\/v1\/sources\/([^/]+)\/settings$/);
	if (settings && sourceSettings[settings[1]]) {
		const current = sourceSettings[settings[1]];
		if (req.method === 'GET') return send(res, 200, current);
		if (req.method === 'PUT') {
			const body = await readJson(req);
			if (!body || !body.config || typeof body.config !== 'object' || Array.isArray(body.config) ||
				body.config.url !== current.config.url || 'api_key' in body.config ||
				(body.config.max_items !== undefined && (!Number.isInteger(body.config.max_items) || body.config.max_items < 1 || body.config.max_items > 500))) {
				return send(res, 422, { code: 'validation_error' });
			}
			if (body.config.display_label === 'server-rejected-label') {
				return send(res, 422, { code: 'validation_error', errors: [{ field: 'display_label', code: 'invalid', params: {} }] });
			}
			current.config = body.config;
			// Retain only presence, never the submitted secret value.
			if (Object.hasOwn(body.secrets ?? {}, 'api_key')) {
				current.secrets.api_key = { set: typeof body.secrets.api_key === 'string' && body.secrets.api_key.length > 0 };
			}
			return send(res, 200, current);
		}
	}
	const list = url.pathname.match(/^\/v1\/profiles\/([^/]+)\/editions$/);
	// The reader's open path resolves its edition by number (read-path-1).
	const byNumber = url.pathname.match(/^\/v1\/profiles\/([^/]+)\/editions\/by-number\/(\d+)$/);
	if (byNumber && req.method === 'GET') {
		const rows = Object.values(DETAILS)
			.filter((detail) => detail?.profile_id === byNumber[1])
			.map(summary)
			.sort((a, b) => b.number - a.number);
		const number = Number(byNumber[2]);
		const edition = rows.find((row) => row.number === number);
		if (!edition) return send(res, 404, { code: 'not_found' });
		const older = rows.filter((row) => row.number < number).sort((a, b) => b.number - a.number);
		const newer = rows.filter((row) => row.number > number).sort((a, b) => a.number - b.number);
		return send(res, 200, {
			edition,
			previous: older[0] ?? null,
			next: newer[0] ?? null,
			recent: rows,
			has_more: false
		});
	}
	if (list && req.method === 'POST') {
		// "Generate my paper": a fresh job id per press, so the tick fixture gives
		// it two `running` polls and then success, like a real compose.
		if (list[1] !== PROFILE) return send(res, 404, { code: 'not_found' });
		return send(res, 201, { job_id: ++generatedJobId });
	}
	if (list && req.method === 'GET') {
		if (list[1] === SLICE_PROFILE) {
			if (!SLICE_BYTES) return send(res, 503, { code: 'slice-unavailable' });
			// Newest first, like the real endpoint. One page: the loader's paging is exercised by
			// `PROFILE` above and is not what this slice is about.
			return send(res, 200, {
				items: [summary(DETAILS[SLICE_FAULT]), summary(DETAILS[SLICE_CONTROL])],
				next_cursor: null
			});
		}
		if (list[1] === SLICE_MIXED_PROFILE) {
			if (!SLICE_MIXED?.document) return send(res, 503, { code: 'slice-mixed-unavailable' });
			return send(res, 200, {
				items: [summary(SLICE_MIXED.document)],
				next_cursor: null
			});
		}
		// The v5 loader asks for one edition's number, not a cursor page.
		if (v5Papers[list[1]]) return send(res, 200, [{ number: v5Papers[list[1]].memory.editions }]);
		if (FIXTURE_DETAILS[list[1]]) return send(res, 200, { items: [summary(FIXTURE_DETAILS[list[1]])], next_cursor: null });
		if (list[1] !== PROFILE) return send(res, 404, { code: 'not_found' });
		const page = PAGES[url.searchParams.get('cursor') ?? ''];
		return page ? send(res, 200, page) : send(res, 400, { code: 'invalid_cursor' });
	}
	// TASK-U0004: a session cookie `status-<code>` picks the paper's status, so
	// each case seeds its own without shared state. Anything else is on track.
	const paperStatus = url.pathname.match(/^\/v1\/profiles\/([^/]+)\/status$/);
	if (paperStatus && req.method === 'GET') {
		const scenario = /^status-(.+)$/.exec(sessionOf(req) ?? '')?.[1] ?? null;
		const reasons = {
			running_late: { code: 'running_late', params: { slot: '2026-11-06T07:00:00+00:00' } },
			press_stopped: { code: 'press_stopped', params: {} },
			edition_failed: { code: 'edition_failed', params: { next_compose_at: '2026-11-09T07:00:00+00:00' } },
			unavailable: { code: 'unavailable', params: { ref: 'dead:42' } }
		};
		const status = reasons[scenario] ? { kind: 'paper_status', ...reasons[scenario] } : null;
		const notes = scenario === 'catchup'
			? [{ kind: 'edition_note', code: 'catchup', params: { edition_number: 2, composed_at: '2026-11-06T09:12:00+00:00' } }]
			: [];
		return send(res, 200, { status, notes });
	}
	const v5DesksRoute = url.pathname.match(/^\/v1\/profiles\/([^/]+)\/desks$/);
	if (v5DesksRoute) {
		const paper = v5Papers[v5DesksRoute[1]];
		if (!paper) return send(res, 404, { code: 'not_found' });
		if (req.method === 'PUT') {
			const body = await readJson(req);
			if (!body || typeof body !== 'object' || !Array.isArray(body.desks)) {
				return send(res, 422, { code: 'validation_error' });
			}
			const byId = new Map(v5Desks().map((row) => [row.desk_id, row]));
			const next = new Map(byId);
			for (const choice of body.desks) {
				const base = byId.get(choice?.desk_id);
				if (!base || !V5_ROOMS.includes(choice.room) || typeof choice.hidden !== 'boolean' ||
					(choice.position !== null && choice.position !== undefined && (!Number.isInteger(choice.position) || choice.position < 0 || choice.position > 999))) {
					return send(res, 422, { code: 'validation_error' });
				}
				next.set(choice.desk_id, { ...base, room: choice.room, hidden: choice.hidden, position: choice.position ?? null });
			}
			// A section the body omits returns to the style's default (PUT replaces the choices).
			paper.desks = [...next.values()];
		} else if (req.method !== 'GET') {
			return send(res, 405, { code: 'method_not_allowed' });
		}
		return send(res, 200, { rooms: V5_ROOMS, desks: paper.desks.map((row) => ({ ...row, recent_sources: row.recent_sources ?? [] })) });
	}
	const v5Library = url.pathname.match(/^\/v1\/profiles\/([^/]+)\/library\/sources$/);
	if (v5Library) {
		const paper = v5Papers[v5Library[1]];
		if (!paper) return send(res, 404, { code: 'not_found' });
		if (req.method === 'GET') return send(res, 200, v5LibraryPage(paper, url));
		return send(res, 405, { code: 'method_not_allowed' });
	}
	const v5Source = url.pathname.match(/^\/v1\/profiles\/([^/]+)\/sources\/([^/]+)$/);
	if (v5Source) {
		const paper = v5Papers[v5Source[1]];
		if (!paper) return send(res, 404, { code: 'not_found' });
		const source = paper.sources.find((one) => one.id === v5Source[2]);
		if (!source) return send(res, 404, { code: 'not_found' });
		if (req.method === 'PUT') {
			const body = await readJson(req);
			if (!body || typeof body !== 'object' ||
				('desk' in body && body.desk !== null && typeof body.desk !== 'string') ||
				('treatment' in body && !['always_feature', 'list_only', null].includes(body.treatment)) ||
				('muted' in body && typeof body.muted !== 'boolean')) {
				return send(res, 422, { code: 'validation_error' });
			}
			for (const key of ['desk', 'treatment', 'muted']) if (key in body) source[key] = body[key];
			source.in_paper = true;
			source.changed = true;
			return send(res, 200, {
				source_id: source.id, profile_id: v5Source[1], alias: source.alias,
				desk: source.desk, treatment: source.treatment, muted: source.muted
			});
		}
		if (req.method === 'DELETE') {
			// The account keeps the source; only this paper's link goes away.
			source.in_paper = false;
			source.changed = true;
			res.writeHead(204, { 'cache-control': 'private, no-store' });
			return res.end();
		}
		return send(res, 405, { code: 'method_not_allowed' });
	}
	const v5Memory = url.pathname.match(/^\/v1\/profiles\/([^/]+)\/memory$/);
	if (v5Memory) {
		const paper = v5Papers[v5Memory[1]];
		if (!paper) return send(res, 404, { code: 'not_found' });
		if (req.method === 'GET') return send(res, 200, { ...paper.memory });
		if (req.method === 'DELETE') {
			paper.memory.opened = 0;
			res.writeHead(204, { 'cache-control': 'private, no-store' });
			return res.end();
		}
		return send(res, 405, { code: 'method_not_allowed' });
	}
	const schedule = url.pathname.match(/^\/v1\/profiles\/([^/]+)\/schedule$/);
	if (schedule && schedules[schedule[1]]) {
		const id = schedule[1];
		if (req.method === 'GET') return send(res, 200, schedules[id]);
		if (req.method === 'PUT') {
			const body = await readJson(req);
			const ok =
				body &&
				Array.isArray(body.days) &&
				body.days.length > 0 &&
				/^([01]\d|2[0-3]):[0-5]\d$/.test(body.time ?? '');
			if (!ok) return send(res, 422, { code: 'validation_error' });
			schedules[id] = {
				...schedules[id],
				days: [...new Set(body.days)].sort((a, b) => a - b),
				time: body.time,
				next_compose_at: NEXT_AFTER_PUT
			};
			return send(res, 200, schedules[id]);
		}
	}
	const paperLayoutPath = url.pathname.match(/^\/v1\/profiles\/([^/]+)\/layout$/);
	if (paperLayoutPath && paperLayouts[paperLayoutPath[1]]) {
		const id = paperLayoutPath[1];
		if (req.method === 'GET') return send(res, 200, { layout: paperLayouts[id], presets });
		if (req.method === 'PUT') {
			const body = await readJson(req);
			const sections = body?.layout?.sections;
			if (!Array.isArray(sections) || sections.length === 0) {
				return send(res, 422, { code: 'invalid_layout', errors: [{ field: 'sections', code: 'required' }] });
			}
			const dropped = deadKeys(body.layout);
			if (dropped.length) {
				return send(res, 422, { code: 'invalid_layout', errors: dropped });
			}
			if (sections.some((section) => section.title === 'taken')) {
				return send(res, 422, {
					code: 'invalid_layout',
					errors: [{ field: 'sections[0].pages', code: 'out_of_range' }]
				});
			}
			paperLayouts[id] = body.layout;
			return send(res, 200, { layout: paperLayouts[id], presets });
		}
	}
	const previewRoute = url.pathname.match(/^\/v1\/profiles\/([^/]+)\/editions\/preview$/);
	if (previewRoute && req.method === 'POST') {
		const body = await readJson(req);
		const draft = body && typeof body === 'object' ? body.layout : null;
		if (!draft || !Array.isArray(draft.sections)) return send(res, 422, { code: 'invalid_layout' });
		// The real API validates the draft before composing it, so a key the model
		// dropped is refused here too: a preview that quietly accepted it would hide
		// a draft the save path will reject.
		const dropped = deadKeys(draft);
		if (dropped.length) {
			return send(res, 422, { code: 'invalid_layout', errors: dropped });
		}
		const mode = body.mode ?? 'today';
		if (mode !== 'today' && mode !== 'fullest' && mode !== 'sketch') {
			return send(res, 422, { code: 'invalid_preview_mode' });
		}
		return send(res, 200, previewEdition(draft, mode));
	}
	const picture = url.pathname.match(/^\/v1\/items\/[^/]+\/picture$/);
	if (picture && req.method === 'GET') {
		// The reader's picture route asks for one picture of one of its items (ADR-0090 §4); this
		// stand-in answers every request with one pixel.
		res.writeHead(200, { 'content-type': 'image/png', 'cache-control': 'private' });
		return res.end(PIXEL);
	}
	const planWire = url.pathname.match(/^\/v1\/editions\/([^/]+)\/plan\/wire$/);
	const plan = url.pathname.match(/^\/v1\/editions\/([^/]+)\/plan$/);
	if ((plan || planWire) && req.method === 'GET') {
		// Only the curated edition has a plan, and only one frame was composed: the API
		// answers 404 for the other reader and for a frame that never existed. The wire
		// is projected and split by page (ADR-0197); this stand-in serves its own fixture.
		const editionId = (plan ?? planWire)[1];
		const found = DETAILS[editionId];
		if (!found || !String(found.composer_version ?? '').startsWith('curated/')) {
			return send(res, 404, { code: 'not_found' });
		}
		if ((url.searchParams.get('frame') ?? 'a4') !== 'a4') {
			return send(res, 404, { code: 'not_found' });
		}
		const full = CURATED_PLAN;
		const rawPage = url.searchParams.get('page');
		let document = { ...full, edition_id: editionId, page_count: full.pages.length };
		if (rawPage !== null) {
			const pageN = Number(rawPage);
			const chosen = full.pages.filter((candidate) => candidate.n === pageN);
			if (!chosen.length) return send(res, 404, { code: 'not_found' });
			document = {
				...document,
				pages: chosen,
				reading_order: (full.reading_order ?? []).filter((ref) => ref.page_n === pageN)
			};
		}
		if (planWire) {
			const encoding = url.searchParams.get('encoding') === 'identity' ? 'identity' : 'gzip';
			const bytes =
				encoding === 'gzip' ? gzipSync(Buffer.from(JSON.stringify(document))) : Buffer.from(JSON.stringify(document));
			const etag = `"${createHash('sha256').update(bytes).digest('hex')}"`;
			const headers = {
				'content-type': encoding === 'gzip' ? 'application/octet-stream' : 'application/json; charset=utf-8',
				'cache-control': 'private, max-age=31536000, immutable',
				'x-plan-encoding': encoding,
				etag
			};
			if (req.headers['if-none-match'] === etag) {
				res.writeHead(304, headers);
				return res.end();
			}
			res.writeHead(200, headers);
			return res.end(bytes);
		}
		return send(res, 200, {
			edition_id: editionId,
			frame_id: 'a4',
			schema_version: CURATED_PLAN.schema_version,
			page_plan: document
		});
	}
	const readsRoute = url.pathname.match(/^\/v1\/editions\/([^/]+)\/reads$/);
	if (readsRoute && req.method === 'POST') {
		// `POST /v1/editions/{id}/reads` (ADR-0096 §3c): idempotent by (edition, item), and an
		// edition it does not know is a 404, as the real API answers for another reader's paper.
		if (!DETAILS[readsRoute[1]]) return send(res, 404, { code: 'not_found' });
		const body = await readJson(req);
		if (typeof body?.item_id !== 'string') return send(res, 404, { code: 'not_found' });
		if (!reads.some((read) => read.edition_id === readsRoute[1] && read.item_id === body.item_id)) {
			reads.push({ edition_id: readsRoute[1], item_id: body.item_id });
		}
		res.writeHead(204, { 'cache-control': 'private, no-store' });
		return res.end();
	}
	const actRoute = url.pathname.match(/^\/v1\/editions\/([^/]+)\/reads\/([^/]+)$/);
	if (actRoute && req.method === 'PUT') {
		// `PUT …/reads/{itemId}` (amendment 1 §4.1): one monotonic merge into one row, so the fake
		// merges rather than appends. `__reads` reads the row back, which is what the browser case
		// asserts: depth is the maximum the reader reached, never the last scroll event.
		if (!DETAILS[actRoute[1]]) return send(res, 404, { code: 'not_found' });
		const act = { opened: false, seen: false, passed: false, dismissed: false, depth_bp: 0, ...(await readJson(req)) };
		const found = reads.find((read) => read.edition_id === actRoute[1] && read.item_id === actRoute[2]);
		const row = found ?? { edition_id: actRoute[1], item_id: actRoute[2] };
		if (!found) reads.push(row);
		for (const name of ['opened', 'seen', 'passed', 'dismissed']) if (act[name]) row[name] = true;
		if (typeof act.depth_bp === 'number') row.depth_bp = Math.max(row.depth_bp ?? 0, act.depth_bp);
		res.writeHead(204, { 'cache-control': 'private, no-store' });
		return res.end();
	}
	const forgetRoute = url.pathname.match(/^\/v1\/editions\/([^/]+)\/reads\/([^/]+)$/);
	if (forgetRoute && req.method === 'DELETE') {
		if (!DETAILS[forgetRoute[1]]) return send(res, 404, { code: 'not_found' });
		const kept = reads.filter(
			(read) => !(read.edition_id === forgetRoute[1] && read.item_id === forgetRoute[2])
		);
		reads.length = 0;
		reads.push(...kept);
		res.writeHead(204, { 'cache-control': 'private, no-store' });
		return res.end();
	}
	const detail = url.pathname.match(/^\/v1\/editions\/([^/]+)$/);
	if (detail && req.method === 'GET') {
		const found = DETAILS[detail[1]];
		if (!found) return send(res, 404, { code: 'not_found' });
		const served = detail[1] === CURATED_ID && sessionOf(req) === PINNED_SESSION ? pinnedCuratedDetail() : found;
		return send(res, 200, served);
	}
	if (url.pathname === '/v1/onboarding/catalog' && req.method === 'GET') {
		return send(res, 200, ONBOARDING_CATALOG);
	}
	if (url.pathname === '/v1/onboarding/paper' && req.method === 'GET') {
		// The setup page's first load: the paper already exists, with starters.
		return send(res, 200, { profile_id: PROFILE, name: 'The Daily Tea' });
	}
	if (url.pathname === '/v1/onboarding' && req.method === 'POST') {
		await readJson(req);
		return send(res, 201, { profile_id: PROFILE, job_id: ONBOARDING_JOB });
	}
	const job = url.pathname.match(/^\/v1\/jobs\/(\d+)$/);
	if (job && req.method === 'GET') {
		return send(res, 200, onboardingJobStatus(Number(job[1]), sessionOf(req)));
	}
	return send(res, 404, { code: 'not_found' });
});

// Importable by a test (the fixture round-trip in src/lib/layout/fixture-roundtrip.test.ts)
// without claiming the port; `node tests/fake-api.mjs` still starts the server.
if (process.argv[1] && realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) {
	server.listen(PORT, () => console.log(`fake edition API on :${PORT}`));
}
