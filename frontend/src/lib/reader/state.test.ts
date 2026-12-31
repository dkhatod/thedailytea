import { describe, expect, it, vi } from 'vitest';
import { PLACED } from '../server/fixtures';
import { ReaderState } from './state.svelte';
import { editionHeadHints } from './readPathHints';
import { orderedPrimitives, type ReaderPagePlan, type Palette } from '../curated/page-plan';
import type { FrameSelection } from '../layout/frames';
import type { EditionPageData } from '../layout/types';

const DATA: EditionPageData = {
	slug: 'placed',
	edition: PLACED,
	previous: null,
	next: null,
	editions: [],
	hasMore: false
} as EditionPageData;

/**
 * The model, without a browser. This is what the split bought: the reader's
 * state and geometry can be built and driven directly, so a rung change is a
 * unit test instead of a Playwright round trip.
 */
function reader() {
	const state = new ReaderState(DATA, null);
	state.load({ matches: false }, 1440);
	return state;
}

/** The plan the reader fetches after it mounts: two pages, and nothing drawn on them. */
const PALETTE: Palette = {
	stock: '#ffffff',
	accent: '#111111',
	paper: '#ffffff',
	ink: '#111111',
	chalk: '#f4f4f4',
	soft: '#777777'
};
const PLAN: ReaderPagePlan = {
	schema_version: '1',
	edition_id: 'placed',
	frame_id: 'a4',
	palette: PALETTE,
	pages: [
		{ n: 1, role: 'cover', primitives: [] },
		{ n: 2, role: 'body', section: 'read', primitives: [] }
	]
};
const PLAN_URL = '/api/editions/placed/plan/a4';
const FRAMES: FrameSelection = [
	{ frameId: 'a4', minWidthPx: 700 },
	{ frameId: 'phone', minWidthPx: 0 }
];

/** The pathname of a fetch url, without the page query the split reader adds. */
const urlPath = (url: string) => new URL(url, 'https://paper.test').pathname;

/** A reader for a curated edition: the payload names the plan's url and no plan. */
function curated() {
	const state = new ReaderState(
		{
			...DATA,
			edition: { ...PLACED, composerVersion: 'curated/1', planUrl: PLAN_URL, frames: FRAMES }
		} as EditionPageData,
		null
	);
	state.load({ matches: false }, 1440);
	return state;
}

describe('the reader model', () => {
	it('puts every page on the desk and pairs them in reading order', () => {
		const r = reader();
		expect(r.pages.map((page) => page.key)).toEqual(['A1', 'A2', 'B1', 'C1', 'D1']);
		expect(r.desk.groups.map((group) => group.keys)).toEqual([
			['A1', 'A2'],
			['B1', 'C1'],
			['D1']
		]);
	});

	it('treats the magazine cover as the gallery rung, and the shelf as the other modes', () => {
		const r = reader();
		expect(r.mode).toBe('newspaper');
		r.stop = 'shelf';
		expect(r.gallery).toBe(true);
		r.stop = 'group';
		r.settings = r.settingsForMode('magazine');
		expect(r.mode).toBe('magazine');
		expect(r.gallery).toBe(false);
		r.cover = true;
		expect(r.gallery).toBe(true);
	});

	it('re-flows the desk to one page per turn on a phone', () => {
		const r = reader();
		r.settings = r.settingsForMode('magazine');
		expect(r.narrow).toBe(false);
		expect(r.spreadKeys(1)).toHaveLength(2);
		r.viewport = { w: 390, h: 844 };
		expect(r.narrow).toBe(true);
		expect(r.spreadKeys(1)).toHaveLength(1);
	});

	it('reads stillness from the saved setting as well as the system', () => {
		const r = reader();
		expect(r.reduced).toBe(false);
		r.systemStill = true;
		expect(r.reduced).toBe(true);
		r.systemStill = false;
		r.setMotion('reduce');
		expect(r.reduced).toBe(true);
	});

	it('names the rung, and the section a sheet is in', () => {
		const r = reader();
		expect(r.rangeLabel).toBe('A1–A2');
		expect(r.sectionOf(r.pages[0])).toBe(r.sectionTitles.get(r.pages[0].sectionKey));
		r.stop = 'shelf';
		expect(r.rangeLabel).toBe('All pages');
	});

	it('draws the pages of the plan it reads after it was built', async () => {
		// The plan left the page payload for a url (ADR-0089 §7): the read lands after the
		// model exists, so the derived pages must see it. They did not, twice, and the paper
		// drew its reading-order fallback forever.
		const asked: string[] = [];
		const inits: RequestInit[] = [];
		vi.stubGlobal('fetch', async (url: string, init?: RequestInit) => {
			asked.push(url);
			inits.push(init ?? {});
			return new Response(JSON.stringify(PLAN), { status: 200 });
		});
		const r = curated();
		// Before the read lands, the reader draws what its payload names, as a legacy one does.
		expect(r.pages.map((page) => page.key)).toEqual(['A1', 'A2', 'B1', 'C1', 'D1']);
		await r.planRead;
		expect(asked).toEqual([`${PLAN_URL}?page=1`]);
		// The request is the one the edition head preloaded: same URL, same credentials mode.
		const preload = editionHeadHints({
			slug: 'placed',
			planUrl: PLAN_URL,
			frames: FRAMES,
			previous: null
		}).preloads.find((hint) => hint.as === 'fetch' && hint.media === '(min-width: 700px)');
		expect(asked[0]).toBe(preload?.href);
		expect(preload?.crossorigin).toBe('use-credentials');
		expect(inits[0]).toMatchObject({ credentials: 'include' });
		expect(r.pages.map((page) => page.key)).toEqual(['P1', 'P2']);
		expect(r.pageSize).toEqual({ w: 794, h: 1123 });
		vi.unstubAllGlobals();
	});

	it('keeps the pages it has when the plan read fails', async () => {
		// A sheet drawn from the placements is a worse paper than the plan, and a better
		// paper than an error: a failed read leaves the reader exactly where it was.
		vi.stubGlobal('fetch', async () => new Response('nope', { status: 502 }));
		const r = curated();
		await r.planRead;
		expect(r.pages.map((page) => page.key)).toEqual(['A1', 'A2', 'B1', 'C1', 'D1']);
		vi.unstubAllGlobals();
	});

	it('asks for no plan when the payload names none', async () => {
		// A legacy edition never pays for a request it cannot use.
		const asked: string[] = [];
		vi.stubGlobal('fetch', async (url: string) => {
			asked.push(url);
			return new Response(JSON.stringify(PLAN), { status: 200 });
		});
		await reader().planRead;
		expect(asked).toEqual([]);
		vi.unstubAllGlobals();
	});

	it('owns its timers, so teardown can stop the paper', () => {
		const r = reader();
		let fired = false;
		r.after('probe', 10, () => (fired = true));
		r.stopMotion();
		return new Promise((resolve) =>
			setTimeout(() => {
				expect(fired).toBe(false);
				resolve(null);
			}, 30)
		);
	});
});

