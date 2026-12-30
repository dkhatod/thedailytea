   
                                                                        
                                                                        
                                                                        
                                                                        
                                                     
   
import { expect, test } from '@playwright/test';
import { spawn, type ChildProcess } from 'node:child_process';
import { createServer, type IncomingMessage, type Server, type ServerResponse } from 'node:http';
import type { AddressInfo } from 'node:net';
import { FAKE_API } from '../../../tests/ports';

const PROFILE = '00000000-0000-4000-8000-00000000000b';
const SETTINGS = `/papers/${PROFILE}/settings`;
const DEVICE_KEY = `paper-settings-device:v1:${PROFILE}`;
const LONG_MARGIN = '#row-30000000-0000-4000-8000-000000000001';
const HARBOUR = '30000000-0000-4000-8000-000000000003';

const MOCK_CONSTRAINTS = {
	allowed_capabilities: null as string[] | null,
	required_capabilities: [] as string[],
	forbidden: [] as string[],
	assignments: [] as string[],
	featured_source: null as string | null,
	optional: [] as string[],
	palette_from: null as string | null,
	obligations: [] as unknown[],
	require: [] as unknown[]
};
type MockConstraints = typeof MOCK_CONSTRAINTS;
interface MockSection {
	id: string;
	name: string;
	parent: string | null;
	position: number;
	hidden: boolean;
	room: string;
	origin: 'style' | 'custom';
	intent: { emphasis: string };
	mode: 'derived';
	constraints: MockConstraints;
	priority: number;
	cap: number | null;
	fallback: boolean;
}
interface MockRoute { source: string; section: string; relation: 'home' | 'also' | 'never' }
interface MockGraph { groups: unknown[]; relations: unknown[] }
interface MockConfig { sections: MockSection[]; routes: MockRoute[]; graph: MockGraph }
interface MockState { config: MockConfig | null }
interface MockSourceItem { id: string; name: string; alias: string; in_paper: boolean; desk: string | null; kinds: string[] }
interface MockReason { kind: 'desk'; code: string; params: Record<string, string | number | boolean | null> }
interface MockPlacement { offer: string; item_id: string; source: string; title: string; kind: string; capabilities: string[]; section?: string | null; position?: number | null; reasons: MockReason[] }

const STYLE_IDS = new Set(['news', 'science', 'world']);
const mockState = new Map<string, MockState>();
let origin = '';
let restoreFault: number | null = null;
let app: ChildProcess | undefined;
let proxy: Server | undefined;
let proxyOrigin = '';

const readBody = async (req: IncomingMessage): Promise<Buffer> => {
	const chunks: Buffer[] = [];
	for await (const chunk of req) chunks.push(Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk as string));
	return Buffer.concat(chunks);
};
const sendJson = (res: ServerResponse, status: number, body: unknown) => {
	res.writeHead(status, { 'content-type': 'application/json' });
	res.end(JSON.stringify(body));
};
const fakeGet = async <T>(path: string, req: IncomingMessage): Promise<T> => {
	const res = await fetch(`${FAKE_API}${path}`, { headers: { cookie: req.headers.cookie ?? '' } });
	return (await res.json()) as T;
};
const freshConstraints = (): MockConstraints => ({
	...MOCK_CONSTRAINTS,
	required_capabilities: [...MOCK_CONSTRAINTS.required_capabilities],
	forbidden: [...MOCK_CONSTRAINTS.forbidden],
	assignments: [...MOCK_CONSTRAINTS.assignments],
	optional: [...MOCK_CONSTRAINTS.optional],
	obligations: [...MOCK_CONSTRAINTS.obligations],
	require: [...MOCK_CONSTRAINTS.require]
});

async function ensureMockConfig(paperId: string, req: IncomingMessage): Promise<MockConfig> {
	let state = mockState.get(paperId);
	if (!state) {
		state = { config: null };
		mockState.set(paperId, state);
	}
	if (state.config) return state.config;
	const desks = await fakeGet<{ desks: { desk_id: string; name: string; room: string; hidden: boolean; position: number | null; parent?: string | null }[] }>(
		`/v1/papers/${paperId}/desks`, req
	);
	const sections: MockSection[] = desks.desks.map((row, index) => ({
		id: row.desk_id, name: row.name, parent: row.parent ?? null,
		position: row.position ?? index, hidden: row.hidden, room: row.room, origin: 'style',
		intent: { emphasis: 'image_first' }, mode: 'derived', constraints: freshConstraints(),
		priority: 0, cap: null, fallback: false
	}));
	const library = await fakeGet<{ items: MockSourceItem[] }>(
		`/v1/papers/${paperId}/library/sources?limit=100&all_sources=true`, req
	);
	const routes: MockRoute[] = library.items
		.filter((source) => source.in_paper && source.desk)
		.map((source) => ({ source: source.alias, section: source.desk as string, relation: 'home' as const }));
	state.config = { sections, routes, graph: { groups: [], relations: [] } };
	return state.config;
}

function sectionsOut(config: MockConfig) {
	return {
		rooms: ['less', 'usual', 'more'],
		sections: config.sections.map((section) => ({
			...section,
			origin: STYLE_IDS.has(section.id) ? ('style' as const) : ('custom' as const)
		})),
		routes: config.routes.map((route) => ({ ...route, source_id: `id-${route.source}` })),
		graph: config.graph
	};
}

function mockReceipt(base: MockConfig, next: MockConfig) {
	const baseSections = new Map(base.sections.map((section) => [section.id, section]));
	const nextSections = new Map(next.sections.map((section) => [section.id, section]));
	const changes: { code: string; section?: string | null; source?: string | null; relation?: string | null }[] = [];
	const comparable = (section: MockSection) => JSON.stringify({ ...section, origin: null });
	for (const [id, section] of nextSections) {
		if (!baseSections.has(id)) changes.push({ code: 'section_created', section: id });
		else if (comparable(baseSections.get(id) as MockSection) !== comparable(section)) changes.push({ code: 'section_updated', section: id });
	}
	for (const id of baseSections.keys()) if (!nextSections.has(id)) changes.push({ code: 'section_deleted', section: id });
	const keyOf = (route: MockRoute) => `${route.source}:${route.section}:${route.relation}`;
	const baseRoutes = new Map(base.routes.map((route) => [keyOf(route), route]));
	const nextRoutes = new Map(next.routes.map((route) => [keyOf(route), route]));
	for (const route of nextRoutes.values()) {
		if (!baseRoutes.has(keyOf(route))) changes.push({ code: 'route_added', source: route.source, section: route.section, relation: route.relation });
	}
	for (const route of baseRoutes.values()) {
		if (!nextRoutes.has(keyOf(route))) changes.push({ code: 'route_removed', source: route.source, section: route.section, relation: route.relation });
	}
	const dropped = [...baseRoutes.entries()].filter(([key]) => !nextRoutes.has(key)).map(([, route]) => route);
	const nextHomes = new Map(next.routes.filter((route) => route.relation === 'home').map((route) => [route.source, route.section]));
	const unfiled_sources = dropped
		.filter((route) => route.relation === 'home' && !nextHomes.has(route.source))
		.map((route) => ({
			source: route.source,
			from_section: route.section,
			code: nextSections.has(route.section) ? 'route_removed' : 'section_deleted'
		}));
	return { changes, dropped_routes: dropped, unfiled_sources, unfiled: [] };
}

