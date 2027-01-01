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
 * It also answers `GET`/`PUT /v1/papers/{id}/schedule` (TASK-U0003) from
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
import { FIXTURES, PLACED_PLAN } from '../src/lib/server/fixtures.ts';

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
// why: the remove-confirm e2e needs a non-last row across two source groups · docs/testing-visibility.md
export const REMOVE_PROFILE = '00000000-0000-4000-8000-00000000000c';
/** Papers of their own for the two other specs that WRITE a layout: parallel
 *  files cannot reset one another's paper mid-test (TASK-DK0098). */
export const WORKSPACE_PROFILE = '00000000-0000-4000-8000-000000000009';
export const PREVIEW_PROFILE = '00000000-0000-4000-8000-00000000000a';
// why: a paper saved before tags replaced item kinds carries feed.types; the preview must not send it · docs/product.md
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
		quality: {
			tier: 'bronze',
			unmet: [{ code: 'state_roundtrip', statement: 'keeps state between fetches' }],
			capability: "Plugins run as the host worker's code: SDK-only imports, no DB, operator-installed; ctx.http is the supported network seam, but a plugin can still send fetched data to a third party; Tea does not sandbox or isolate plugin code from the worker."
		},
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
		days: [1, 2, 3, 4, 5, 7],
		time: '06:30',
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
const PASSAGE_OLD = '66666666-6666-4666-8666-666666666666';
const PASSAGE_NEW = '77777777-7777-4777-8777-777777777777';
const OTHER_VERSION = '88888888-8888-4888-8888-888888888888';
const PASSAGE_PROFILE = '00000000-0000-4000-8000-00000000000c';
const PASSAGE_ID = '10000000-0000-4000-8000-000000000004';
const PASSAGE_OLD_BODY = [
	{ kind: 'paragraph', text: 'The harbour board met on Tuesday. The harbour board met again.' },
	{ kind: 'list', ordered: false, items: ['First step', 'Second step'] },
	{ kind: 'paragraph', text: 'A note \u{1f642} follows the tide.' },
	{ kind: 'heading', level: 2, text: 'Why the ebb' }
];
const PASSAGE_NEW_BODY = [{ kind: 'paragraph', text: 'Corrected wording after the meeting.' }];
const OTHER_BODY = [{ kind: 'paragraph', text: 'The harbour board met on Tuesday.' }];
const latestVersions = new Map([['town-article', NEW_VERSION], ['river-article', RIVER_VERSION], ['forest-article', FOREST_VERSION], ['wetland-article', WETLAND_VERSION], ['passage-article', PASSAGE_NEW], ['other-article', OTHER_VERSION]]);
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
	[WETLAND_VERSION, { ...savedVersion(WETLAND_VERSION, [{ kind: 'paragraph', text: 'Wetland ecosystem recovery supports wildlife.' }]), item_id: 'wetland-article', title: 'Wetland recovery' }],
	[PASSAGE_OLD, { ...savedVersion(PASSAGE_OLD, PASSAGE_OLD_BODY), item_id: 'passage-article', title: 'Passage return story' }],
	[PASSAGE_NEW, { ...savedVersion(PASSAGE_NEW, PASSAGE_NEW_BODY), item_id: 'passage-article', title: 'Passage return story' }],
	[OTHER_VERSION, { ...savedVersion(OTHER_VERSION, OTHER_BODY), item_id: 'other-article', title: 'Other desk story' }]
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
	frames: [
		{ frame_id: 'a4', min_width_px: 700 },
		{ frame_id: 'phone', min_width_px: 0 }
	],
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
 * The v5 settings fixture (ADR-0126). One paper, in memory: a treatment or
 * desk write changes this paper's row only, and Forget changes this reader's
 * opens on this paper only. Only this id resolves; every other paper is a 404,
 * as it is in the API. `__layout-reset` restores the whole fixture.
 */