describe('the placed fixture declaration', () => {
	it('loads the placed plan at phone width without requesting or reporting a missing phone frame', async () => {
		const asked: string[] = [];
		vi.stubGlobal('fetch', async (url: string) => {
			asked.push(url);
			return urlPath(url).endsWith('/a4')
				? new Response(JSON.stringify({ ...PLAN, frame_id: 'a4' }))
				: new Response('', { status: 404 });
		});
		const r = new ReaderState(
			{ ...DATA, edition: { ...PLACED, planUrl: PLAN_URL } } as EditionPageData,
			null
		);
		r.load({ matches: false }, 390);
		await r.planRead;
		expect(r.plan?.frame_id).toBe('a4');
		expect(r.frameNotice).toBeNull();
		expect(asked).toEqual([`${PLAN_URL}?page=1`]);
		vi.unstubAllGlobals();
	});
});

describe('responsive plans', () => {
 it('loads phone initially and requests A4 independently for print', async () => {
  const asked: string[] = [];
  vi.stubGlobal('fetch', async (url: string) => {
   asked.push(url);
   return new Response(JSON.stringify({ ...PLAN, frame_id: urlPath(url).endsWith('/phone') ? 'phone' : 'a4' }));
  });
  const r = new ReaderState({ ...DATA, edition: { ...PLACED, planUrl: PLAN_URL, frames: FRAMES } } as EditionPageData, null);
  r.load({ matches: false }, 390);
  await r.planRead;
  expect(r.plan?.frame_id).toBe('phone');
  expect(asked).toContain(`${PLAN_URL.replace('/a4', '/phone')}?page=1`);
  expect(asked).toContain(PLAN_URL);
  const phonePreload = editionHeadHints({
   slug: 'placed',
   planUrl: PLAN_URL,
   frames: FRAMES,
   previous: null
  }).preloads.find((hint) => hint.as === 'fetch' && hint.media === '(width < 700px)');
  expect(asked[0]).toBe(phonePreload?.href);
  vi.unstubAllGlobals();
 });
 it('selects 699 phone and 700/701 a4 from the edition declaration', async () => {
  for (const [width, frame] of [[699, 'phone'], [700, 'a4'], [701, 'a4']] as const) {
   const asked: string[] = [];
   vi.stubGlobal('fetch', async (url: string) => {
    asked.push(url);
    return new Response(JSON.stringify({ ...PLAN, frame_id: urlPath(url).split('/').pop() }));
   });
   const r = new ReaderState({ ...DATA, edition: { ...PLACED, planUrl: PLAN_URL, frames: FRAMES } } as EditionPageData, null);
   r.load({ matches: false }, width);
   await r.planRead;
   expect(r.plan?.frame_id).toBe(frame);
   expect(asked[0]).toBe(`${PLAN_URL.replace('/a4', `/${frame}`)}?page=1`);
  }
  vi.unstubAllGlobals();
 });
 it('switches frame when only the declaration thresholds change', async () => {
  for (const [width, frame] of [[750, 'phone'], [800, 'a4']] as const) {
   const asked: string[] = [];
   const frames: FrameSelection = [
    { frameId: 'a4', minWidthPx: 800 },
    { frameId: 'phone', minWidthPx: 0 }
   ];
   vi.stubGlobal('fetch', async (url: string) => {
    asked.push(url);
    return new Response(JSON.stringify({ ...PLAN, frame_id: urlPath(url).split('/').pop() }));
   });
   const r = new ReaderState(
    { ...DATA, edition: { ...PLACED, planUrl: PLAN_URL, frames } } as EditionPageData,
    null
   );
   r.load({ matches: false }, width);
   await r.planRead;
   expect(r.plan?.frame_id).toBe(frame);
   expect(asked[0]).toBe(`${PLAN_URL.replace('/a4', `/${frame}`)}?page=1`);
  }
  vi.unstubAllGlobals();
 });
 it('selects a third declared frame and reads its plan', async () => {
  const asked: string[] = [];
  const frames: FrameSelection = [
   { frameId: 'phone', minWidthPx: 0 },
   { frameId: 'a4', minWidthPx: 700 },
   { frameId: 'tablet', minWidthPx: 1000 }
  ];
  vi.stubGlobal('fetch', async (url: string) => {
   asked.push(url);
   return new Response(JSON.stringify({ ...PLAN, frame_id: urlPath(url).split('/').pop() }));
  });
  const r = new ReaderState(
   { ...DATA, edition: { ...PLACED, planUrl: PLAN_URL, frames } } as EditionPageData,
   null
  );
  r.load({ matches: false }, 1100);
  await r.planRead;
  expect(r.plan?.frame_id).toBe('tablet');
  expect(asked[0]).toBe(`${PLAN_URL.replace('/a4', '/tablet')}?page=1`);
  expect(asked).toContain(PLAN_URL);
  vi.unstubAllGlobals();
 });
 it('falls back to the print frame when another declared frame is unavailable', async () => {
  const asked: string[] = [];
  const frames: FrameSelection = [
   { frameId: 'phone', minWidthPx: 0 },
   { frameId: 'a4', minWidthPx: 700 },
   { frameId: 'tablet', minWidthPx: 1000 }
  ];
  vi.stubGlobal('fetch', async (url: string) => {
   asked.push(url);
   return urlPath(url).endsWith('/tablet')
    ? new Response('', { status: 404 })
    : new Response(JSON.stringify({ ...PLAN, frame_id: urlPath(url).split('/').pop() }));
  });
  const r = new ReaderState(
   { ...DATA, edition: { ...PLACED, planUrl: PLAN_URL, frames } } as EditionPageData,
   null
  );
  r.load({ matches: false }, 1100);
  await r.planRead;
  expect(r.plan?.frame_id).toBe('a4');
  expect(r.frameNotice).toContain('tablet edition is not available');
  expect(asked[0]).toBe(`${PLAN_URL.replace('/a4', '/tablet')}?page=1`);
  vi.unstubAllGlobals();
 });
 it('refuses to load a plan when the declaration is missing or invalid', async () => {
  for (const frames of [
   undefined,
   [{ frameId: 'a4', minWidthPx: 700 }, { frameId: 'phone', minWidthPx: 700 }]
  ] as (FrameSelection | undefined)[]) {
   const asked: string[] = [];
   vi.stubGlobal('fetch', async (url: string) => {
    asked.push(url);
    return new Response(JSON.stringify(PLAN));
   });
   const r = new ReaderState(
    { ...DATA, edition: { ...PLACED, planUrl: PLAN_URL, frames } } as EditionPageData,
    null
   );
   r.load({ matches: false }, 1440);
   await r.planRead;
   expect(asked).toEqual([]);
   expect(r.plan).toBeNull();
   expect(r.frameNotice).toContain('could not be loaded');
  }
  vi.unstubAllGlobals();
 });
 it('switches the stored frame on resize and keeps the logical page', async () => {
  const withStories = (frame: string, groups: string[][]): ReaderPagePlan => ({
   ...PLAN,
   frame_id: frame,
   pages: groups.map((ids, index) => ({
    n: index + 1,
    role: 'body',
    primitives: [],
    blocks: ids.map((item_id) => ({ item_id, group_id: item_id, part: 1, of_parts: 1 }))
   }))
  });
  const a4 = withStories('a4', [['a'], ['b', 'c'], ['d']]);
  const phone = withStories('phone', [['a'], ['b', 'c'], ['d']]);
  vi.stubGlobal('fetch', async (url: string) => new Response(JSON.stringify(urlPath(url).endsWith('/phone') ? phone : a4)));
  const r = new ReaderState({ ...DATA, edition: { ...PLACED, composerVersion: 'curated/1', planUrl: PLAN_URL, frames: FRAMES } } as EditionPageData, null);
  r.load({ matches: false }, 794);
  await r.planRead;
  r.gi = r.groupFor(1);
  await r.selectFrame(390);
  expect(r.plan?.frame_id).toBe('phone');
  expect(r.currentPageIndex()).toBe(1);
  expect(r.pendingFrame).toBeNull();
  expect(r.frameNotice).toBeNull();
  vi.unstubAllGlobals();
 });
 it('falls back to the proportional page when a resized frame has no shared story', async () => {
  vi.stubGlobal('fetch', async (url: string) => new Response(JSON.stringify({ ...PLAN, frame_id: urlPath(url).endsWith('/phone') ? 'phone' : 'a4' })));
  const r = curated();
  await r.planRead;
  r.settings = r.settingsForMode('single');
  r.gi = 1;
  await r.selectFrame(390);
  expect(r.plan?.frame_id).toBe('phone');
  expect(r.currentPageIndex()).toBe(1);
  expect(r.pendingFrame).toBeNull();
  expect(r.frameNotice).toBeNull();
  vi.unstubAllGlobals();
 });
});