function normalizeConfig(raw: { sections?: Partial<MockSection>[]; routes?: MockRoute[]; graph?: MockGraph }): MockConfig {
	return {
		sections: (raw.sections ?? []).map((section) => ({
			id: section.id as string,
			name: section.name as string,
			parent: section.parent ?? null,
			position: section.position ?? 0,
			hidden: section.hidden ?? false,
			room: section.room ?? 'usual',
			origin: STYLE_IDS.has(section.id as string) ? 'style' : 'custom',
			intent: section.intent ?? { emphasis: 'image_first' },
			mode: 'derived',
			constraints: section.constraints ?? freshConstraints(),
			priority: section.priority ?? 0,
			cap: section.cap ?? null,
			fallback: section.fallback ?? false
		})),
		routes: raw.routes ?? [],
		graph: raw.graph ?? { groups: [], relations: [] }
	};
}

async function mockPreview(paperId: string, req: IncomingMessage, body: Buffer) {
	const saved = await ensureMockConfig(paperId, req);
	const parsed = body.length ? (JSON.parse(body.toString('utf8')) as { config?: Partial<MockConfig> }) : {};
	const proposed = parsed.config ? normalizeConfig(parsed.config) : saved;
	const library = await fakeGet<{ items: MockSourceItem[] }>(
		`/v1/papers/${paperId}/library/sources?limit=100&all_sources=true`, req
	);
	const homes = new Map(proposed.routes.filter((route) => route.relation === 'home').map((route) => [route.source, route.section]));
	const places = library.items.filter((item) => item.in_paper).map((item) => {
		const section = homes.get(item.alias) ?? null;
		const offer = `offer-${item.id}`;
		const kind = item.kinds[0] ?? 'article';
		if (section) {
			const placement: MockPlacement = {
				offer, item_id: item.id, source: item.alias, title: item.name, kind, capabilities: ['body'],
				section, position: 0,
				reasons: [
					{ kind: 'desk', code: 'routing.source_home', params: { source: item.alias, section } },
					{ kind: 'desk', code: 'routing.assigned', params: { section, source: item.alias, priority: 0, position: 0 } }
				]
			};
			return { section, placement };
		}
		const placement: MockPlacement = {
			offer, item_id: item.id, source: item.alias, title: item.name, kind, capabilities: ['body'],
			reasons: [
				{ kind: 'desk', code: 'routing.material', params: { offer, source: item.alias, kind, capabilities: 1 } },
				{ kind: 'desk', code: 'routing.unfiled', params: { offer, source: item.alias } }
			]
		};
		return { section: null, placement };
	});
	const forecast = {
		sections: proposed.sections.map((section) => {
			const items = places.filter((place) => place.section === section.id).map((place) => place.placement);
			return {
				section: section.id, name: section.name, parent: section.parent, position: section.position,
				hidden: section.hidden, cap: section.cap, items,
				reasons: [
					section.hidden
						? { kind: 'desk', code: 'routing.section_hidden', params: { section: section.id } }
						: { kind: 'desk', code: 'routing.section_filled', params: { section: section.id, filled: items.length, cap: section.cap ?? 0, hidden: false } }
				]
			};
		}),
		unfiled: places.filter((place) => place.section === null).map((place) => place.placement),
		reasons: []
	};
	return { forecast, receipt: mockReceipt(saved, proposed) };
}

async function mockRoute(req: IncomingMessage, res: ServerResponse, pathname: string, body: Buffer): Promise<boolean> {
	const sections = pathname.match(/^\/v1\/papers\/([^/]+)\/sections$/);
	if (sections) {
		const paperId = sections[1] as string;
		if (req.method === 'GET') {
			sendJson(res, 200, sectionsOut(await ensureMockConfig(paperId, req)));
			return true;
		}
		if (req.method === 'PUT') {
			const base = await ensureMockConfig(paperId, req);
			const raw = JSON.parse(body.toString('utf8')) as Partial<MockConfig>;
			const next = normalizeConfig(raw);
			const receipt = mockReceipt(base, next);
			const state = mockState.get(paperId) as MockState;
			state.config = next;
			sendJson(res, 200, { sections: sectionsOut(next), receipt });
			return true;
		}
	}
	const preview = pathname.match(/^\/v1\/papers\/([^/]+)\/routing\/preview$/);
	if (preview && req.method === 'POST') {
		sendJson(res, 200, await mockPreview(preview[1] as string, req, body));
		return true;
	}
	const sourceFollow = pathname.match(/^\/v1\/papers\/([^/]+)\/sources\/([^/]+)$/);
	if (sourceFollow && req.method === 'POST' && restoreFault) {
		sendJson(res, restoreFault, { code: 'not_found' });
		return true;
	}
	return false;
}

async function handleProxy(req: IncomingMessage, res: ServerResponse) {
	try {
		const body = await readBody(req);
		const url = new URL(req.url ?? '/', 'http://localhost');
		if (await mockRoute(req, res, url.pathname, body)) return;
		const headers: Record<string, string> = {};
		for (const [key, value] of Object.entries(req.headers)) {
			if (key === 'host' || key === 'content-length' || key === 'connection' || typeof value !== 'string') continue;
			headers[key] = value;
		}
		const payload = new Uint8Array(body.byteLength);
		payload.set(body);
		const upstream = await fetch(`${FAKE_API}${req.url ?? '/'}`, {
			method: req.method,
			headers,
			body: req.method === 'GET' || req.method === 'HEAD' ? undefined : payload
		});
		const buffer = Buffer.from(await upstream.arrayBuffer());
		const outHeaders: Record<string, string> = {};
		upstream.headers.forEach((value, key) => {
			if (key !== 'content-encoding' && key !== 'content-length' && key !== 'transfer-encoding') outHeaders[key] = value;
		});
		res.writeHead(upstream.status, outHeaders);
		res.end(buffer);
	} catch (error) {
		sendJson(res, 502, { code: 'mock_proxy_error', detail: String(error) });
	}
}

