<script lang="ts">
	import { onMount, tick, untrack } from 'svelte';
	import { markEditionViewed, readEditionView } from '../../lib/paper/editionViews';
	import { homeWeather } from '../../lib/weather/context';
	import { fetchDailyHistory, type DailyWeather } from '../../lib/weather/provider';
	import type { TemperatureUnit, WeatherLocation } from '../../lib/weather/weather';
	import Calendar from './Calendar.svelte';
	import DayDrawer from './DayDrawer.svelte';
	import EditionList from './EditionList.svelte';
	import Shelf from './Shelf.svelte';
	import { filterEditions, monthBounds } from './grouping';
	import type { ArchivePageData } from './+page.server';
	import type { ArchiveEdition, ArchivePage } from './types';
	let { data }: { data: ArchivePageData } = $props();
	const initial = untrack(() => data);
	let month = $state(initial.month);
	let calendar = $state.raw<ArchiveEdition[]>(initial.initial?.items ?? []);
	let loading = $state(false);
	let failure = $state<string | null>(null);
	let selected = $state<string | null>(null);
	let version = $state(0);
	let view = $state<'calendar' | 'list' | 'shelf'>('calendar');
	let filter = $state('all');
	let search = $state('');
	let list = $state.raw<ArchiveEdition[]>([]);
	let loaded = $state.raw<ArchiveEdition[]>(initial.initial?.items ?? []);
	let listCursor = $state<string | null>(null);
	let listTotal = $state(0);
	let listLoading = $state(false);
	let week = $state.raw<ArchiveEdition[]>([]);
	let weekLoading = $state(false);
	let weekFailure = $state(false);
	let listFailure = $state<string | null>(null);
	let listVersion = 0;
	let searchTimer: ReturnType<typeof setTimeout> | undefined;
	let trigger: HTMLElement | null = null;
	let requestVersion = 0;
	const weatherOwner = homeWeather()?.preferences;
	let location = $state<WeatherLocation | null>(null);
	let unit = $state<TemperatureUnit>('F');
	let weather = $state.raw<Record<string, DailyWeather>>({});
	let weatherRevision = 0;
	let weatherAbort = new AbortController();
	const weatherCache = new Map<string, Promise<DailyWeather[]>>();
	const cache = new Map<string, ArchiveEdition[]>();
	if (initial.initial && !initial.initial.next_cursor) cache.set(initial.month, initial.initial.items);
	let shown = $derived(filterEditions(calendar, filter, unread));
	let shownList = $derived(
		filterEditions(filter === 'unread' && !search.trim() ? loaded : list, filter, unread)
			.sort((a, b) => b.composed_at.localeCompare(a.composed_at) || b.id.localeCompare(a.id))
	);
	let unreadCount = $derived(loaded.filter((edition) => unread(edition) === true).length);
	let weekUnread = $derived(week.filter((edition) => unread(edition) === true).sort((a, b) => a.composed_at.localeCompare(b.composed_at)));
	let selectedItems = $derived(selected ? calendar.filter((item) => item.archive_date === selected) : []);

	function remember(editions: ArchiveEdition[]) {
		const entries = new Map(loaded.map((edition) => [edition.id, edition]));
		for (const edition of editions) entries.set(edition.id, edition);
		loaded = [...entries.values()];
	}
	async function loadWeather(target: string) {
		const place = location;
		if (!place) return;
		const revision = weatherRevision;
		const key = `${place.latitude},${place.longitude}:${target}`;
		let pending = weatherCache.get(key);
		if (!pending) {
			pending = fetchDailyHistory(place, target, weatherAbort.signal);
			weatherCache.set(key, pending);
		}
		try {
			const days = await pending;
			if (revision !== weatherRevision) return;
			weather = { ...weather, ...Object.fromEntries(days.map((day) => [day.date, day])) };
		} catch { if (weatherCache.get(key) === pending) weatherCache.delete(key); }
	}
	async function refreshWeather() {
		const revision = ++weatherRevision;
		weatherAbort.abort();
		weatherAbort = new AbortController();
		weatherCache.clear();
		try {
			const preferences = await weatherOwner?.load();
			if (revision !== weatherRevision) return;
			location = preferences?.location ?? null;
			unit = preferences?.unit ?? 'F';
			weather = {};
			void loadWeather(month);
			for (const target of new Set(list.map((item) => item.archive_date.slice(0, 7)))) void loadWeather(target);
		} catch { if (revision === weatherRevision) { location = null; weather = {}; } }
	}
	async function loadWeek() {
		weekLoading = true;
		weekFailure = false;
		try {
			const today = new Date(`${data.today.slice(0, 10)}T00:00:00Z`);
			const start = new Date(today.getTime() - 6 * 86400000).toISOString().slice(0, 10);
			const end = new Date(today.getTime() + 86400000).toISOString().slice(0, 10);
			const items: ArchiveEdition[] = [];
			let cursor: string | null = null;
			do {
				const params = new URLSearchParams({ resource: 'editions', start, end, limit: '100' });
				if (cursor) params.set('cursor', cursor);
				const response = await fetch(`/archive/data?${params}`);
				if (!response.ok) throw new Error('Could not load recent editions.');
				const page: ArchivePage = await response.json();
				items.push(...page.items);
				cursor = page.next_cursor;
			} while (cursor);
			week = items;
			remember(items);
		} catch { weekFailure = true; } finally { weekLoading = false; }
	}
	async function catchUp(element: HTMLElement) {
		const oldest = weekUnread[0];
		if (!oldest) return;
		trigger = element;
		view = 'calendar';
		filter = 'all';
		search = '';
		await loadMonth(oldest.archive_date.slice(0, 7));
		if (!failure) selected = oldest.archive_date;
	}
	async function loadList(append = false) {
		const current = ++listVersion;
		const cursor = append ? listCursor : null;
		listLoading = true;
		listFailure = null;
		try {
			const params = new URLSearchParams({ resource: 'editions', limit: '20' });
			if (search.trim()) params.set('q', search.trim());
			if (filter !== 'all' && filter !== 'unread') params.set('paper_id', filter);
			if (cursor) params.set('cursor', cursor);
			const response = await fetch(`/archive/data?${params}`);
			if (!response.ok) throw new Error('Could not load editions.');
			const result: ArchivePage = await response.json();
			if (current !== listVersion) return;
			list = append ? [...list, ...result.items] : result.items;
			remember(result.items);
			for (const target of new Set(result.items.map((item) => item.archive_date.slice(0, 7)))) void loadWeather(target);
			listCursor = result.next_cursor;
			listTotal = result.total;
		} catch {
			if (current === listVersion) listFailure = 'The editions could not be loaded. Try again.';
		} finally { if (current === listVersion) listLoading = false; }
	}
	function chooseView(next: 'calendar' | 'list' | 'shelf') {
		view = next;
		if (next !== 'list') { search = ''; if (searchTimer) clearTimeout(searchTimer); ++listVersion; }
		if (next === 'list') void loadList();
	}
	function openVolume(target: string) { view = 'calendar'; void loadMonth(target); }
	function chooseFilter(next: string) {
		filter = next;
		if (view === 'list') void loadList();
	}
	function searchChanged(value: string) {
		search = value;
		if (searchTimer) clearTimeout(searchTimer);
		++listVersion;
		list = [];
		listCursor = null;
		listLoading = true;
		if (value.trim()) view = 'list';
		if (view === 'list') searchTimer = setTimeout(() => void loadList(), 200);
	}
	function unread(edition: ArchiveEdition): boolean | null {
		void version;
		const viewed = readEditionView(edition.paper_id, edition.number);
		return viewed === null ? null : !viewed;
	}
	// The reader records a successful open; links must not mark failed navigations.
	function markAll(editions: ArchiveEdition[]) { for (const edition of editions) markEditionViewed(edition.paper_id, edition.number); version++; }
	function openDay(day: string, element: HTMLElement) { trigger = element; selected = day; }
	async function closeDay() { selected = null; await tick(); if (trigger?.isConnected) trigger.focus(); else document.querySelector<HTMLButtonElement>('.views button[aria-pressed="true"]')?.focus(); }
	async function loadMonth(next: string) {
		month = next;
		void loadWeather(next);
		selected = null;
		const current = ++requestVersion;
		const saved = cache.get(next);
		if (saved) { calendar = saved; loading = false; failure = null; return; }
		loading = true;
		failure = null;
		try {
			const bounds = monthBounds(next);
			const items: ArchiveEdition[] = [];
			let cursor: string | null = null;
			do {
				const query = new URLSearchParams({ resource: 'editions', ...bounds, limit: '100' });
				if (cursor) query.set('cursor', cursor);
				const response = await fetch(`/archive/data?${query}`);
				if (!response.ok) throw new Error('The archive could not be loaded.');
				const page: ArchivePage = await response.json();
				items.push(...page.items);
				cursor = page.next_cursor;
			} while (cursor);
			cache.set(next, items);
			if (current === requestVersion) { calendar = items; remember(items); }
		} catch {
			if (current === requestVersion) failure = 'The archive could not be loaded. Try again.';
		} finally { if (current === requestVersion) loading = false; }
	}
	onMount(() => {
		version++;
		void refreshWeather();
		const unsubscribeWeather = weatherOwner?.subscribe(() => void refreshWeather());
		if (!data.error && data.months?.total) void loadWeek();
		if (data.initial?.next_cursor) void loadMonth(month);
		const refresh = () => version++;
		window.addEventListener('storage', refresh);
		window.addEventListener('focus', refresh);
		return () => { window.removeEventListener('storage', refresh); window.removeEventListener('focus', refresh); if (searchTimer) clearTimeout(searchTimer); unsubscribeWeather?.(); weatherAbort.abort(); ++weatherRevision; };
	});