describe('frame request recovery', () => {
 it('falls back only when the phone frame is missing', async () => {
  vi.stubGlobal('fetch', async (url: string) => urlPath(url).endsWith('/phone')
   ? new Response('', { status: 404 }) : new Response(JSON.stringify(PLAN)));
  const r = new ReaderState({ ...DATA, edition: { ...PLACED, planUrl: PLAN_URL, frames: FRAMES } } as EditionPageData, null);
  r.load({ matches: false }, 390);
  await r.planRead;
  expect(r.plan?.frame_id).toBe('a4');
  expect(r.frameNotice).toContain('not available');
  vi.unstubAllGlobals();
 });
 it('retries an empty first plan response with a reload before treating it as a failure', async () => {
  const calls: { url: string; init?: RequestInit }[] = [];
  vi.stubGlobal('fetch', async (url: string, init?: RequestInit) => {
   calls.push({ url, init });
   if (calls.length === 1) return new Response(new Uint8Array(0), { status: 200 });
   return new Response(JSON.stringify(PLAN));
  });
  const r = curated();
  await r.planRead;
  expect(r.plan).not.toBeNull();
  expect(r.pages.map((page) => page.key)).toEqual(['P1', 'P2']);
  expect(r.frameNotice).toBeNull();
  expect(calls.map((call) => call.url)).toEqual([`${PLAN_URL}?page=1`, `${PLAN_URL}?page=1`]);
  expect(calls[0].init).toMatchObject({ credentials: 'include' });
  expect(calls[1].init).toMatchObject({ credentials: 'include', cache: 'reload' });
  vi.unstubAllGlobals();
 });
 it('retries an empty later page slice before showing an error', async () => {
  const slice = (n: number) => JSON.stringify({ ...PLAN, page_count: 2, pages: [PLAN.pages[n - 1]] });
  let pageTwo = 0;
  const calls: string[] = [];
  vi.stubGlobal('fetch', async (url: string) => {
   calls.push(url);
   const page = new URL(url, 'https://paper.test').searchParams.get('page');
   if (page === '1') return new Response(slice(1));
   if (page === '2') {
    pageTwo++;
    return pageTwo === 1 ? new Response(new Uint8Array(0), { status: 200 }) : new Response(slice(2));
   }
   return new Response('', { status: 404 });
  });
  const r = curated();
  await r.planRead;
  expect(pageTwo).toBe(2);
  expect(r.plan?.pages.map((page) => page.n)).toEqual([1, 2]);
  expect(r.frameNotice).toBeNull();
  expect(calls).toEqual([`${PLAN_URL}?page=1`, `${PLAN_URL}?page=2`, `${PLAN_URL}?page=2`]);
  vi.unstubAllGlobals();
 });
 it('reports transient failures after bounded retries rather than treating them as missing frames', async () => {
  const calls: string[] = [];
  const inits: RequestInit[] = [];
  vi.stubGlobal('fetch', async (url: string, init?: RequestInit) => {
   calls.push(url);
   inits.push(init ?? {});
   return new Response('', { status: 503 });
  });
  const r = new ReaderState({ ...DATA, edition: { ...PLACED, planUrl: PLAN_URL, frames: FRAMES } } as EditionPageData, null);
  r.load({ matches: false }, 390);
  await r.planRead;
  const phone = `${PLAN_URL.replace('/a4', '/phone')}?page=1`;
  expect(calls).toEqual([phone, phone, phone]);
  expect(inits[0]).toMatchObject({ credentials: 'include' });
  expect(inits[1]).toMatchObject({ credentials: 'include', cache: 'reload' });
  expect(inits[2]).toMatchObject({ credentials: 'include', cache: 'reload' });
  expect(r.frameNotice).toContain('Try again');
  vi.unstubAllGlobals();
 });
 it('ignores a late response from the previous width', async () => {
  let resolvePhone!: (response: Response) => void;
  vi.stubGlobal('fetch', (url: string) => urlPath(url).endsWith('/phone')
   ? new Promise<Response>((resolve) => { resolvePhone = resolve; })
   : Promise.resolve(new Response(JSON.stringify(PLAN))));
  const r = new ReaderState({ ...DATA, edition: { ...PLACED, planUrl: PLAN_URL, frames: FRAMES } } as EditionPageData, null);
  r.load({ matches: false }, 390);
  const first = r.planRead;
  await r.selectFrame(800);
  resolvePhone(new Response(JSON.stringify({ ...PLAN, frame_id: 'phone' })));
  await first;
  expect(r.plan?.frame_id).toBe('a4');
  vi.unstubAllGlobals();
 });
});

