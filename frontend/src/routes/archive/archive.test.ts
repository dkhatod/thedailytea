import { beforeEach, describe, expect, it, vi } from "vitest";
import { render } from "svelte/server";
import Archive from "./+page.svelte";
import { load, type ArchivePageData } from "./+page.server";
import { coverSize } from "./coverSize";
const api = vi.hoisted(() => vi.fn());
vi.mock("../../lib/server/api", () => ({
	apiFetch: api,
	messageFor: () => "Unavailable",
}));
const paper = { id: "paper/a", name: "My Tea", timezone: "UTC", as_of: "2026-10-26T12:00:00Z", today: "2026-10-26" };
const edition = {
	id: "edition",
	number: 7,
	local_date: "2026-10-26",
	composed_at: "2026-10-26T12:00:00Z",
	status: "ready",
	item_count: 4,
	cut_window_count: 0,
	cut_seen_count: 0,
	cut_count: 0,
};
function event(path = "/archive", session = "session") {
	return {
		url: new URL(`http://localhost${path}`),
		cookies: { get: () => session },
		setHeaders: vi.fn(),
		request: new Request("http://localhost/archive"),
		fetch: vi.fn(),
	} as unknown as Parameters<typeof load>[0];
}
function success(items = [edition], next_cursor: string | null = "older+/=") {
	api
		.mockResolvedValueOnce({ ok: true, data: paper })
		.mockResolvedValueOnce({ ok: true, data: { items, next_cursor } });
}
beforeEach(() => api.mockReset());
describe("archive loader", () => {
	it("requires authentication and prevents caching even on redirects", async () => {
		const request = event("/archive", "");
		await expect(load(request)).rejects.toMatchObject({
			status: 303,
			location: "/login",
		});
		expect(request.setHeaders).toHaveBeenCalledWith({
			"cache-control": "private, no-store",
		});
		expect(api).not.toHaveBeenCalled();
	});
	it("fetches exactly one finite page for the default paper", async () => {
		success();
		const request = event();
		expect(await load(request)).toMatchObject({
			paper,
			editions: [edition],
			nextCursor: "older+/=",
			view: "dashboard",
			cursor: null,
			error: null,
		});
		expect(api.mock.calls.map((call) => call[1])).toEqual([
			"/v1/papers/default",
			"/v1/papers/paper%2Fa/editions?limit=20",
		]);
		expect(request.setHeaders).toHaveBeenCalledWith({
			"cache-control": "private, no-store",
		});
	});
	it("forwards opaque cursors and normalizes unknown views", async () => {
		success([], null);
		expect(
			await load(event("/archive?view=list&cursor=a%2B%2F%3D")),
		).toMatchObject({
			view: "list",
			cursor: "a+/=",
			editions: [],
			nextCursor: null,
		});
		expect(api).toHaveBeenLastCalledWith(
			expect.anything(),
			"/v1/papers/paper%2Fa/editions?limit=20&cursor=a%2B%2F%3D",
		);
		success();
		expect(await load(event("/archive?view=unknown"))).toMatchObject({
			view: "dashboard",
		});
	});
	it.each([0, 1])(
		"redirects expired authentication at lookup %i",
		async (step) => {
			if (step) api.mockResolvedValueOnce({ ok: true, data: paper });
			api.mockResolvedValueOnce({ ok: false, status: 401 });
			await expect(load(event())).rejects.toMatchObject({
				status: 303,
				location: "/login",
			});
		},
	);
	it.each([0, 1])(
		"keeps failure distinct from empty at lookup %i",
		async (step) => {
			if (step) api.mockResolvedValueOnce({ ok: true, data: paper });
			api.mockResolvedValueOnce({ ok: false, status: 503 });
			expect(await load(event())).toMatchObject({
				editions: [],
				nextCursor: null,
				error: "Unavailable",
			});
		},
	);
	it("offers recovery for an invalid cursor", async () => {
		api.mockResolvedValueOnce({ ok: true, data: paper }).mockResolvedValueOnce({
			ok: false,
			status: 400,
			code: "invalid_cursor",
		});
		expect(await load(event("/archive?cursor=bad"))).toMatchObject({
			error: expect.stringContaining("bookmark is no longer valid"),
		});
	});
});
function html(overrides: Partial<ArchivePageData> = {}) {
	return render(Archive, {
		props: {
			data: {
				paper,
				editions: [edition],
				nextCursor: "older+/=",
				cursor: null,
				view: "dashboard",
				error: null,
				...overrides,
			},
		},
	}).body;
}
describe("cover sizing", () => {
	it.each([
		[0, 240, 360],
		[4, 240, 360],
		[5, 252, 390],
		[9, 252, 390],
		[10, 264, 420],
		[19, 264, 420],
		[20, 276, 450],
		[Number.MAX_SAFE_INTEGER, 276, 450],
	])("bounds count %s", (count, width, height) => {
		expect(coverSize(count)).toEqual({ width, height });
	});
	it.each([
		undefined,
		null,
		-1,
		NaN,
		Infinity,
		-Infinity,
		1.5,
		"20",
		{},
		Number.MAX_VALUE,
	])("uses an honest unknown fallback for %s", (count) => {
		expect(coverSize(count)).toEqual({ width: 252, height: 390 });
	});
	it("is deterministic and monotonically nondecreasing", () => {
		for (let count = 0; count < 100; count++) {
			expect(coverSize(count)).toEqual(coverSize(count));
			expect(coverSize(count + 1).height).toBeGreaterThanOrEqual(
				coverSize(count).height,
			);
			expect(coverSize(count + 1).width).toBeGreaterThanOrEqual(
				coverSize(count).width,
			);
		}
	});
});
describe("archive rendering", () => {
	it("renders one shelf and one rail after all covers with count-driven sizes", () => {
		const body = html({
			editions: [0, 5, 10, 20].map((item_count, i) => ({
				...edition,
				id: `edition-${i}`,
				number: i + 1,
				item_count,
			})),
		});
		expect(body.match(/class="shelf\b/g)).toHaveLength(1);
		expect(body.match(/class="rail\b/g)).toHaveLength(1);
		expect(body.match(/class="cover\b/g)).toHaveLength(4);
		for (const height of [360, 390, 420, 450])
			expect(body).toContain(`--cover-height: ${height}px`);
		expect(body.indexOf('class="rail')).toBeGreaterThan(
			body.lastIndexOf("</a>Read"),
		);
		expect(body.indexOf('class="rail')).toBeGreaterThan(
			body.lastIndexOf("20 items"),
		);
	});
	it("renders real reader links and shelf covers", () => {
		const body = html();
		expect(body).toContain('href="/papers/paper%2Fa/editions/7"');
		expect(body).toContain('class="cover');

		expect(body).toContain("4 items");
		expect(body).not.toContain("← Newest");
		expect(body).toContain("/archive?view=dashboard&amp;cursor=older%2B%2F%3D");
	});
	it("uses native view and paging links retaining the selected view and cursor", () => {
		const body = html({ view: "list", cursor: "current+/=" });
		expect(body).toContain(
			"/archive?view=dashboard&amp;cursor=current%2B%2F%3D",
		);
		expect(body).toContain("/archive?view=list&amp;cursor=older%2B%2F%3D");
		expect(body).toContain('href="/archive?view=list"');
		expect(body).toContain("← Newest");
		expect(body).not.toContain('class="cover');
		expect(body).not.toContain("<button");
	});
	it("shows honest empty states and no spurious older link", () => {
		const body = html({ editions: [], nextCursor: null });
		expect(body).toContain("Your archive is waiting.");
		expect(body).not.toContain("Older →");
		expect(html({ editions: [], nextCursor: null, cursor: "end" })).toContain(
			"No older editions on this shelf.",
		);
	});
	it("shows errors instead of empty and offers retry plus newest recovery", () => {
		const body = html({
			editions: [],
			error: "Unavailable",
			cursor: "bad",
			nextCursor: null,
		});
		expect(body).toContain('role="alert"');
		expect(body).toContain("data-sveltekit-reload");
		expect(body).toContain("← Newest");
		expect(body).not.toContain("Your archive is waiting.");
	});
});