</script>

<svelte:head><title>Archive · The Daily Tea</title><meta name="description" content="Your past editions, kept as printed." /></svelte:head>
<main class="archive"><div class="page">
	<header class="hello"><div><h1>The Archive</h1><p>Every edition, kept exactly as it was printed.</p></div>
		{#if !data.error && data.months && data.months.total > 0}
			<div class="views" role="group" aria-label="Archive view">
				<button type="button" aria-pressed={view === 'calendar'} onclick={() => chooseView('calendar')}>Calendar</button>
				<button type="button" aria-pressed={view === 'shelf'} onclick={() => chooseView('shelf')}>Shelf</button>
				<button type="button" aria-pressed={view === 'list'} onclick={() => chooseView('list')}>List</button>
			</div>
		{/if}
	</header>
	{#if data.error}
		<section class="message" role="alert"><h2>The archive is unavailable.</h2><p>{data.error}</p><a href="/archive" data-sveltekit-reload>Try again</a></section>
	{:else if data.months?.total === 0}
		<section class="message"><h2>Your archive starts tomorrow</h2><p>Your editions will be here when they are ready.</p><a href="/home">Back to today’s papers</a></section>
	{:else}
		{#if weekLoading}<p role="status">Checking recent editions…</p>
		{:else if weekFailure}<p role="alert">Recent editions could not be checked. <button type="button" onclick={loadWeek}>Try again</button></p>
		{:else if weekUnread.length}<aside class="notice"><p>{weekUnread.length} unread {weekUnread.length === 1 ? 'edition' : 'editions'} from the past week</p><button type="button" onclick={(event) => catchUp(event.currentTarget)}>Start with the oldest</button></aside>{/if}
		<div class="toolbar">
			<div class="filters" role="group" aria-label="Filter editions">
				<button type="button" aria-pressed={filter === 'all'} onclick={() => chooseFilter('all')}>All papers</button>
				{#each data.papers as paper (paper.id)}<button type="button" aria-pressed={filter === paper.id} onclick={() => chooseFilter(paper.id)}><span class="dot" style:background={paper.accent}></span>{paper.name}</button>{/each}
				<button type="button" aria-pressed={filter === 'unread'} onclick={() => chooseFilter('unread')}>Unread · {unreadCount} loaded</button>
			</div>
			<label>Search headlines and sources <input type="search" value={search} oninput={(event) => searchChanged(event.currentTarget.value)} /></label>
		</div>
		<p>{data.months?.total} back issues</p>
		{#if view === 'calendar'}
			{#if loading}<p class="message" role="status">Opening the archive…</p>
			{:else if failure}<section class="message" role="alert"><p>{failure}</p><button type="button" onclick={() => loadMonth(month)}>Try again</button></section>
			{:else}<Calendar {month} today={data.today.slice(0, 10)} editions={shown} papers={data.papers} {unread} {weather} {unit} changeMonth={loadMonth} {openDay} />{/if}
		{:else if view === 'list'}
			{#if listFailure}<section class="message" role="alert"><p>{listFailure}</p><button type="button" onclick={() => loadList()}>Try again</button></section>
			{:else}<EditionList editions={shownList} papers={data.papers} {unread} {weather} {unit} query={search.trim()} total={filter === 'unread' ? shownList.length : listTotal} loadedOnly={filter === 'unread'} hasMore={listCursor !== null} more={() => loadList(true)} loading={listLoading} />{/if}
		{:else if data.months}
			<Shelf months={data.months} current={data.today.slice(0, 7)} open={openVolume} />
		{/if}
	{/if}
</div></main>
{#if selected}<DayDrawer day={selected} editions={selectedItems} papers={data.papers} {unread} weather={weather[selected]} {unit} close={closeDay} {markAll} />{/if}

<style>
	.archive { min-height: 70vh; color: var(--paper-ink); }
	.page { max-width: 1120px; margin: auto; padding: 36px 32px 70px; background: var(--paper-ground); }
	.hello h1 { font: 600 38px 'Playfair Display', Georgia, serif; margin: 0; }
	.hello { display: flex; justify-content: space-between; align-items: end; gap: 16px; flex-wrap: wrap; }
	.views, .filters { display: flex; flex-wrap: wrap; gap: 6px; }
	.views button, .filters button { color: var(--paper-ink); background: var(--paper-sheet); border: 1px solid var(--paper-rule); border-radius: 99px; padding: 8px 12px; cursor: pointer; }
	.views button[aria-pressed='true'], .filters button[aria-pressed='true'] { background: var(--paper-band); border-color: var(--paper-mark); }
	.toolbar { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: end; gap: 14px; margin-top: 24px; }
	.toolbar label { display: flex; flex-direction: column; gap: 5px; font: 12px system-ui, sans-serif; }
	.toolbar input { padding: 9px; color: var(--paper-ink); background: var(--paper-sheet); border: 1px solid var(--paper-rule); border-radius: 6px; }
	.dot { display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 5px; }
	.notice { display: flex; justify-content: space-between; align-items: center; gap: 12px; margin: 24px 0; padding: 16px; border: 1px solid var(--paper-rule); background: var(--paper-band); }
	.notice p { margin: 0; }
	.notice button { color: var(--paper-ink); background: var(--paper-sheet); border: 1px solid var(--paper-rule); border-radius: 6px; padding: 10px; cursor: pointer; }
	.hello p { font-style: italic; }
	.message { margin: 36px auto; padding: 32px; max-width: 580px; background: var(--paper-sheet); color: var(--paper-ink); border: 1px solid var(--paper-rule); text-align: center; }
	@media (max-width: 600px) { .page { padding: 24px 16px 50px; } }
</style>