describe('review regressions', () => {
 it('keeps usable pages when the successful plan is empty', async () => {
  vi.stubGlobal('fetch', async () => new Response(JSON.stringify({ ...PLAN, pages: [] })));
  const r = curated();
  await r.planRead;
  expect(r.plan).toBeNull();
  expect(r.pages.length).toBeGreaterThan(0);
  expect(r.frameNotice).toContain('could not be loaded');
  vi.unstubAllGlobals();
 });
 it('surfaces the independent print failure after a resize frame switch', async () => {
  let failPrint!: (r: Response) => void;
  let count = 0;
  vi.stubGlobal('fetch', (url: string) => {
   if (urlPath(url).endsWith('/phone')) return Promise.resolve(new Response(JSON.stringify({ ...PLAN, frame_id: 'phone' })));
   if (++count === 1) return Promise.resolve(new Response(JSON.stringify(PLAN)));
   return new Promise<Response>((resolve) => { failPrint = resolve; });
  });
  const r = curated();
  await r.planRead;
  r.printPlan = null;
  await r.selectFrame(390);
  expect(r.plan?.frame_id).toBe('phone');
  expect(r.pendingFrame).toBeNull();
  expect(r.frameNotice).toBeNull();
  failPrint(new Response('', { status: 503 }));
  await new Promise((resolve) => setTimeout(resolve, 0));
  expect(r.printNotice).toContain('A4 print edition could not be loaded');
  vi.unstubAllGlobals();
 });
 it('rejects a plan from a different inline edition identity', async () => {
  vi.stubGlobal('fetch', async () => new Response(JSON.stringify({ ...PLAN, edition_id: 'other' })));
  const r = new ReaderState({ ...DATA, edition: { ...PLACED, pagePlan: PLAN, planUrl: PLAN_URL } } as EditionPageData, null);
  r.load({ matches: false }, 1440);
  await r.planRead;
  expect(r.plan?.edition_id).toBe('placed');
  expect(r.frameNotice).toContain('could not be loaded');
  vi.unstubAllGlobals();
 });
});

