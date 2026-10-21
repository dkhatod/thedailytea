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

const server = http.createServer(async (req, res) => {
	const url = new URL(req.url ?? '/', 'http://localhost');
	if (url.pathname === '/healthz') return send(res, 200, { status: 'ok' });
	if (!(req.headers.cookie ?? '').includes('tdt_session=')) {
		return send(res, 401, { code: 'authentication_required' });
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
