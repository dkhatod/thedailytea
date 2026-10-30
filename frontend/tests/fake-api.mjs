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

const PORT = Number(process.env.FAKE_API_PORT ?? 4180);
export const PROFILE = '00000000-0000-4000-8000-000000000001';
export const SETTINGS_PROFILE = '00000000-0000-4000-8000-000000000002';

// Separate mutable settings for enhanced and native form submissions.
const sourceSettings = Object.fromEntries(
	['30000000-0000-4000-8000-000000000001', '30000000-0000-4000-8000-000000000002'].map((id) => [id, {
		id,
		name: 'Settings test source',
		plugin_id: 'test.feed',
		tags: ['test'],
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
	}
};
// What a PUT answers with: Saturday 2026-10-17 09:30 in New York.
const NEXT_AFTER_PUT = '2026-10-17T13:30:00Z';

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

const DETAILS = {
	'10000000-0000-4000-8000-000000000002': {
		id: '10000000-0000-4000-8000-000000000002',
		profile_id: PROFILE,
		number: 2,
		composed_at: '2026-10-13T10:02:00+00:00',
		status: 'ready',
		frozen_layout: layout,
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

const PAGES = {
	'': { items: [summary(DETAILS['10000000-0000-4000-8000-000000000002'])], next_cursor: 'page2' },
	page2: { items: [summary(DETAILS['10000000-0000-4000-8000-000000000001'])], next_cursor: null }
};

function send(res, status, body) {
	res.writeHead(status, { 'content-type': 'application/json' });
	res.end(JSON.stringify(body));
}

// Per-session state keeps profile browser cases independent of archive/home.
const accounts = new Map();
const server = http.createServer(async (req, res) => {
	const url = new URL(req.url ?? '/', 'http://localhost');
	if (url.pathname === '/healthz') return send(res, 200, { status: 'ok' });
	if (!(req.headers.cookie ?? '').includes('tdt_session=')) {
		return send(res, 401, { code: 'authentication_required' });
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
	if (url.pathname === '/v1/profiles/default') return send(res, 200, { id: PROFILE, name: 'Popup test paper' });
	if (url.pathname === `/v1/profiles/${PROFILE}/sources`) return send(res, 200,
		Object.values(sourceSettings).map((source) => ({ id: source.id, alias: source.name, name: source.name, plugin_id: source.plugin_id, health: source.health, tags: source.tags })));
	if (url.pathname === '/v1/onboarding/catalog') return send(res, 200, [
		{ alias: 'platformer', name: 'Platformer', genre: 'technology', description: 'Technology and the platforms that shape it.', feed_url: 'https://platformer.news/feed' },
		{ alias: 'doomberg', name: 'Doomberg', genre: 'finance', description: 'Energy, markets and geopolitics, explained plainly.', feed_url: 'https://newsletter.doomberg.com/feed' }
	]);
	if (url.pathname === '/v1/jobs/popup-working') return send(res, 200, { id: 'popup-working', status: 'running' });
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
	if (list && req.method === 'GET') {
		if (list[1] !== PROFILE) return send(res, 404, { code: 'not_found' });
		const page = PAGES[url.searchParams.get('cursor') ?? ''];
		return page ? send(res, 200, page) : send(res, 400, { code: 'invalid_cursor' });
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
	const detail = url.pathname.match(/^\/v1\/editions\/([^/]+)$/);
	if (detail && req.method === 'GET') {
		const found = DETAILS[detail[1]];
		return found ? send(res, 200, found) : send(res, 404, { code: 'not_found' });
	}
	return send(res, 404, { code: 'not_found' });
});

server.listen(PORT, () => console.log(`fake edition API on :${PORT}`));