describe('remembered curated positions', () => {
 it('restores the same frame only after the async plan lands', async () => {
  const saved: Record<string, string> = { 'tdt-reader-pos-v1': JSON.stringify({ [`${PLACED.paperName}|${PLACED.localDate}`]: { index: 2, frame: 'a4' } }) };
  vi.stubGlobal('localStorage', { getItem: (key: string) => saved[key] ?? null, setItem: (key: string, value: string) => { saved[key] = value; } });
  let resolve!: (response: Response) => void;
  vi.stubGlobal('fetch', () => new Promise<Response>((done) => { resolve = done; }));
  const r = curated();
  r.remember();
  resolve(new Response(JSON.stringify({ ...PLAN, pages: [...PLAN.pages, { ...PLAN.pages[1], n: 3 }] })));
  await r.planRead;
  expect(r.currentPageIndex()).toBe(2);
  vi.unstubAllGlobals();
 });
});

it('does not apply a saved phone index to the initial A4 plan', async () => {
 const saved: Record<string, string> = { 'tdt-reader-pos-v1': JSON.stringify({ [`${PLACED.paperName}|${PLACED.localDate}`]: { index: 2, frame: 'phone' } }) };
 vi.stubGlobal('localStorage', { getItem: (key: string) => saved[key] ?? null, setItem: (key: string, value: string) => { saved[key] = value; } });
 vi.stubGlobal('fetch', async () => new Response(JSON.stringify({ ...PLAN, pages: [...PLAN.pages, { ...PLAN.pages[1], n: 3 }] })));
 const r = curated();
 await r.planRead;
 expect(r.currentPageIndex()).toBe(0);
 vi.unstubAllGlobals();
});

it('asks before replacing the page if the reader interacts during the initial request', async () => {
 let resolve!: (response: Response) => void;
 vi.stubGlobal('fetch', () => new Promise<Response>((done) => { resolve = done; }));
 const r = curated();
 r.interacted = true;
 r.gi = 1;
 resolve(new Response(JSON.stringify(PLAN)));
 await r.planRead;
 expect(r.plan).toBeNull();
 expect(r.pendingFrame).not.toBeNull();
 expect(r.frameNotice).toContain('could not be matched');
 expect(r.gi).toBe(1);
 r.switchFrameFromStart();
 expect(r.plan?.frame_id).toBe('a4');
 vi.unstubAllGlobals();
});