test.beforeAll(async () => {
	proxy = createServer((req, res) => { void handleProxy(req, res); });
	await new Promise<void>((resolve) => proxy?.listen(0, '127.0.0.1', resolve));
	proxyOrigin = `http://127.0.0.1:${(proxy.address() as AddressInfo).port}`;
	const probe = createServer();
	await new Promise<void>((resolve) => probe.listen(0, '127.0.0.1', resolve));
	const appPort = (probe.address() as AddressInfo).port;
	await new Promise<void>((resolve, reject) => probe.close((error) => (error ? reject(error) : resolve())));
	origin = `http://127.0.0.1:${appPort}`;
	app = spawn(process.execPath, ['build/index.js'], {
		env: {
			...process.env,
			PORT: String(appPort),
			HOST: '127.0.0.1',
			PROTOCOL_HEADER: 'x-forwarded-proto',
			ORIGIN: origin,
			INTERNAL_API_URL: proxyOrigin
		},
		stdio: 'ignore'
	});
	await expect
		.poll(async () => {
			try {
				return (await fetch(`${origin}${SETTINGS}`, { redirect: 'manual' })).status;
			} catch {
				return 0;
			}
		}, { timeout: 20000 })
		.toBe(303);
});

test.afterAll(async () => {
	app?.kill();
	await new Promise<void>((resolve) => proxy?.close(() => resolve()) ?? resolve());
});

async function reset(page: import('@playwright/test').Page) {
	mockState.clear();
	restoreFault = null;
	const res = await page.request.post(`${FAKE_API}/__layout-reset?profile=${PROFILE}`, {
		headers: { cookie: 'tdt_session=e2e' }
	});
	expect(res.ok()).toBeTruthy();
	await page.context().addCookies([{ name: 'tdt_session', value: 'e2e', url: origin }]);
	await page.context().setExtraHTTPHeaders({ 'x-forwarded-proto': 'http' });
}

async function goto(page: import('@playwright/test').Page, query = 'hour=11') {
	const withTab = /(?:^|&)tab=/.test(query) ? query : `${query}&tab=following`;
	await page.goto(`${origin}${SETTINGS}?${withTab}`);
	await expect(page.locator('.ps-root')).toBeVisible();
}

async function seedRules(
	page: import('@playwright/test').Page,
	rules: unknown[]
) {
	await page.addInitScript(([key, value]) => {
		localStorage.setItem(key, value);
	}, [DEVICE_KEY, JSON.stringify({
		clothByTop: {}, rules, later: {}, ap: 'auto', pal: 'aizome', text: 'm', collapsed: false
	})]);
}

test('following list: keyboard move to a section, toast, undo', async ({ page }) => {
	const errors: string[] = [];
	page.on('pageerror', (e) => errors.push(e.message));
	await reset(page);
	await goto(page);
	await page.locator('#list').focus();
	await page.keyboard.press('ArrowUp');                                                      
	await page.keyboard.press('m');
	await page.keyboard.type('World');
	await page.keyboard.press('Enter');
	await expect(page.locator('.toast')).toContainText('Moved');
	await expect(page.locator('.toast')).toContainText('World');
	const row = page.locator('.row', { hasText: 'Field Notes Weekly' });
	await expect(row).toContainText('World');
	await page.keyboard.press('Control+z');
	await expect(page.locator('.toast', { hasText: 'Undid: Moved' })).toBeVisible();
	await expect(row).toContainText('Science');
	expect(errors).toEqual([]);
});

test('source actions: stop following removes the source without crashing the page', async ({ page }) => {
	const errors: string[] = [];
	page.on('pageerror', (error) => errors.push(error.message));
	await reset(page);
	await goto(page);
	await page.getByLabel('Actions for The Long Margin').click();
	await expect(page.getByRole('menu')).toBeVisible();
	await page.getByRole('menuitem', { name: 'Stop following' }).click();
	await expect(page.locator('.toast').last()).toContainText('Removed The Long Margin');
	await expect(page.locator('#row-30000000-0000-4000-8000-000000000001')).toHaveCount(0);
	await expect(page.getByText('500 Internal Error')).toHaveCount(0);
	expect(errors).toEqual([]);
});

test('source actions: Undo restores the removed source through the follow route and persists', async ({ page }) => {
	await reset(page);
	await goto(page);
	await page.getByLabel('Actions for The Long Margin').click();
	await page.getByRole('menuitem', { name: 'Stop following' }).click();
	const row = page.locator('#row-30000000-0000-4000-8000-000000000001');
	await expect(row).toHaveCount(0);
	const restoreRequest = page.waitForRequest((req) => req.method() === 'POST' && req.url().endsWith('/restoreSource'));
	await page.locator('.toast').last().getByRole('button', { name: 'Undo' }).click();
	await restoreRequest;
	await expect(page.locator('.toast').last()).toContainText('Undid: Removed The Long Margin');
	await expect(row).toBeVisible();
	await expect(row).toContainText('News');
	await page.reload();
	await expect(page.locator('.ps-root')).toBeVisible();
	await expect(row).toBeVisible();
	await expect(row).toContainText('News');
});

test('source actions: a failed Undo reports failure and leaves no phantom row', async ({ page }) => {
	await reset(page);
	await goto(page);
	await page.getByLabel('Actions for The Long Margin').click();
	await page.getByRole('menuitem', { name: 'Stop following' }).click();
	const row = page.locator('#row-30000000-0000-4000-8000-000000000001');
	await expect(row).toHaveCount(0);
	restoreFault = 404;
	await page.locator('.toast').last().getByRole('button', { name: 'Undo' }).click();
	await expect(page.locator('.toast').last()).toContainText('Couldn’t undo: Removed The Long Margin.');
	await expect(page.locator('.toast').last()).not.toContainText('Undid');
	await expect(row).toHaveCount(0);
	await goto(page);
	await expect(row).toHaveCount(0);
});

test('source actions: a stale DELETE 404 reconciles as already removed without a phantom row', async ({ page }) => {
	await reset(page);
	await goto(page);
	const id = '30000000-0000-4000-8000-000000000001';
	const row = page.locator(`#row-${id}`);
	await expect(row).toBeVisible();
	const direct = await page.request.delete(`${FAKE_API}/v1/papers/${PROFILE}/sources/${id}`, {
		headers: { cookie: 'tdt_session=e2e' }
	});
	expect(direct.status()).toBe(204);
	await page.getByLabel('Actions for The Long Margin').click();
	await page.getByRole('menuitem', { name: 'Stop following' }).click();
	await expect(page.locator('.toast').last()).toContainText('Already removed The Long Margin');
	await expect(page.getByText('Couldn’t remove The Long Margin')).toHaveCount(0);
	await expect(row).toHaveCount(0);
	await goto(page);
	await expect(row).toHaveCount(0);
});

test('source actions: keyboard opens the focused row actions menu', async ({ page }) => {
	await reset(page);
	await goto(page);
	await page.locator('#list').focus();
	await expect(page.locator('#list')).toBeFocused();
	await page.keyboard.press('Shift+F10');
	await expect(page.getByRole('menu')).toBeVisible();
	await expect(page.getByRole('menuitem', { name: 'Stop following' })).toBeVisible();
	await page.keyboard.press('Escape');
	await expect(page.getByRole('menu')).toHaveCount(0);
	await expect(page.locator('#list')).toBeFocused();
});

