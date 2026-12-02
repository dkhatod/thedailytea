<script lang="ts">
	import { dayLabel, groupDays, monthLabel, moveMonth } from './grouping';
	import WeatherGlyph from './WeatherGlyph.svelte';
	import type { DailyWeather } from '../../lib/weather/provider';
	import type { TemperatureUnit } from '../../lib/weather/weather';
	import type { ArchiveEdition, ArchivePaper } from './types';
	let { month, today, editions, papers, unread, changeMonth, openDay, weather, unit }: {
		month: string; today: string; editions: ArchiveEdition[]; papers: ArchivePaper[]; weather: Record<string, DailyWeather>; unit: TemperatureUnit;
		unread: (edition: ArchiveEdition) => boolean | null;
		changeMonth: (month: string) => void; openDay: (day: string, trigger: HTMLElement) => void;
	} = $props();
	let groups = $derived(groupDays(editions));
	let first = $derived(new Date(`${month}-01T00:00:00Z`));
	let padding = $derived(first.getUTCDay());
	let days = $derived(new Date(Date.UTC(first.getUTCFullYear(), first.getUTCMonth() + 1, 0)).getUTCDate());
	const weekdays = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
	function accent(id: string) { return papers.find((paper) => paper.id === id)?.accent; }
</script>

<section aria-label="Archive calendar" class="calendar">
	<div class="month-head"><div><h2>{monthLabel(month)}</h2><button type="button" onclick={() => changeMonth(today.slice(0, 7))}>This month</button></div><div class="arrows"><button type="button" aria-label="Previous month" onclick={() => changeMonth(moveMonth(month, -1))}>←</button><button type="button" aria-label="Next month" disabled={month >= today.slice(0, 7)} onclick={() => changeMonth(moveMonth(month, 1))}>→</button></div></div>
	<div class="grid weekdays" aria-hidden="true">{#each weekdays as day (day)}<span>{day}</span>{/each}</div>
	{#key month}
	<div class="grid days">
		{#each Array(padding) as _, i (i)}<span class="pad" aria-hidden="true"></span>{/each}
		{#each Array(days) as _, index (index)}
			{@const date = `${month}-${String(index + 1).padStart(2, '0')}`}
			{@const items = groups.get(date) ?? []}
			{#if items.length}
				<button class="day" class:today={date === today} type="button" aria-label={`${dayLabel(date)}, ${items.length} edition${items.length === 1 ? '' : 's'}${items.some((edition) => unread(edition) === true) ? ', unread' : ''}`} onclick={(event) => openDay(date, event.currentTarget)}>
					<span class="number">{index + 1}</span><span class="wx"><WeatherGlyph weather={weather[date]} {unit} /></span><span class="stack" aria-hidden="true">{#each items as edition (edition.id)}<span class="sheet-chip" style:--chip-accent={accent(edition.paper_id)}></span>{/each}</span><span class="count">{items.length} {items.length === 1 ? 'edition' : 'editions'}</span>{#if items.some((edition) => unread(edition) === true)}<span class="unread" aria-label="Unread edition"></span>{/if}
				</button>
			{:else}
				<div class="day empty" class:future={date > today} class:today={date === today}><span class="number">{index + 1}</span><span class="wx"><WeatherGlyph weather={weather[date]} {unit} /></span></div>
			{/if}
		{/each}
	</div>
	{/key}
	<div class="legend"><span><i class="sheet-chip sample"></i> An edition, colored by paper</span><span><i class="unread sample-dot"></i> Unread</span><span>Choose a day to open it</span></div>
</section>

<style>
	.calendar { margin-top: 28px; }
	.month-head, .month-head > div, .arrows { display: flex; align-items: center; gap: 12px; }
	.month-head { justify-content: space-between; margin-bottom: 16px; }
	h2 { font: 600 25px 'Playfair Display', Georgia, serif; margin: 0; }
	button { color: inherit; cursor: pointer; }
	.month-head button { background: var(--paper-sheet); border: 1px solid var(--paper-rule); border-radius: 6px; padding: 8px 12px; }
	.month-head button:disabled { opacity: .5; cursor: default; }
	.grid { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); }
	.weekdays { text-align: center; font: 600 12px system-ui, sans-serif; margin-bottom: 8px; }
	.days { border-top: 1px solid var(--paper-rule); border-left: 1px solid var(--paper-rule); }
	.day, .pad { box-sizing: border-box; min-height: 110px; min-width: 0; border: 0; border-right: 1px solid var(--paper-rule); border-bottom: 1px solid var(--paper-rule); background: var(--paper-sheet); color: var(--paper-ink); padding: 8px; text-align: left; position: relative; }
	.day:not(.empty):hover { background: var(--paper-band); }
	.empty, .pad { background: transparent; }
	.future { color: var(--paper-ink-2); background: color-mix(in srgb, var(--paper-band) 35%, transparent); }
	.today .number { outline: 2px solid var(--paper-mark); outline-offset: 3px; border-radius: 50%; }
	.number { display: inline-grid; place-items: center; width: 22px; height: 22px; font: 600 13px system-ui, sans-serif; }
	.stack { display: flex; margin: 12px 0 5px; flex-wrap: wrap; gap: 3px; }
	.sheet-chip { display: inline-block; box-sizing: border-box; width: 17px; height: 21px; border: 1px solid var(--chip-accent, var(--paper-rule)); background: var(--chip-accent, var(--paper-mark)); box-shadow: 2px 2px var(--paper-sheet), 3px 3px var(--paper-rule); }
	.count { font: 12px system-ui, sans-serif; }
	.wx { display: block; overflow: hidden; }
	.wx :global(.label) { display: none; }
	.unread { position: absolute; top: 12px; right: 12px; width: 8px; height: 8px; border-radius: 50%; background: var(--paper-mark); }
	.legend { display: flex; flex-wrap: wrap; gap: 22px; align-items: center; margin-top: 16px; font: 12px system-ui, sans-serif; }
	.legend span { display: inline-flex; gap: 8px; align-items: center; }
	.sample { width: 11px; height: 14px; } .sample-dot { position: static; }
	.days { animation: month-arrival 160ms cubic-bezier(.23,1,.32,1); }
	@keyframes month-arrival { from { opacity: .65; } to { opacity: 1; } }
	@media (prefers-reduced-motion: reduce) { .days { animation: none; } }
	@media (max-width: 600px) { .day, .pad { min-height: 66px; padding: 4px; } .count, .wx { display: none; } .stack { margin-top: 6px; } .sheet-chip { width: 9px; height: 12px; } .unread { top: 7px; right: 6px; } .month-head { align-items: start; } .month-head > div { flex-wrap: wrap; } }
</style>