describe('the split page plan (ADR-0197)', () => {
	const PAGES = [
		{ n: 1, role: 'cover' as const, primitives: [] },
		{ n: 2, role: 'body' as const, section: 'read', primitives: [] },
		{ n: 3, role: 'body' as const, section: 'read', primitives: [] }
	];
	const THREE: ReaderPagePlan = { ...PLAN, page_count: 3, pages: PAGES };
	const slice = (n: number) => ({ ...THREE, pages: [PAGES[n - 1]] });
	const pageOf = (url: string) => {
		const parsed = new URL(url, 'https://paper.test');
		return { value: parsed.searchParams.get('page'), path: parsed.pathname };
	};

	it('asks for the first page, then each remaining page one at a time', async () => {
		const asked: string[] = [];
		vi.stubGlobal('fetch', async (url: string) => {
			asked.push(url);
			const n = Number(pageOf(url).value);
			return new Response(JSON.stringify(slice(n)));
		});
		const r = curated();
		await r.planRead;
		expect(asked).toEqual([
			`${PLAN_URL}?page=1`,
			`${PLAN_URL}?page=2`,
			`${PLAN_URL}?page=3`
		]);
		expect(r.plan?.pages.map((page) => page.n)).toEqual([1, 2, 3]);
		expect(r.pages.map((page) => page.key)).toEqual(['P1', 'P2', 'P3']);
		vi.unstubAllGlobals();
	});

	it('restores the remembered page once the split plan has all its pages', async () => {
		const FIVE: ReaderPagePlan = {
			...PLAN,
			page_count: 5,
			pages: [1, 2, 3, 4, 5].map((n) => ({ n, role: 'body' as const, primitives: [] }))
		};
		const key = `${PLACED.paperName}|${PLACED.localDate}`;
		const saved: Record<string, string> = {
			'tdt-reader-pos-v1': JSON.stringify({ [key]: { frames: { a4: 2 } } })
		};
		vi.stubGlobal('localStorage', {
			getItem: (name: string) => saved[name] ?? null,
			setItem: (name: string, value: string) => {
				saved[name] = value;
			}
		});
		let releasePageTwo!: () => void;
		vi.stubGlobal('fetch', (url: string) => {
			const n = Number(pageOf(url).value);
			const sliceN = { ...FIVE, pages: [FIVE.pages[n - 1]], reading_order: [] };
			if (n === 2) {
				return new Promise<Response>((resolve) => {
					releasePageTwo = () => resolve(new Response(JSON.stringify(sliceN)));
				});
			}
			return Promise.resolve(new Response(JSON.stringify(sliceN)));
		});
		const r = curated();
		await new Promise((resolve) => setTimeout(resolve, 0));
		expect(r.plan?.pages.map((page) => page.n)).toEqual([1]);
		r.gi = r.groupFor(r.currentPageIndex());
		r.remember();
		expect(JSON.parse(saved['tdt-reader-pos-v1'])[key]).toEqual({ frames: { a4: 2 } });
		releasePageTwo();
		await r.planRead;
		expect(r.plan?.pages.map((page) => page.n)).toEqual([1, 2, 3, 4, 5]);
		expect(r.currentPageIndex()).toBe(2);
		expect(r.rangeLabel).toBe('P3–P4');
		vi.unstubAllGlobals();
	});

	it('keeps the page the reader turns to while later slices are arriving', async () => {
		const FIVE: ReaderPagePlan = {
			...PLAN,
			page_count: 5,
			pages: [1, 2, 3, 4, 5].map((n) => ({ n, role: 'body' as const, primitives: [] }))
		};
		const key = `${PLACED.paperName}|${PLACED.localDate}`;
		const saved: Record<string, string> = {
			'tdt-reader-pos-v1': JSON.stringify({ [key]: { frames: { a4: 4 } } })
		};
		vi.stubGlobal('localStorage', {
			getItem: (name: string) => saved[name] ?? null,
			setItem: (name: string, value: string) => {
				saved[name] = value;
			}
		});
		let releasePageTwo!: () => void;
		vi.stubGlobal('fetch', (url: string) => {
			const n = Number(pageOf(url).value);
			const sliceN = { ...FIVE, pages: [FIVE.pages[n - 1]], reading_order: [] };
			if (n === 2) {
				return new Promise<Response>((resolve) => {
					releasePageTwo = () => resolve(new Response(JSON.stringify(sliceN)));
				});
			}
			return Promise.resolve(new Response(JSON.stringify(sliceN)));
		});
		const r = curated();
		await new Promise((resolve) => setTimeout(resolve, 0));
		expect(r.plan?.pages.map((page) => page.n)).toEqual([1]);
		r.interacted = true;
		r.gi = 1;
		releasePageTwo();
		await r.planRead;
		expect(r.plan?.pages.map((page) => page.n)).toEqual([1, 2, 3, 4, 5]);
		expect(r.gi).toBe(1);
		expect(r.currentPageIndex()).toBe(2);
		vi.unstubAllGlobals();
	});

	it('maps the visible page when switching frames during initial split slicing', async () => {
		const text = (id?: string) => ({
			type: 'text' as const,
			role: 'body' as const,
			x_px: 0,
			y_px: 0,
			w_px: 10,
			h_px: 5,
			...(id ? { item_id: id } : {})
		});
		const a4Pages = [1, 2, 3, 4, 5].map((n) => ({
			n,
			role: 'body' as const,
			primitives: n === 1 ? [text('story-A')] : []
		}));
		const phonePages = [1, 2, 3, 4, 5].map((n) => ({
			n,
			role: 'body' as const,
			primitives: n === 3 ? [text('story-A')] : []
		}));
		const key = `${PLACED.paperName}|${PLACED.localDate}`;
		const saved: Record<string, string> = {
			'tdt-reader-pos-v1': JSON.stringify({ [key]: { frames: { phone: 1 } } })
		};
		vi.stubGlobal('localStorage', {
			getItem: (name: string) => saved[name] ?? null,
			setItem: (name: string, value: string) => {
				saved[name] = value;
			}
		});
		let releaseA4PageTwo!: () => void;
		vi.stubGlobal('fetch', (url: string) => {
			const { value, path } = pageOf(url);
			if (path.endsWith('/phone')) {
				return Promise.resolve(
					new Response(JSON.stringify({ ...THREE, frame_id: 'phone', page_count: 5, pages: phonePages }))
				);
			}
			const n = Number(value);
			const sliceN = { ...THREE, page_count: 5, pages: [a4Pages[n - 1]], reading_order: [] };
			if (n === 2) {
				return new Promise<Response>((resolve) => {
					releaseA4PageTwo = () => resolve(new Response(JSON.stringify(sliceN)));
				});
			}
			return Promise.resolve(new Response(JSON.stringify(sliceN)));
		});
		const r = curated();
		await new Promise((resolve) => setTimeout(resolve, 0));
		expect(r.plan?.frame_id).toBe('a4');
		expect(r.plan?.pages.map((page) => page.n)).toEqual([1]);
		await r.selectFrame(390);
		expect(r.plan?.frame_id).toBe('phone');
		expect(r.plan?.pages.map((page) => page.n)).toEqual([1, 2, 3, 4, 5]);
		expect(r.currentPageIndex()).toBe(2);
		releaseA4PageTwo();
		vi.unstubAllGlobals();
	});

	it('does not overwrite the saved page while a slice failure leaves the plan partial', async () => {
		const FIVE: ReaderPagePlan = {
			...PLAN,
			page_count: 5,
			pages: [1, 2, 3, 4, 5].map((n) => ({ n, role: 'body' as const, primitives: [] }))
		};
		const key = `${PLACED.paperName}|${PLACED.localDate}`;
		const saved: Record<string, string> = {
			'tdt-reader-pos-v1': JSON.stringify({ [key]: { frames: { a4: 2 } } })
		};
		vi.stubGlobal('localStorage', {
			getItem: (name: string) => saved[name] ?? null,
			setItem: (name: string, value: string) => {
				saved[name] = value;
			}
		});
		vi.stubGlobal('fetch', async (url: string) => {
			const n = Number(pageOf(url).value);
			if (n === 2) return new Response('', { status: 503 });
			return new Response(JSON.stringify({ ...FIVE, pages: [FIVE.pages[n - 1]], reading_order: [] }));
		});
		const r = curated();
		await r.planRead;
		expect(r.plan?.pages.map((page) => page.n)).toEqual([1]);
		expect(r.frameNotice).toContain('Try again');
		r.remember();
		expect(JSON.parse(saved['tdt-reader-pos-v1'])[key]).toEqual({ frames: { a4: 2 } });
		vi.unstubAllGlobals();
	});

	it('restores the remembered page when a retry completes the split plan after a slice failure', async () => {
		const FIVE: ReaderPagePlan = {
			...PLAN,
			page_count: 5,
			pages: [1, 2, 3, 4, 5].map((n) => ({ n, role: 'body' as const, primitives: [] }))
		};
		const key = `${PLACED.paperName}|${PLACED.localDate}`;
		const saved: Record<string, string> = {
			'tdt-reader-pos-v1': JSON.stringify({ [key]: { frames: { a4: 2 } } })
		};
		vi.stubGlobal('localStorage', {
			getItem: (name: string) => saved[name] ?? null,
			setItem: (name: string, value: string) => {
				saved[name] = value;
			}
		});
		let failPageTwo = true;
		vi.stubGlobal('fetch', async (url: string) => {
			const raw = pageOf(url).value;
			if (raw === null) return new Response(JSON.stringify(FIVE));
			const n = Number(raw);
			if (n === 2 && failPageTwo) return new Response('', { status: 503 });
			return new Response(JSON.stringify({ ...FIVE, pages: [FIVE.pages[n - 1]], reading_order: [] }));
		});
		const r = curated();
		await r.planRead;
		expect(r.plan?.pages.map((page) => page.n)).toEqual([1]);
		failPageTwo = false;
		await r.selectFrame(1440, true);
		expect(r.plan?.pages.map((page) => page.n)).toEqual([1, 2, 3, 4, 5]);
		expect(r.currentPageIndex()).toBe(2);
		expect(r.rangeLabel).toBe('P3–P4');
		vi.unstubAllGlobals();
	});

	it('draws the first sheet before the rest of the pages arrive', async () => {
		let release!: (response: Response) => void;
		vi.stubGlobal('fetch', (url: string) => {
			if (pageOf(url).value === '1') {
				return Promise.resolve(new Response(JSON.stringify({ ...THREE, page_count: 2, pages: [PAGES[0]] })));
			}
			return new Promise<Response>((resolve) => {
				release = resolve;
			});
		});
		const r = curated();
		await new Promise((resolve) => setTimeout(resolve, 0));
		expect(r.plan?.pages.map((page) => page.n)).toEqual([1]);
		expect(r.pages.map((page) => page.key)).toEqual(['P1']);
		release(new Response(JSON.stringify({ ...THREE, page_count: 2, pages: [PAGES[1]] })));
		await r.planRead;
		expect(r.plan?.pages.map((page) => page.n)).toEqual([1, 2]);
		vi.unstubAllGlobals();
	});

	it("merges each slice's reading_order so a reordered page draws as the whole plan", async () => {
		const text = (x: number) => ({
			type: 'text' as const,
			role: 'body' as const,
			x_px: x,
			y_px: 0,
			w_px: 10,
			h_px: 5
		});
		const page2 = {
			n: 2,
			role: 'body' as const,
			section: 'read',
			primitives: [text(1), text(2)]
		};
		const reordered: ReaderPagePlan = {
			...THREE,
			pages: [PAGES[0], page2, PAGES[2]],
			reading_order: [
				{ page_n: 2, index: 1 },
				{ page_n: 2, index: 0 }
			]
		};
		// What the server's slice_plan sends: only that page's reading-order refs.
		const sliced = (n: number): ReaderPagePlan => ({
			...reordered,
			pages: [reordered.pages[n - 1]],
			reading_order: (reordered.reading_order ?? []).filter((ref) => ref.page_n === n)
		});
		vi.stubGlobal('fetch', async (url: string) =>
			new Response(JSON.stringify(sliced(Number(pageOf(url).value))))
		);
		const r = curated();
		await r.planRead;
		if (!r.plan) throw new Error('the plan did not load');
		const assembled = r.plan.pages[1];
		expect(assembled).toBeDefined();
		if (!assembled) return;
		expect(orderedPrimitives(reordered, reordered.pages[1]).map((p) => p.x_px)).toEqual([2, 1]);
		expect(orderedPrimitives(r.plan, assembled).map((p) => p.x_px)).toEqual([2, 1]);
		expect(r.plan.reading_order).toEqual(reordered.reading_order);
		vi.unstubAllGlobals();
	});

	it('keeps the pages already drawn when a later page fails, and lets a retry reload', async () => {
		const asked: string[] = [];
		let failPageTwo = true;
		vi.stubGlobal('fetch', async (url: string) => {
			asked.push(url);
			const raw = pageOf(url).value;
			if (raw === null) return new Response(JSON.stringify(THREE));
			const n = Number(raw);
			if (n === 2 && failPageTwo) return new Response('', { status: 503 });
			return new Response(JSON.stringify(slice(n)));
		});
		const r = curated();
		await r.planRead;
		expect(r.plan?.pages.map((page) => page.n)).toEqual([1]);
		expect(r.frameNotice).toContain('Try again');
		failPageTwo = false;
		asked.length = 0;
		await r.selectFrame(1440, true);
		expect(r.plan?.pages.map((page) => page.n)).toEqual([1, 2, 3]);
		vi.unstubAllGlobals();
	});

	it('reads the whole A4 plan for print while the phone plan is split', async () => {
		const phone: ReaderPagePlan = { ...THREE, frame_id: 'phone', page_count: 1, pages: [PAGES[0]] };
		vi.stubGlobal('fetch', async (url: string) => {
			const { value, path } = pageOf(url);
			if (path.endsWith('/phone')) return new Response(JSON.stringify(phone));
			if (value === null) return new Response(JSON.stringify(THREE));
			return new Response(JSON.stringify(slice(Number(value))));
		});
		const r = new ReaderState(
			{ ...DATA, edition: { ...PLACED, composerVersion: 'curated/1', planUrl: PLAN_URL, frames: FRAMES } } as EditionPageData,
			null
		);
		r.load({ matches: false }, 390);
		await r.planRead;
		await new Promise((resolve) => setTimeout(resolve, 0));
		expect(r.plan?.frame_id).toBe('phone');
		expect(r.plan?.pages.map((page) => page.n)).toEqual([1]);
		expect(r.printPlan?.frame_id).toBe('a4');
		expect(r.printPlan?.pages.map((page) => page.n)).toEqual([1, 2, 3]);
		vi.unstubAllGlobals();
	});
});