test('following list: drag a row onto a tree section', async ({ page }) => {
	await reset(page);
	await goto(page);
	await page.dragAndDrop('#row-30000000-0000-4000-8000-000000000009', '[data-desk="world"]');
	await expect(page.locator('.toast')).toContainText('World');
	await page.locator('[data-desk="world"]').first().click();
	await expect(page.locator('.row', { hasText: 'Slow Harbour' })).toBeVisible();
});

test('add: suggest rule pins the section at add-time with its reason', async ({ page }) => {
	await reset(page);
	await seedRules(page, [{
		id: 'r-suggest', sectionId: 'science', mode: 'suggest', enabled: true,
		conditions: [{ field: 'label', op: 'contains', value: 'local' }]
	}]);
	await goto(page);
	await page.keyboard.press('Control+k');
	await page.keyboard.type('Harbour');
	await page.locator('.found button', { hasText: 'Harbour Watch' }).click();
	await expect(page.locator('.dest-h', { hasText: 'Suggested for this source' })).toBeVisible();
	await expect(page.locator('.cmd')).toContainText('local');
	await page.getByRole('button', { name: 'Follow in After Hours' }).click();
	await expect(page.locator('.toast')).toContainText('Harbour Watch in After Hours');
	await goto(page, 'hour=11&desk=science');
	await expect(page.locator('.row', { hasText: 'Harbour Watch' })).toBeVisible();
});

test('add: auto rule files immediately, no picker stop', async ({ page }) => {
	await reset(page);
	await seedRules(page, [{
		id: 'r-auto', sectionId: 'science', mode: 'auto', enabled: true,
		conditions: [{ field: 'label', op: 'contains', value: 'local' }]
	}]);
	await goto(page);
	await page.keyboard.press('Control+k');
	await page.keyboard.type('Harbour');
	await page.locator('.found button', { hasText: 'Harbour Watch' }).click();
	await expect(page.locator('.toast')).toContainText('by rule');
	await expect(page.locator('.cmd')).toHaveCount(0);
	await goto(page, 'hour=11&desk=science');
	await expect(page.locator('.row', { hasText: 'Harbour Watch' })).toBeVisible();
});

test('add: already-following candidate says so and offers Show', async ({ page }) => {
	await reset(page);
	await goto(page);
	await page.keyboard.press('Control+k');
	await page.keyboard.type('Long Margin');
	await page.locator('.found button', { hasText: 'The Long Margin' }).click();
	await expect(page.locator('.cmd')).toContainText('Already following in After Hours');
	await page.getByRole('button', { name: 'Show' }).click();
	await expect(page.locator('.slip')).toBeVisible();
});

test('section settings: smart rule + colour persist across reload', async ({ page }) => {
	await reset(page);
	await goto(page, 'hour=11&desk=science');
	await expect(page.getByRole('button', { name: 'Settings for Science' })).toBeVisible();
	await page.getByRole('button', { name: 'Settings for Science' }).click();
	await expect(page.getByRole('dialog', { name: 'Science settings' })).toBeVisible();
	await page.getByLabel('Condition 1 field').selectOption('kind');
	await page.getByLabel('Condition 1 match').selectOption('is');
	await page.getByLabel('Condition 1 value').fill('article');
	await page.getByRole('button', { name: 'Add rule' }).click();
	await expect(page.getByRole('dialog', { name: 'Science settings' })).toContainText('Kind is article');
	await page.keyboard.press('Escape');
	await goto(page, 'hour=11&desk=science');
	await page.getByRole('button', { name: 'Settings for Science' }).click();
	await expect(page.getByRole('dialog', { name: 'Science settings' })).toContainText('Kind is article');
	                                                                  
	await page.getByRole('button', { name: 'teal' }).click();
	await page.keyboard.press('Escape');
	const bandStyle = await page.locator('.band').getAttribute('style');
	expect(bandStyle).toContain('--k-teal');
});

test('delivery: ISO Sunday converts, save persists, empty days block save', async ({ page }) => {
	await reset(page);
	await goto(page, 'hour=11&tab=delivery');
	const sunday = page.locator('[data-day="0"]');
	                                                                       
	await expect(sunday).toHaveAttribute('aria-pressed', 'false');
	await sunday.click();
	await expect(page.locator('.savebar')).toBeVisible();
	await expect(page.locator('.nextline')).toContainText('unsaved changes');
	await page.locator('.savebar').getByRole('button', { name: 'Save', exact: true }).click();
	await expect(page.locator('#pane-settings')).toContainText('Saved.');
	await goto(page, 'hour=11&tab=delivery');
	                                                               
	await expect(page.locator('[data-day="0"]')).toHaveAttribute('aria-pressed', 'true');
	                                         
	for (const day of [0, 1, 2, 3, 4, 5, 6]) {
		const house = page.locator(`[data-day="${day}"]`);
		if ((await house.getAttribute('aria-pressed')) === 'true') await house.click();
	}
	await expect(page.locator('.savebar').getByRole('button', { name: 'Save', exact: true })).toBeDisabled();
	await expect(page.locator('.nextcard')).toContainText('No paper will be prepared');
});

test('appearance: light, palette and text size are device-only and persist', async ({ page }) => {
	await reset(page);
	await goto(page, 'hour=11&tab=reading');
	await page.getByRole('radio', { name: /Night/ }).click();
	await expect(page.locator('.ps-root')).toHaveAttribute('data-theme', 'night');
	await page.getByRole('radio', { name: /Falcon/ }).click();
	await expect(page.locator('.ps-root')).toHaveAttribute('data-palette', 'falcon');
	await page.getByRole('radio', { name: /Largest/ }).click();
	await expect(page.locator('.ps-root')).toHaveAttribute('data-text', 'xl');
	await page.reload();
	await goto(page, 'hour=11&tab=reading');
	await expect(page.locator('.ps-root')).toHaveAttribute('data-theme', 'night');
	await expect(page.locator('.ps-root')).toHaveAttribute('data-palette', 'falcon');
});

test('bulk: select all, essential as one undoable act', async ({ page }) => {
	await reset(page);
	await goto(page);
	await page.locator('#selall').click();
	await expect(page.locator('.bulk')).toContainText('8 selected');
	await page.locator('.bulk').getByRole('button', { name: /Essential/ }).click();
	await expect(page.locator(`${LONG_MARGIN} .ribbon`)).toHaveCount(1);
	await page.keyboard.press('Control+z');
	await expect(page.locator('.toast', { hasText: 'Undid: Made 8 Essential' })).toBeVisible();
	await expect(page.locator(`${LONG_MARGIN} .ribbon`)).toHaveCount(0);
});