const V5_ROOMS = ['less', 'usual', 'more'];
const v5BaseDesks = () => [
	{ desk_id: 'news', name: 'News', room: 'usual', hidden: false, position: null, parent: null, default_hidden: false, stated: false },
	{ desk_id: 'science', name: 'Science', room: 'usual', hidden: false, position: null, parent: 'news', default_hidden: false, stated: false },
	{ desk_id: 'world', name: 'World', room: 'usual', hidden: false, position: null, parent: null, default_hidden: false, stated: false }
];
const v5Paper = () => ({
	memory: { placed: 41, opened: 6, editions: 14 },
	deskChoices: {},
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
			kinds: ['article'], tags: ['local'], health: 'ok',
			failing: false, quiet: false, changed: false
		},
		{
			id: '30000000-0000-4000-8000-000000000004',
			name: 'Field Notes Weekly', alias: 'field-notes', in_paper: true,
			desk: 'science', treatment: 'always_feature', muted: false,
			kinds: ['article'], tags: ['science'], health: 'ok',
			failing: false, quiet: false, changed: false
		},
		{
			id: '30000000-0000-4000-8000-000000000005',
			name: 'The Quiet Lab', alias: 'quiet-lab', in_paper: true,
			desk: 'science', treatment: null, muted: false,
			kinds: ['article'], tags: [], health: 'failing',
			failing: true, quiet: false, changed: true
		},
		{
			id: '30000000-0000-4000-8000-000000000006',
			name: 'Meridian Wire', alias: 'meridian', in_paper: true,
			desk: 'world', treatment: null, muted: false,
			kinds: ['newsletter'], tags: ['news'], health: 'ok',
			failing: false, quiet: false, changed: false
		},
		{
			id: '30000000-0000-4000-8000-000000000007',
			name: 'Studio Notes', alias: 'studio-notes', in_paper: true,
			desk: 'news', treatment: null, muted: true,
			kinds: ['video'], tags: ['film'], health: 'ok',
			failing: false, quiet: false, changed: false
		},
		{
			id: '30000000-0000-4000-8000-000000000008',
			name: 'Night Frequency', alias: 'night-frequency', in_paper: true,
			desk: 'science', treatment: 'list_only', muted: false,
			kinds: ['podcast'], tags: [], health: 'ok',
			failing: false, quiet: false, changed: false
		},
		{
			id: '30000000-0000-4000-8000-000000000009',
			name: 'Slow Harbour', alias: 'slow-harbour', in_paper: true,
			desk: null, treatment: null, muted: false,
			kinds: ['newsletter'], tags: ['local'], health: 'ok',
			failing: false, quiet: false, changed: false
		},
		{
			id: '30000000-0000-4000-8000-00000000000a',
			name: 'Paper Trail', alias: 'paper-trail', in_paper: false,
			desk: null, treatment: null, muted: false,
			kinds: ['video'], tags: ['film'], health: 'ok',
			failing: false, quiet: false, changed: false
		}
	]
});
const v5Papers = { [V5_PROFILE]: v5Paper(), [TAGS_PROFILE]: v5Paper() };