describe('the phone reading surface', () => {
	const PREF_PAIR = { pace: 'paper', pages: 2, text_size_px: 17, turn: 'slide', motion: 'auto' };
	const PHONE_PLAN: ReaderPagePlan = { ...PLAN, frame_id: 'phone' };

	function phone(prefs: typeof PREF_PAIR | null = PREF_PAIR) {
		const state = new ReaderState(
			{
				...DATA,
				edition: {
					...PLACED,
					composerVersion: 'curated/1',
					pagePlan: PHONE_PLAN,
					planUrl: PLAN_URL,
					frames: FRAMES
				}
			} as EditionPageData,
			prefs
		);
		state.load({ matches: false }, 390);
		state.viewport = { w: 390, h: 754 };
		return state;
	}

	it('keeps Newspaper one page per turn when the saved record pairs two', () => {
		const r = phone();
		expect(r.mode).toBe('newspaper');
		expect(r.narrow).toBe(true);
		expect(r.desk.groups.map((group) => group.keys)).toEqual([['P1'], ['P2']]);
		expect(r.spreadKeys(1)).toEqual(['P2']);
		expect(r.groupFor(1)).toBe(1);
	});

	it('opens the phone page near full width, not a half-width spread', () => {
		const r = phone();
		expect(r.frameCurrent().s).toBeGreaterThanOrEqual(0.85);
		expect(r.frameCurrent().s * 17).toBeGreaterThan(14);
	});

	it('pairs two pages again on a screen wide enough to hold them', () => {
		const r = phone();
		r.viewport = { w: 900, h: 900 };
		r.settings = { ...r.saved, pages: 2, pace: 'paper' };
		expect(r.narrow).toBe(false);
		expect(r.desk.groups.map((group) => group.keys)).toEqual([['P1', 'P2']]);
		expect(r.groupFor(1)).toBe(0);
	});

	it('uses one page per group below the pair floor for Magazine and Newspaper', () => {
		const r = phone();
		r.viewport = { w: 700, h: 900 };
		expect(r.narrow).toBe(true);
		expect(r.groupFor(1)).toBe(1);
	});
});