test('phone: kebab menu moves a source without drag', async ({ browser }) => {
	const ctx = await browser.newContext({
		viewport: { width: 390, height: 844 },
		hasTouch: true,
		isMobile: true
	});
	const page = await ctx.newPage();
	await reset(page);
	await goto(page);
	await page.waitForLoadState('networkidle');                                    
	const id = '30000000-0000-4000-8000-000000000009';                
	await page.tap(`#row-${id} .kebab`);
	await page.tap('text=Move…');
	await page.keyboard.type('World');
	await page.keyboard.press('Enter');
	await expect(page.locator('.toast')).toContainText('World');
	await ctx.close();
});

test('phone: bottom Following/Settings tabs sit above panes and navigate by touch and pointer', async ({ browser }) => {
	const ctx = await browser.newContext({
		viewport: { width: 390, height: 844 },
		hasTouch: true,
		isMobile: true
	});
	const page = await ctx.newPage();
	await reset(page);
	const tabBox = async (name: 'following' | 'settings') => {
		const loc = page.locator(`.ps-root .tabs [role="tab"][data-tab="${name}"]`);
		await expect(loc).toBeVisible();
		const box = await loc.boundingBox();
		expect(box, `${name} tab box`).not.toBeNull();
		return { loc, box: box as { x: number; y: number; width: number; height: number } };
	};
	const expectTabOnTop = async (name: 'following' | 'settings') => {
		const { box } = await tabBox(name);
		const cx = box.x + box.width / 2;
		const cy = box.y + box.height / 2;
		const top = await page.evaluate(([x, y]) => {
			const el = document.elementFromPoint(x as number, y as number);
			const tab = el?.closest('[role="tab"][data-tab]') as HTMLElement | null;
			return { tab: tab?.dataset.tab ?? null, tag: el?.tagName ?? null, cls: String(el?.className ?? '') };
		}, [cx, cy]);
		expect(top.tab, `${name} center hit ${top.tag}.${top.cls}`).toBe(name);
		return { cx, cy };
	};
	for (const tab of ['following', 'settings'] as const) {
		await goto(page, `hour=11&tab=${tab}`);
		for (const name of ['following', 'settings'] as const) await expectTabOnTop(name);
	}
	await goto(page, 'hour=11&tab=following');
	let p = await expectTabOnTop('settings');
	await page.touchscreen.tap(p.cx, p.cy);
	await expect(page.locator('#pane-settings')).toBeVisible();
	await expect(page.locator('#pane-following')).toBeHidden();
	await expect(page.locator('.ps-root .tabs [data-tab="settings"]')).toHaveAttribute('aria-selected', 'true');
	p = await expectTabOnTop('following');
	await page.touchscreen.tap(p.cx, p.cy);
	await expect(page.locator('#pane-following')).toBeVisible();
	await expect(page.locator('#pane-settings')).toBeHidden();
	p = await expectTabOnTop('settings');
	await page.mouse.click(p.cx, p.cy);
	await expect(page.locator('#pane-settings')).toBeVisible();
	p = await expectTabOnTop('following');
	await page.mouse.click(p.cx, p.cy);
	await expect(page.locator('#pane-following')).toBeVisible();
	await page.tap('#row-30000000-0000-4000-8000-000000000009 .kebab');
	await page.tap('text=Open details');
	await expect(page.locator('.slip')).toBeVisible();
	const slipOnTop = await page.evaluate(() => {
		const rect = document.querySelector('.ps-root .tabs [data-tab="settings"]')?.getBoundingClientRect();
		const el = document.elementFromPoint((rect?.left ?? 0) + (rect?.width ?? 0) / 2, (rect?.top ?? 0) + (rect?.height ?? 0) / 2);
		return !!el?.closest('.slip');
	});
	expect(slipOnTop).toBe(true);
	await ctx.close();
});

test('phone: tablist arrow keys move selection and focus between the bottom tabs', async ({ browser }) => {
	const ctx = await browser.newContext({
		viewport: { width: 390, height: 844 },
		hasTouch: true,
		isMobile: true
	});
	const page = await ctx.newPage();
	await reset(page);
	await goto(page, 'hour=11&tab=settings');
	const following = page.locator('.ps-root .tabs [role="tab"][data-tab="following"]');
	const settings = page.locator('.ps-root .tabs [role="tab"][data-tab="settings"]');
	await expect(settings).toHaveAttribute('aria-selected', 'true');
	await settings.focus();
	await page.keyboard.press('ArrowLeft');
	await expect(following).toHaveAttribute('aria-selected', 'true');
	await expect(following).toBeFocused();
	await page.keyboard.press('ArrowRight');
	await expect(settings).toHaveAttribute('aria-selected', 'true');
	await expect(settings).toBeFocused();
	await ctx.close();
});

test('move picker stays inside the viewport when opened from a lower source row', async ({ page }) => {
	await reset(page);
	const seeded = await page.request.post(`${FAKE_API}/__seed-scale?count=30`, {
		headers: { cookie: 'tdt_session=e2e' }
	});
	expect(seeded.ok()).toBeTruthy();
	const sections = [
		{
			id: 'news', name: 'News', parent: null, position: 0, hidden: false, room: 'usual',
			origin: 'style' as const, intent: { emphasis: 'image_first' }, mode: 'derived' as const,
			constraints: freshConstraints(), priority: 0, cap: null, fallback: false
		},
		...Array.from({ length: 16 }, (_, index) => ({
			id: `extra-${index}`, name: `Extra section ${index}`, parent: null, position: index + 1,
			hidden: false, room: 'usual', origin: 'custom' as const,
			intent: { emphasis: 'image_first' }, mode: 'derived' as const,
			constraints: freshConstraints(), priority: 0, cap: null, fallback: false
		}))
	];
	mockState.set(PROFILE, { config: { sections, routes: [], graph: { groups: [], relations: [] } } });
	await page.setViewportSize({ width: 1440, height: 1000 });
	await goto(page, 'hour=11');
	await page.locator('#list').evaluate((el) => {
		el.scrollTop = el.scrollHeight;
		el.dispatchEvent(new Event('scroll'));
	});
	await expect(page.locator('.row', { hasText: 'Scale Source 0029' })).toBeVisible();
	await page.getByLabel('Actions for Scale Source 0029').click();
	await page.getByRole('menuitem', { name: 'Move…' }).click();
	const picker = page.getByRole('dialog', { name: 'Move to…' });
	await expect(picker).toBeVisible();
	const box = await picker.boundingBox();
	expect(box).not.toBeNull();
	expect(box!.y).toBeGreaterThanOrEqual(8);
	expect(box!.y + box!.height).toBeLessThanOrEqual(992);
	await page.request.post(`${FAKE_API}/__layout-reset?profile=${PROFILE}`, {
		headers: { cookie: 'tdt_session=e2e' }
	});
});