function v5LibraryPage(paper, url) {
	const all = url.searchParams.get('all_sources') === 'true';
	const q = (url.searchParams.get('q') ?? '').toLowerCase();
	const limit = Math.min(100, Math.max(1, Number(url.searchParams.get('limit') ?? 100) || 100));
	const afterName = (url.searchParams.get('after_name') ?? '').toLowerCase();
	const afterId = url.searchParams.get('after_id') ?? '';
	const inScope = paper.sources.filter((source) => all || source.in_paper);
	const matched = inScope.filter((source) => !q || [source.name, source.alias, ...source.kinds, ...source.tags]
		.some((value) => (value ?? '').toLowerCase().includes(q)));
	const count = (key) => matched.filter((source) => key(source)).length;
	const sorted = [...matched].sort((a, b) => {
		const an = a.name.toLowerCase(), bn = b.name.toLowerCase();
		return an === bn ? (a.id < b.id ? -1 : 1) : an < bn ? -1 : 1;
	});
	const after = afterName
		? sorted.filter((source) => { const n = source.name.toLowerCase(); return n > afterName || (n === afterName && source.id > afterId); })
		: sorted;
	const pageItems = after.slice(0, limit);
	const next = after.length > limit ? pageItems[pageItems.length - 1] : null;
	return {
		items: pageItems.map((source) => ({ ...source, kinds: [...source.kinds], tags: [...source.tags] })),
		total: matched.length,
		next_name: next ? next.name.toLowerCase() : null,
		next_id: next ? next.id : null,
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
	[REMOVE_PROFILE]: [
		{ id: '51000000-0000-4000-8000-000000000001', alias: 'platformer', name: 'Platformer', plugin_id: 'substack', feed_url: 'https://platformer.example/feed', health: 'ok', tags: ['substack'], channels: ['technology'] },
		{ id: '51000000-0000-4000-8000-000000000002', alias: 'velvetnoise', name: 'Velvet Noise by Maja', plugin_id: 'substack', feed_url: 'https://velvet.example/feed', health: 'ok', tags: ['substack'], channels: ['writing'] },
		{ id: '51000000-0000-4000-8000-000000000003', alias: 'news-space', name: 'Space exploration', plugin_id: 'google_news', feed_url: 'https://space.example/feed', health: 'ok', tags: ['news'], channels: [] },
		{ id: '51000000-0000-4000-8000-000000000004', alias: 'the-verge', name: 'The Verge', plugin_id: 'google_news', feed_url: 'https://verge.example/feed', health: 'ok', tags: ['news'], channels: [] },
		{ id: '51000000-0000-4000-8000-000000000005', alias: 'smitten-kitchen', name: 'Smitten Kitchen', plugin_id: 'web_recipe', feed_url: 'https://smitten.example/feed', health: 'ok', tags: ['recipe'], channels: [] }
	],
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



const DETAILS = {
	'10000000-0000-4000-8000-000000000002': {
		id: '10000000-0000-4000-8000-000000000002',
		paper_id: PROFILE,
		number: 2,
		composed_at: '2026-10-13T10:02:00+00:00',
		status: 'ready',
		frozen_layout: layout,
		quiet_sections: [{ section_key: 'latest', title: 'Latest', empty: 'Nothing else in this window.' }],
		// why: the quiet section note is the same line the composer charged · docs/composition-engine.md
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
		paper_id: PROFILE,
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
	local_date: d.composed_at.slice(0, 10),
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
export const CURATED_DETAIL = DETAILS[CURATED_ID];

const passagePalette = CURATED_PLAN.palette;
const passageText = (itemId, groupId, lines, over = {}) => ({
	type: 'text', role: 'body', item_id: itemId, group_id: groupId,
	x_px: 40, y_px: 80, w_px: 702, h_px: 24 * lines.length,
	cut: 'newsreader-400-opsz16', size_px: 17, line_px: 24,
	lines: lines.map((text) => ({ text, width_px: Math.min(680, text.length * 8) })),
	...over
});
const passageRows = (itemId, groupId, lines) => ({
	type: 'rows', role: 'row', item_id: itemId, group_id: groupId,
	x_px: 40, y_px: 180, w_px: 702, h_px: 24 * lines.length,
	cut: 'newsreader-400-opsz16', size_px: 17, line_px: 24,
	lines: lines.map((text) => ({ text, width_px: Math.min(680, text.length * 8) }))
});
const passageHeading = passageText('passage-article', 'body:2', ['Why the ebb'], { role: 'heading', y_px: 40, h_px: 40, size_px: 28, line_px: 40 });
const passagePlan = (frameId, pages) => ({
	schema_version: CURATED_PLAN.schema_version,
	edition_id: PASSAGE_ID,
	frame_id: frameId,
	palette: passagePalette,
	print_palette: CURATED_PLAN.print_palette,
	page_count: pages.length,
	pages: pages.map((primitives, index) => ({
		n: index + 1,
		role: 'body',
		primitives,
		blocks: []
	}))
});
const PASSAGE_PLANS = {
	a4: passagePlan('a4', [
		[
			passageHeading,
			passageText('passage-article', 'body:0', ['he harbour board met on', 'Tuesday. The harbour board'], { initial_text: 'T', initial_lines: 3 }),
			passageRows('passage-article', 'body:1', ['First step', 'Second step'])
		],
		[
			passageText('passage-article', 'body:0', ['met again.']),
			passageText('passage-article', 'body:2', ['A note ? follows the tide.'])
		],
		[
			passageText('other-article', 'body:0', ['The harbour board met on', 'Tuesday.'])
		]
	]),
	phone: passagePlan('phone', [
		[
			passageHeading,
			passageText('other-article', 'body:0', ['The harbour board met on', 'Tuesday.'])
		],
		[
			passageText('passage-article', 'body:0', ['he harbour board met', 'on Tuesday. The harbour', 'board met again.'], { initial_text: 'T', initial_lines: 3 })
		]
	])
};
DETAILS[PASSAGE_ID] = {
	...DETAILS['10000000-0000-4000-8000-000000000002'],
	id: PASSAGE_ID,
	paper_id: PASSAGE_PROFILE,
	number: 1,
	composer_version: 'curated/1',
	frozen_layout: layout,
	items: [
		{
			section_key: 'front',
			position: 0,
			type: 'article',
			item_id: 'passage-article',
			item_version_id: PASSAGE_OLD,
			title: 'Passage return story',
			url: null,
			published_at: '2026-11-13T07:00:00+00:00',
			source: 'Town Gazette',
			reasons: [{ kind: 'limit', code: 'printed', params: { section: 'front' } }]
		},
		{
			section_key: 'culture',
			position: 0,
			type: 'article',
			item_id: 'other-article',
			item_version_id: OTHER_VERSION,
			title: 'Other desk story',
			url: null,
			published_at: '2026-11-13T07:00:00+00:00',
			source: 'Field Notes',
			reasons: [{ kind: 'limit', code: 'printed', params: { section: 'culture' } }]
		}
	],
	page_count: 3,
	plan_index_rows: null
};

const FRAMES_PROFILE = '00000000-0000-4000-8000-00000000000d';
const FRAMES_ID = '10000000-0000-4000-8000-000000000005';
const FRAMES_ROUNDTRIP = 'story-roundtrip';
const FRAMES_EDITION_ITEM = 'story-edition';
const FRAMES_EDITION_TEXT = {
	a4: new Set([1, 3, 4, 26]),
	phone: new Set([1, 3, 4, 5, 6, 43])
};
const FRAMES_EDITION_BLOCKS = {
	a4: new Set([3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 16, 17]),
	phone: new Set([3, 4, 5, 6, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 24, 25, 26, 28, 29, 30, 31, 32, 33])
};
const FRAMES_MORE = { a4: new Set([27]), phone: new Set([47]) };
const FRAMES_PICTURE_ONLY = { a4: new Set(), phone: new Set([23]) };
const framePage = (frameId, n, ids, options = {}) => ({
	n,
	role: 'body',
	...(options.more ? { section: 'more' } : {}),
	primitives: [
		...ids.concat(options.editionText ? [FRAMES_EDITION_ITEM] : []).map((itemId, index) => ({
			type: 'text',
			role: 'body',
			item_id: itemId,
			group_id: 'body:' + index,
			x_px: 24,
			y_px: 48 + index * 72,
			w_px: frameId === 'phone' ? 342 : 746,
			h_px: 40,
			cut: 'newsreader-400-opsz16',
			size_px: 17,
			line_px: 24,
			lines: [{ text: frameId + ':' + n + ':' + itemId, width_px: 200 }]
		})),
		...(options.pictureOnly ? [{
			type: 'picture',
			role: 'picture',
			item_id: FRAMES_ROUNDTRIP,
			group_id: 'exhibit:story',
			x_px: 24,
			y_px: 72,
			w_px: frameId === 'phone' ? 342 : 746,
			h_px: 160
		}] : [])
	],
	blocks: options.editionBlocks
		? [{ item_id: FRAMES_EDITION_ITEM, group_id: 'body:' + n, part: 1, of_parts: 1 }]
		: []
});
const framePlan = (frameId, storyGroups) => ({
	schema_version: CURATED_PLAN.schema_version,
	edition_id: FRAMES_ID,
	frame_id: frameId,
	palette: passagePalette,
	print_palette: CURATED_PLAN.print_palette,
	page_count: storyGroups.length,
	pages: storyGroups.map((ids, index) => {
		const n = index + 1;
		return framePage(frameId, n, ids, {
			more: FRAMES_MORE[frameId].has(n),
			editionText: FRAMES_EDITION_TEXT[frameId].has(n),
			editionBlocks: FRAMES_EDITION_BLOCKS[frameId].has(n),
			pictureOnly: FRAMES_PICTURE_ONLY[frameId].has(n)
		});
	})
});
const FRAMES_A4_GROUPS = [
	['story-1'],
	['story-2a', 'story-2b', 'story-2c'],
	['story-3'],
	['story-4'],
	['story-5'],
	['story-6'],
	['story-7'],
	['story-8'],
	['story-9'],
	['story-10'],
	['story-11'],
	['story-12'],
	['story-roundtrip'],
	['story-roundtrip'],
	['a4-page-15'],
	['a4-page-16'],
	['a4-page-17'],
	['story-round-1', 'story-round-2', 'story-round-3', 'story-round-4', 'story-round-5'],
	['a4-page-19'],
	['a4-page-20'],
	['a4-page-21'],
	['a4-page-22'],
	['a4-page-23'],
	['a4-page-24'],
	['a4-page-25'],
	['a4-page-26'],
	['story-roundtrip'],
	['a4-page-28'],
	['a4-page-29'],
	['a4-page-30'],
	['a4-page-31'],
	['a4-page-32']
];
const FRAMES_PHONE_GROUPS = [
	['story-1'],
	['story-2a'],
	['story-2b', 'story-2c'],
	['story-3'],
	['story-3'],
	['story-4'],
	['story-4'],
	['story-5'],
	['story-5'],
	['story-6'],
	['story-6'],
	['story-7'],
	['story-7'],
	['story-8'],
	['story-8'],
	['story-9'],
	['story-9'],
	['story-10'],
	['story-11'],
	['story-12'],
	['phone-page-21'],
	['phone-page-22'],
	[],
	['story-roundtrip'],
	['story-roundtrip'],
	['story-roundtrip'],
	['phone-page-27'],
	['phone-page-28'],
	['phone-page-29'],
	['phone-page-30'],
	['phone-page-31'],
	['phone-page-32'],
	['phone-page-33'],
	['story-round-1', 'story-round-2', 'story-round-3', 'story-round-4', 'story-round-5'],
	['phone-page-35'],
	['phone-page-36'],
	['phone-page-37'],
	['phone-page-38'],
	['phone-page-39'],
	['phone-page-40'],
	['phone-page-41'],
	['phone-page-42'],
	['phone-page-43'],
	['phone-page-44'],
	['phone-page-45'],
	['phone-page-46'],
	['story-roundtrip'],
	['phone-page-48'],
	['phone-page-49'],
	['phone-page-50'],
	['phone-page-51'],
	['phone-page-52'],
	['phone-page-53'],
	['phone-page-54'],
	['phone-page-55'],
	['phone-page-56'],
	['phone-page-57']
];
const FRAME_PLANS = {
	a4: framePlan('a4', FRAMES_A4_GROUPS),
	phone: framePlan('phone', FRAMES_PHONE_GROUPS)
};
DETAILS[FRAMES_ID] = {
	...DETAILS[PASSAGE_ID],
	id: FRAMES_ID,
	paper_id: FRAMES_PROFILE,
	number: 1,
	composer_version: 'curated/1',
	frozen_layout: layout,
	items: [],
	page_count: FRAMES_A4_GROUPS.length,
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
		paper_id: slug,
		number: edition.number,
		composed_at: edition.composedAt ?? `${edition.localDate}T10:00:00Z`,
		status: edition.status,
		frozen_layout: {
			...edition.layout,
			...(edition.frames
				? {
						frames: edition.frames.map((frame) => ({
							frame_id: frame.frameId,
							min_width_px: frame.minWidthPx
						}))
					}
				: {})
		},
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
			// The schedule is settings too, and a spec that saves one must not
			// change what another file reads next (TASK-DK0108).
			if (schedules[id]) schedules[id] = defaultSchedule();
			if (v5Papers[id]) v5Papers[id] = v5Paper();
		}
		return send(res, 200, { reset: ids });
	}
	if (url.pathname === '/__seed-scale' && req.method === 'POST') {
		const count = Math.min(5000, Math.max(0, Number(url.searchParams.get('count') ?? 0) || 0));
		const paper = v5Papers[V5_PROFILE];
		const desks = ['news', 'science', 'world', null];
		const kinds = [['article'], ['video'], ['newsletter'], ['podcast']];
		const tags = [['local'], ['film'], ['science'], []];
		paper.sources = Array.from({ length: count }, (_, i) => ({
			id: `scale-${i}`,
			name: `Scale Source ${String(i).padStart(4, '0')}`,
			alias: `scale-${i}`,
			in_paper: true,
			desk: desks[i % desks.length],
			treatment: null, muted: false,
			kinds: kinds[i % kinds.length], tags: tags[i % tags.length],
			health: 'ok', failing: false, quiet: false, changed: false
		}));
		return send(res, 200, { seeded: count });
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
			if (!body || !('location' in body) || !['F', 'C'].includes(body.unit) || !['manual', 'device'].includes(body.mode) || (body.location === null && body.mode !== 'manual')) return send(res, 422, { code: 'validation_error' });
			db.weatherPreferences.set(account, body);
		}
		if (req.method === 'GET' || req.method === 'PUT') return send(res, 200, {
			user_id: account, write_token,
			saved: db.weatherPreferences.has(account),
			preferences: db.weatherPreferences.get(account) ?? { location: null, unit: 'F', mode: 'manual' }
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
			db.preferences.set(user_id, body);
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
	if (url.pathname === '/v1/extensions') {
		return send(res, 200, [{
			id: 'rss',
			name: 'RSS / Atom feed',
			version: '1.0.0',
			owner: 'The Daily Tea',
			license: 'AGPL-3.0-or-later',
			compatibility: 'plugin sdk >=1.0,<2.0',
			description: 'Follow any RSS or Atom feed.',
			preview: null,
			capabilities: [{
				id: 'rss.source',
				kind: 'source',
				contract: 'source-plugin@1',
				entry: 'fetch',
				assets: [],
				permissions: ['network'],
				trust_tier: 'operator_code',
				install_policy: 'operator_only',
				status: 'enabled',
				used_by: ['Popup test paper']
			}]
		}]);
	}
	if (url.pathname === '/v1/papers/default') return send(res, 200, { id: PROFILE, name: 'Popup test paper' });
	const paper = url.pathname.match(/^\/v1\/papers\/([^/]+)$/);
	if (paper && req.method === 'GET') {
		const id = paper[1];
		if (![PROFILE, TAGS_PROFILE, OUTLINE_PROFILE, PAGE_PROFILE, WORKSPACE_PROFILE, PREVIEW_PROFILE, LEGACY_PROFILE, V5_PROFILE].includes(id) && !paperSources[id]) return send(res, 404, { code: 'not_found' });
		return send(res, 200, { id, name: id === V5_PROFILE ? 'After Hours' : 'Popup test paper' });
	}
	const settingsSearch = url.pathname.match(/^\/v1\/papers\/([^/]+)\/settings\/(sources(?:\/lookup)?|tags|coverage)$/);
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
	const paperSourceList = url.pathname.match(/^\/v1\/papers\/([^/]+)\/sources$/);
	if (paperSourceList && paperSources[paperSourceList[1]]) return send(res, 200, paperSources[paperSourceList[1]]);
	const anySources = url.pathname.match(/^\/v1\/papers\/([^/]+)\/sources$/);
	if (anySources && [PROFILE, TAGS_PROFILE, OUTLINE_PROFILE, PAGE_PROFILE, WORKSPACE_PROFILE, PREVIEW_PROFILE, LEGACY_PROFILE].includes(anySources[1])) return send(res, 200,
		[
			...Object.values(sourceSettings).map((source) => ({ id: source.id, alias: source.name, name: source.name, plugin_id: source.plugin_id, health: source.health, tags: source.tags, channels: source.channels })),
			// Sources a connected Spotify account added in this session (ADR-0118).
			...(anySources[1] === PROFILE ? connectionsFor(req).sources : [])
		]);
	if (url.pathname === '/v1/onboarding/catalog') return send(res, 200, [
		{ alias: 'platformer', name: 'Platformer', plugin_id: 'substack', genre: 'technology', description: 'Technology and the platforms that shape it.', feed_url: 'https://platformer.news/feed' },
		{ alias: 'doomberg', name: 'Doomberg', plugin_id: 'substack', genre: 'finance', description: 'Energy, markets and geopolitics, explained plainly.', feed_url: 'https://newsletter.doomberg.com/feed' }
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
				paper_id: PROFILE,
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
			paper_id: PROFILE,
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
		const v5SourceMatch = Object.values(v5Papers).flatMap((one) => one.sources).find((entry) => entry.id === oneTags[1]);
		const source = sourceSettings[oneTags[1]] ?? Object.values(paperSources).flat().find((entry) => entry.id === oneTags[1]) ?? v5SourceMatch;
		if (!source) return send(res, 404, { code: 'not_found' });
		if (!Array.isArray(body?.tags) || body.tags.some((tag) => typeof tag !== 'string')) {
			return send(res, 422, { code: 'validation_error' });
		}
		const next = [...new Set(body.tags.map((tag) => tag.trim()).filter(Boolean))];
		if (next.length > 12) return send(res, 422, { code: 'too_many_channels' });
		if (next.some((tag) => tag.length > 40)) return send(res, 422, { code: 'invalid_channel' });
		source.channels = next;
		source.tags = v5SourceMatch ? [...next] : [...(source.tags ?? []).filter((tag) => tag.toLowerCase() === 'substack'), ...next];
		// The real API answers with the reader's channels, not the markers.
		return send(res, 200, { source_id: source.id, channels: next });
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
	const list = url.pathname.match(/^\/v1\/papers\/([^/]+)\/editions$/);
	// The reader's open path resolves its edition by number (read-path-1).
	const byNumber = url.pathname.match(/^\/v1\/papers\/([^/]+)\/editions\/by-number\/(\d+)$/);
	if (byNumber && req.method === 'GET') {
		const rows = Object.values(DETAILS)
			.filter((detail) => detail?.paper_id === byNumber[1])
			.map(summary)
			.sort((a, b) => b.number - a.number);
		const number = Number(byNumber[2]);
		const edition = rows.find((row) => row.number === number);
		if (!edition) return send(res, 404, { code: 'not_found' });
		const rawLimit = url.searchParams.get('limit');
		const limit = rawLimit === null ? 100 : Number(rawLimit);
		if (!Number.isInteger(limit) || limit < 1 || limit > 100) {
			return send(res, 422, {
				type: 'about:blank',
				title: 'Validation error',
				status: 422,
				code: 'validation_error',
				detail: 'request body is not valid',
				errors: [{ field: 'limit', code: 'invalid' }]
			});
		}
		const older = rows.filter((row) => row.number < number).sort((a, b) => b.number - a.number);
		const newer = rows.filter((row) => row.number > number).sort((a, b) => a.number - b.number);
		const recent = rows.slice(0, limit);
		return send(res, 200, {
			edition,
			previous: older[0] ?? null,
			next: newer[0] ?? null,
			recent,
			has_more: recent.length === limit
		});
	}
	if (list && req.method === 'POST') {
		// "Generate my paper": a fresh job id per press, so the tick fixture gives
		// it two `running` polls and then success, like a real compose.
		if (list[1] !== PROFILE) return send(res, 404, { code: 'not_found' });
		return send(res, 201, { job_id: ++generatedJobId });
	}
	if (list && req.method === 'GET') {
		// The v5 loader asks for one edition's number, not a cursor page.
		if (v5Papers[list[1]]) return send(res, 200, [{ number: v5Papers[list[1]].memory.editions }]);
		if (FIXTURE_DETAILS[list[1]]) return send(res, 200, { items: [summary(FIXTURE_DETAILS[list[1]])], next_cursor: null });
		if (list[1] !== PROFILE) return send(res, 404, { code: 'not_found' });
		const page = PAGES[url.searchParams.get('cursor') ?? ''];
		return page ? send(res, 200, page) : send(res, 400, { code: 'invalid_cursor' });
	}
	// TASK-U0004: a session cookie `status-<code>` picks the paper's status, so
	// each case seeds its own without shared state. Anything else is on track.
	const statusBody = (req) => {
		const scenario = /^status-(.+)$/.exec(sessionOf(req) ?? '')?.[1] ?? null;
		const reasons = {
			running_late: { code: 'running_late', params: { slot: '2026-11-06T07:00:00+00:00' } },
			press_stopped: { code: 'press_stopped', params: {} },
			edition_failed: { code: 'edition_failed', params: { next_compose_at: '2026-11-09T07:00:00+00:00' } },
			unavailable: { code: 'unavailable', params: { ref: 'dead:42' } }
		};
		const status = reasons[scenario] ? { kind: 'paper_status', ...reasons[scenario] } : null;
		const notes = scenario === 'catchup'
			? [{ kind: 'edition_note', code: 'catchup', params: { edition_number: 3, composed_at: '2026-11-06T09:12:00+00:00' } }]
			: [];
		return { status, notes };
	};
	const paperStatus = url.pathname.match(/^\/v1\/papers\/([^/]+)\/status$/);
	if (paperStatus && req.method === 'GET') {
		return send(res, 200, statusBody(req));
	}
	const home = url.pathname.match(/^\/v1\/papers\/([^/]+)\/home$/);
	if (home && req.method === 'GET') {
		if (home[1] !== PROFILE) return send(res, 404, { code: 'not_found' });
		const latest = summary(DETAILS[CURATED_ID]);
		return send(res, 200, {
			paper: {
				id: PROFILE,
				name: 'Popup test paper',
				timezone: 'America/New_York',
				as_of: '2026-10-13T10:30:00Z',
				today: '2026-10-13'
			},
			latest,
			counts: { fresh: 2, quiet: 0 },
			status: statusBody(req)
		});
	}
	const v5DesksRoute = url.pathname.match(/^\/v1\/papers\/([^/]+)\/desks$/);
	if (v5DesksRoute) {
		const paper = v5Papers[v5DesksRoute[1]];
		if (!paper) return send(res, 404, { code: 'not_found' });
		if (req.method === 'PUT') {
			const body = await readJson(req);
			const choices = Array.isArray(body?.desks) ? body.desks : null;
			if (!choices) return send(res, 422, { code: 'validation_error' });
			paper.deskChoices = {};
			for (const choice of choices) {
				if (choice && typeof choice.desk_id === 'string') paper.deskChoices[choice.desk_id] = choice;
			}
		} else if (req.method !== 'GET') {
			return send(res, 405, { code: 'method_not_allowed' });
		}
		const desks = v5BaseDesks().map((row) => {
			const choice = paper.deskChoices?.[row.desk_id];
			return choice ? { ...row, room: choice.room ?? row.room, hidden: choice.hidden ?? row.hidden, position: choice.position ?? null, stated: true, cloth: choice.cloth ?? null } : { ...row, cloth: null };
		});
		for (const choice of Object.values(paper.deskChoices ?? {})) {
			if (!v5BaseDesks().some((row) => row.desk_id === choice.desk_id)) {
				desks.push({
					desk_id: choice.desk_id, name: choice.name ?? choice.desk_id,
					room: choice.room ?? 'usual', hidden: choice.hidden ?? false,
					position: choice.position ?? null, parent: choice.parent_desk_id ?? null,
					default_hidden: false, stated: true, cloth: choice.cloth ?? null
				});
			}
		}
		return send(res, 200, { rooms: V5_ROOMS, desks });
	}
	const v5Library = url.pathname.match(/^\/v1\/papers\/([^/]+)\/library\/sources$/);
	if (v5Library) {
		const paper = v5Papers[v5Library[1]];
		if (!paper) return send(res, 404, { code: 'not_found' });
		if (req.method === 'GET') return send(res, 200, v5LibraryPage(paper, url));
		return send(res, 405, { code: 'method_not_allowed' });
	}
	const v5Source = url.pathname.match(/^\/v1\/papers\/([^/]+)\/sources\/([^/]+)$/);
	if (v5Source) {
		const paper = v5Papers[v5Source[1]];
		if (!paper) return send(res, 404, { code: 'not_found' });
		const source = paper.sources.find((one) => one.id === v5Source[2]);
		if (!source) return send(res, 404, { code: 'not_found' });
		if (req.method === 'PUT') {
			if (!source.in_paper) return send(res, 404, { code: 'not_found' });
			const body = await readJson(req);
			if (!body || typeof body !== 'object' ||
				('desk' in body && body.desk !== null && typeof body.desk !== 'string') ||
				('treatment' in body && !['always_feature', 'list_only', null].includes(body.treatment)) ||
				('muted' in body && typeof body.muted !== 'boolean')) {
				return send(res, 422, { code: 'validation_error' });
			}
			for (const key of ['desk', 'treatment', 'muted']) if (key in body) source[key] = body[key];
			source.changed = true;
			return send(res, 200, {
				source_id: source.id, paper_id: v5Source[1], alias: source.alias,
				desk: source.desk, treatment: source.treatment, muted: source.muted
			});
		}
		if (req.method === 'POST') {
			const body = (await readJson(req)) ?? {};
			const queryAlias = new URL(req.url ?? '/', 'http://localhost').searchParams.get('alias');
			if (typeof body !== 'object' ||
				('alias' in body && body.alias !== null && typeof body.alias !== 'string') ||
				('desk' in body && body.desk !== null && typeof body.desk !== 'string') ||
				('treatment' in body && !['always_feature', 'list_only', null].includes(body.treatment)) ||
				('muted' in body && typeof body.muted !== 'boolean')) {
				return send(res, 422, { code: 'validation_error' });
			}
			const alias = queryAlias || (typeof body.alias === 'string' ? body.alias : '');
			if (alias) source.alias = alias;
			for (const key of ['desk', 'treatment', 'muted']) if (key in body) source[key] = body[key];
			source.in_paper = true;
			source.changed = true;
			return send(res, 200, {
				source_id: source.id, paper_id: v5Source[1], alias: source.alias,
				desk: source.desk, treatment: source.treatment, muted: source.muted
			});
		}
		if (req.method === 'DELETE') {
			if (!source.in_paper) return send(res, 404, { code: 'not_found' });
			// The account keeps the source; only this paper's link goes away.
			source.in_paper = false;
			source.changed = true;
			res.writeHead(204, { 'cache-control': 'private, no-store' });
			return res.end();
		}
		return send(res, 405, { code: 'method_not_allowed' });
	}
	const v5Memory = url.pathname.match(/^\/v1\/papers\/([^/]+)\/memory$/);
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
	const schedule = url.pathname.match(/^\/v1\/papers\/([^/]+)\/schedule$/);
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
		const fixturePlan = editionId === FIXTURE_DETAILS.placed.id ? PLACED_PLAN : null;
		if (!found || (!String(found.composer_version ?? '').startsWith('curated/') && !fixturePlan)) {
			return send(res, 404, { code: 'not_found' });
		}
		const frameId = url.searchParams.get('frame') ?? 'a4';
		const full = editionId === FRAMES_ID
			? FRAME_PLANS[frameId]
			: editionId === PASSAGE_ID
			? PASSAGE_PLANS[frameId]
			: editionId === CURATED_ID
				? frameId === 'a4' ? CURATED_PLAN : null
				: fixturePlan && frameId === 'a4' ? fixturePlan : null;
		if (!full) return send(res, 404, { code: 'not_found' });
		const rawPage = url.searchParams.get('page');
		let document = { ...full, edition_id: editionId, frame_id: frameId, page_count: full.pages.length };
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
				'content-type': encoding === 'gzip' ? 'application/gzip' : 'application/json; charset=utf-8',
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
			frame_id: frameId,
			schema_version: full.schema_version,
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
		return send(res, 200, { paper_id: PROFILE, name: 'The Daily Tea' });
	}
	if (url.pathname === '/v1/onboarding' && req.method === 'POST') {
		await readJson(req);
		return send(res, 201, { paper_id: PROFILE, job_id: ONBOARDING_JOB });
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