test('no horizontal overflow at 320/390/1440, every tab, text xl', async ({ page }) => {
	await reset(page);
	for (const w of [320, 390, 1440]) {
		for (const tab of ['following', 'settings']) {
			await page.setViewportSize({ width: w, height: 800 });
			await goto(page, `hour=11&text=xl&tab=${tab}`);
			const rootOverflow = await page.evaluate(() => {
				const root = document.querySelector('.ps-root') as HTMLElement;
				return root ? root.scrollWidth - root.clientWidth : -1;
			});
			expect(rootOverflow, `${w}px ${tab}`).toBeLessThanOrEqual(1);
		}
	}
});

test('reduced motion removes transitions', async ({ page }) => {
	await reset(page);
	await page.emulateMedia({ reducedMotion: 'reduce' });
	await goto(page);
	const d = await page.locator('.row').first().evaluate((el) => getComputedStyle(el).transitionDuration);
	expect(parseFloat(d)).toBeLessThan(0.001);
});

test('contrast: every palette x day/night keeps text pairs >= 4.5', async ({ page }) => {
	await reset(page);
	const pairs: [string, string, number][] = [
		['--ink', '--sheet', 4.5], ['--soft', '--sheet', 4.5], ['--muted', '--sheet', 4.5],
		['--muted', '--sheet2', 4.5], ['--on-desk', '--desk', 4.5], ['--on-desk-2', '--desk', 4.5],
		['--brick', '--sheet', 4.5], ['--on-brick', '--brick', 4.5], ['--teal', '--sheet', 4.5]
	];
	for (const pal of ['aizome', 'home', 'hojicha', 'sencha', 'falcon']) {
		for (const hour of ['11', '22']) {
			await goto(page, `pal=${pal}&hour=${hour}`);
			const ratios = await page.evaluate((pairs) => {
				const cv = document.createElement('canvas');
				cv.width = cv.height = 1;
				const g = cv.getContext('2d', { willReadFrequently: true })!;
				const px = (v: string) => {
					g.clearRect(0, 0, 1, 1);
					g.fillStyle = '#000';
					g.fillStyle = v;
					g.fillRect(0, 0, 1, 1);
					return [...g.getImageData(0, 0, 1, 1).data].slice(0, 3);
				};
				const root = document.querySelector('.ps-root') as HTMLElement;
				const res = (name: string) => {
					const el = document.createElement('i');
					el.style.color = `var(${name})`;
					root.appendChild(el);
					const c = getComputedStyle(el).color;
					el.remove();
					return c;
				};
				const L = (c: number[]) => {
					const f = c.map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
					return 0.2126 * f[0] + 0.7152 * f[1] + 0.0722 * f[2];
				};
				const cr = (a: number[], b: number[]) => {
					const x = L(a), y = L(b);
					return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
				};
				const out: Record<string, number> = {};
				for (const [a, b] of pairs) out[`${a} on ${b}`] = +cr(px(res(a)), px(res(b))).toFixed(2);
				return out;
			}, pairs);
			for (const [name, min] of pairs.map(([a, b, m]): [string, number] => [`${a} on ${b}`, m])) {
				expect(ratios[name], `${pal} hour=${hour} ${name}`).toBeGreaterThanOrEqual(min);
			}
		}
	}
});

test('route: /settings lands on the Settings pane with its title', async ({ page }) => {
	await reset(page);
	await page.goto(`${origin}${SETTINGS}?hour=11`);
	await expect(page.locator('.ps-root')).toBeVisible();
	await expect(page).toHaveTitle('After Hours · Settings · The Daily Tea');
	await expect(page.locator('.ps-root .tabs [role="tab"][data-tab="settings"]')).toHaveAttribute('aria-selected', 'true');
	await expect(page.locator('.ps-root .tabs [role="tab"][data-tab="following"]')).toHaveAttribute('aria-selected', 'false');
	await expect(page.locator('#pane-settings')).toBeVisible();
	await expect(page.locator('#pane-following')).toBeHidden();
	await page.locator('.ps-root .secnav [data-tab="following"]').click();
	await expect(page).toHaveURL(/tab=following/);
	await expect(page.locator('#pane-following')).toBeVisible();
});

test('add source: a failed follow keeps the dialog, typed text and focus for a retry', async ({ page }) => {
	await reset(page);
	await goto(page);
	await page.keyboard.press('Control+k');
	const dialog = page.getByRole('dialog', { name: 'Add source to After Hours' });
	await expect(dialog).toBeVisible();
	const input = dialog.getByLabel('Paste a link, or type to find');
	await input.fill('not a link');
	await input.press('Enter');
	await expect(dialog).toContainText('New source: not a link');
	await dialog.getByRole('button', { name: 'Follow in After Hours' }).click();
	await expect(dialog.getByRole('alert')).toContainText('not a link we can read');
	await expect(dialog).toBeVisible();
	await expect(input).toHaveValue('not a link');
	expect(await page.evaluate(() => document.activeElement?.closest('[role="dialog"]') !== null)).toBe(true);
	await expect(page.locator('.toast', { hasText: 'still in the box' })).toHaveCount(0);
	await dialog.getByRole('button', { name: 'Change link' }).click();
	await expect(input).toBeFocused();
	await expect(input).toHaveValue('not a link');
	await input.fill('not a link either');
	await input.press('Enter');
	await expect(dialog).toContainText('New source: not a link either');
	await expect(dialog.getByRole('alert')).toHaveCount(0);
	await page.keyboard.press('Escape');
	await expect(dialog).toHaveCount(0);
});

test('sections: Move up/down reorders, Undo restores and the order persists', async ({ page }) => {
	await reset(page);
	await goto(page, 'hour=11&desk=world');
	const treeTops = page.locator('.tree .shelfitem .desk.book .dn');
	await expect(treeTops).toHaveText(['News', 'World']);
	await page.getByRole('button', { name: 'Settings for World' }).click();
	const dialog = page.getByRole('dialog', { name: 'World settings' });
	await expect(dialog).toBeVisible();
	await expect(dialog.getByRole('button', { name: 'Move World up' })).toBeEnabled();
	await expect(dialog.getByRole('button', { name: 'Move World down' })).toBeDisabled();
	await dialog.getByRole('button', { name: 'Move World up' }).click();
	await expect(page.locator('.toast').last()).toContainText('World updated');
	await expect(treeTops).toHaveText(['World', 'News']);
	await expect(dialog.getByRole('button', { name: 'Move World up' })).toBeDisabled();
	await expect(dialog.getByRole('button', { name: 'Move World down' })).toBeEnabled();
	await page.locator('.toast').last().getByRole('button', { name: 'Undo' }).click();
	await expect(page.locator('.toast').last()).toContainText('Undid: Moved World up');
	await expect(treeTops).toHaveText(['News', 'World']);
	await dialog.getByRole('button', { name: 'Move World up' }).click();
	await expect(page.locator('.toast').last()).toContainText('World updated');
	await goto(page, 'hour=11');
	await expect(treeTops).toHaveText(['World', 'News']);
});

test('sections: drag grip reorders, keyboard drag and Escape cancel work, Undo and reload persist', async ({ page }) => {
	await reset(page);
	await goto(page, 'hour=11&desk=world');
	const treeTops = page.locator('.tree .shelfitem .desk.book .dn');
	await expect(treeTops).toHaveText(['News', 'World']);
	const worldGrip = page.locator('.sec-grip[data-grip="world"]');
	const newsRow = page.locator('.desk.book[data-desk="news"]');
	const gripBox = await worldGrip.boundingBox();
	const newsBox = await newsRow.boundingBox();
	expect(gripBox && newsBox).toBeTruthy();
	await page.mouse.move(gripBox!.x + gripBox!.width / 2, gripBox!.y + gripBox!.height / 2);
	await page.mouse.down();
	await page.mouse.move(gripBox!.x + gripBox!.width / 2, newsBox!.y + 4, { steps: 12 });
	await expect(page.locator('[data-drop-placeholder]')).toBeVisible();
	await page.mouse.up();
	await expect(treeTops).toHaveText(['World', 'News']);
	await expect(page.locator('.toast').last()).toContainText('World updated');
	await page.locator('.toast').last().getByRole('button', { name: 'Undo' }).click();
	await expect(treeTops).toHaveText(['News', 'World']);
	await expect(page.locator('.toast').last()).toContainText('Undid: Moved World');
	await page.locator('.sec-grip[data-grip="world"]').focus();
	await page.keyboard.press('Enter');
	await page.keyboard.press('ArrowUp');
	await page.keyboard.press('Enter');
	await expect(treeTops).toHaveText(['World', 'News']);
	await expect(page.locator('.tree [role="status"]')).toContainText('moved to position 1');
	await goto(page, 'hour=11');
	await expect(treeTops).toHaveText(['World', 'News']);
	await page.locator('.sec-grip[data-grip="world"]').focus();
	await page.keyboard.press('Enter');
	await page.keyboard.press('ArrowDown');
	await expect(page.locator('.tree [role="status"]')).toContainText('at position 2');
	await page.keyboard.press('Escape');
	await expect(treeTops).toHaveText(['World', 'News']);
	await expect(page.locator('.tree [role="status"]')).toContainText('Reorder cancelled');
});

test('device sub-section: create, file into it, persist, delete', async ({ page }) => {
	await reset(page);
	await goto(page, 'hour=11&desk=news');
	await page.getByRole('button', { name: 'Settings for News' }).click();
	await expect(page.getByRole('dialog', { name: 'News settings' })).toBeVisible();
	await page.getByLabel('New sub-section name').fill('Blockbusters');
	await page.getByRole('button', { name: 'Add sub-section' }).click();
	await expect(page.getByRole('dialog', { name: 'News settings' })).toContainText('Blockbusters');
	const subId = await page.locator('.desk.lv1', { hasText: 'Blockbusters' }).getAttribute('data-desk');
	expect(subId).toBeTruthy();
	await page.keyboard.press('Escape');
	                                                                       
	await goto(page, 'hour=11');
	await page.locator('#list').focus();
	await page.keyboard.press('ArrowUp');
	await page.keyboard.press('m');
	await page.keyboard.type('Blockbusters');
	await page.keyboard.press('Enter');
	await expect(page.locator('.toast')).toContainText('Blockbusters');
	await page.waitForTimeout(600);                                             
	await goto(page, `hour=11&desk=${subId}`);
	await expect(page.locator('.crumbs')).toHaveText('Blockbusters');
	await expect(page.locator('.row')).toHaveCount(1);
	                                         
	await goto(page, `hour=11&desk=${subId}`);
	await expect(page.locator('.row')).toHaveCount(1);
	                                                                       
	await page.getByRole('button', { name: 'Settings for Blockbusters' }).click();
	await expect(page.getByRole('dialog', { name: 'Blockbusters settings' })).toContainText('prints here');
	await page.getByRole('button', { name: 'Delete sub-section' }).click();
	await expect(page.locator('.crumbs')).toHaveText('News');
});

test('sections: a save returns its receipt and Undo puts the section back', async ({ page }) => {
	await reset(page);
	await goto(page, 'hour=11&desk=science');
	await page.getByRole('button', { name: 'Settings for Science' }).click();
	const dialog = page.getByRole('dialog', { name: 'Science settings' });
	await dialog.getByRole('radio', { name: 'Less' }).click();
	await expect(page.locator('.toast').last()).toContainText('Science updated');
	await expect(dialog.getByRole('radio', { name: 'Less' })).toHaveAttribute('aria-checked', 'true');
	await page.locator('.toast').last().getByRole('button', { name: 'Undo' }).click();
	await expect(dialog.getByRole('radio', { name: 'Usual' })).toHaveAttribute('aria-checked', 'true');
	await expect(page.locator('.toast').last()).toContainText('Undid: Room for Science');
});

test('sections: routing preview explains each placement and marks itself stale after a change', async ({ page }) => {
	await reset(page);
	await goto(page, 'hour=11&tab=settings');
	await page.getByRole('button', { name: 'Preview routing' }).click();
	const preview = page.locator('.ps-routing');
	await expect(preview.locator('[data-section="news"]')).toContainText('The Long Margin');
	await expect(preview.locator('[data-section="news"]')).toContainText('long-margin is at home here');
	await expect(preview.locator('[data-section="unfiled"]')).toContainText('Slow Harbour');
	await expect(preview.locator('[data-section="unfiled"]')).toContainText('no section claims it');
	await expect(preview).not.toContainText('Sections changed since this preview');
	await page.locator('.sec[data-tab="following"]').first().click();
	await page.locator('.shelf .desk[data-desk="news"] .chev').click();
	await expect(page.locator('.shelf .desk.lv1', { hasText: 'Science' })).toBeVisible();
	await page.locator('.shelf .desk.lv1', { hasText: 'Science' }).click();
	await page.getByRole('button', { name: 'Settings for Science' }).click();
	await page.getByRole('dialog', { name: 'Science settings' }).getByRole('radio', { name: 'Less' }).click();
	await page.keyboard.press('Escape');
	await page.locator('.sec[data-tab="settings"]').first().click();
	await expect(preview).toContainText('Sections changed since this preview');
	await page.getByRole('button', { name: 'Preview routing' }).click();
	await expect(preview).not.toContainText('Sections changed since this preview');
});

test('add source: a new link names its usual section instead of promising Unsorted', async ({ page }) => {
	await reset(page);
	await goto(page);
	await page.keyboard.press('Control+k');
	const dialog = page.getByRole('dialog', { name: 'Add source to After Hours' });
	await expect(dialog).toBeVisible();
	const input = dialog.getByLabel('Paste a link, or type to find');
	await input.fill('https://www.bonappetit.com/feed/rss');
	await input.press('Enter');
	await expect(dialog).toContainText('New source: https://www.bonappetit.com/feed/rss');
	await expect(dialog).not.toContainText('Unsorted');
	await expect(dialog).not.toContainText('waits in');
	await expect(dialog).toContainText('usual section');
});

test('add source: Escape returns focus to the control that opened it', async ({ page }) => {
	await reset(page);
	await goto(page);
	const trigger = page.locator('.addtop');
	await trigger.focus();
	await page.keyboard.press('Control+k');
	const dialog = page.getByRole('dialog', { name: 'Add source to After Hours' });
	await expect(dialog).toBeVisible();
	await page.keyboard.press('Escape');
	await expect(dialog).toHaveCount(0);
	await expect(trigger).toBeFocused();
});

test('source actions: arrow keys move focus inside the menu', async ({ page }) => {
	await reset(page);
	await goto(page);
	await page.locator('#list').focus();
	await page.keyboard.press('Shift+F10');
	const menu = page.getByRole('menu');
	await expect(menu).toBeVisible();
	const first = menu.getByRole('menuitem', { name: 'Open details' });
	await expect(first).toBeFocused();
	await page.keyboard.press('ArrowDown');
	await expect(menu.getByRole('menuitem', { name: 'Move…' })).toBeFocused();
	await page.keyboard.press('ArrowUp');
	await expect(first).toBeFocused();
});

test('source actions: header Undo clears the action toast instead of stacking a duplicate', async ({ page }) => {
	await reset(page);
	await goto(page);
	await page.getByLabel('Actions for The Long Margin').click();
	await page.getByRole('menuitem', { name: 'Stop following' }).click();
	await expect(page.locator('.toast').last()).toContainText('Removed The Long Margin');
	const headerUndo = page.getByRole('button', { name: 'Undo: Removed The Long Margin' });
	await expect(headerUndo).toBeEnabled();
	await headerUndo.click();
	await expect(page.locator('.toast').last()).toContainText('Undid: Removed The Long Margin');
	await expect(page.locator('.toast')).toHaveCount(1);
});

test('phone: max scroll keeps panes above the tab bar and Settings hides the Add source FAB', async ({ browser }) => {
	const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });
	const page = await ctx.newPage();
	await reset(page);
	await goto(page, 'hour=11&tab=settings');
	await expect(page.locator('.fab')).toBeHidden();
	await page.locator('.ps-settings-scroll').evaluate((el) => { el.scrollTop = el.scrollHeight; });
	const settingsBoxes = await page.evaluate(() => {
		const footer = document.querySelector('.ps-appear-bare .frontpage footer') as HTMLElement | null;
		const tabs = document.querySelector('.ps-root .tabs') as HTMLElement | null;
		const scroller = document.querySelector('.ps-settings-scroll') as HTMLElement | null;
		return {
			footerBottom: footer?.getBoundingClientRect().bottom ?? -1,
			scrollerBottom: scroller?.getBoundingClientRect().bottom ?? -1,
			tabTop: tabs?.getBoundingClientRect().top ?? -1
		};
	});
	expect(settingsBoxes.scrollerBottom).toBeLessThanOrEqual(settingsBoxes.tabTop + 0.5);
	expect(settingsBoxes.footerBottom).toBeLessThanOrEqual(settingsBoxes.tabTop + 0.5);
	for (const id of [
		'30000000-0000-4000-8000-000000000002',
		'30000000-0000-4000-8000-000000000004',
		'30000000-0000-4000-8000-000000000005',
		'30000000-0000-4000-8000-000000000006',
		'30000000-0000-4000-8000-000000000007',
		'30000000-0000-4000-8000-000000000008',
		'30000000-0000-4000-8000-000000000009'
	]) {
		await page.request.delete(FAKE_API + '/v1/papers/' + PROFILE + '/sources/' + id, { headers: { cookie: 'tdt_session=e2e' } });
	}
	await goto(page, 'hour=11&tab=following');
	const invite = page.locator('.invite .btn.primary');
	await expect(invite).toBeVisible();
	const followingHit = await page.evaluate(() => {
		const button = document.querySelector('.invite .btn.primary') as HTMLElement | null;
		const tabs = document.querySelector('.ps-root .tabs') as HTMLElement | null;
		if (!button || !tabs) return null;
		const b = button.getBoundingClientRect();
		const t = tabs.getBoundingClientRect();
		const hit = document.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2);
		return { bottom: b.bottom, tabTop: t.top, hit: hit?.closest('button')?.textContent?.trim() ?? '' };
	});
	expect(followingHit?.bottom ?? 9999).toBeLessThanOrEqual((followingHit?.tabTop ?? 0) + 0.5);
	expect(followingHit?.hit).toContain('Add source');
	await ctx.close();
});

test('phone: source actions menu items are at least 44px tall', async ({ browser }) => {
	const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });
	const page = await ctx.newPage();
	await reset(page);
	await goto(page);
	await page.tap('#row-30000000-0000-4000-8000-000000000009 .kebab');
	const items = page.getByRole('menuitem');
	await expect(items.first()).toBeVisible();
	const heights = await items.evaluateAll((els) => els.map((el) => el.getBoundingClientRect().height));
	expect(heights.every((height) => height >= 44)).toBe(true);
	await ctx.close();
});

test('scale: 3,000 sources render a window, not 3,000 nodes', async ({ page }) => {
	mockState.clear();
	const res = await page.request.post(`${FAKE_API}/__seed-scale?count=3000`, {
		headers: { cookie: 'tdt_session=e2e' }
	});
	expect(res.ok()).toBeTruthy();
	await page.context().addCookies([{ name: 'tdt_session', value: 'e2e', url: origin }]);
	await goto(page);
	await expect(page.locator('.band')).toContainText('3,000');
	const rows = await page.locator('.row').count();
	expect(rows).toBeLessThan(80);
	await page.waitForLoadState('networkidle');
	                                                                     
	                                            
	await page.locator('#q').fill('Scale Source 299');
	for (let attempt = 0; attempt < 4; attempt++) {
		if ((await page.locator('#q').inputValue()) === 'Scale Source 299') break;
		await page.waitForTimeout(400);
		await page.locator('#q').fill('Scale Source 299');
	}
	                                                                   
	                                                                       
	await expect(page.locator('.row', { hasText: 'Scale Source 0299' })).toBeVisible();
	await expect(page.locator('.band')).toContainText('13 of 3,000');
	expect(await page.locator('.row').count()).toBeLessThan(80);
	mockState.clear();
	await page.request.post(`${FAKE_API}/__layout-reset?profile=${PROFILE}`, {
		headers: { cookie: 'tdt_session=e2e' }
	});
});
