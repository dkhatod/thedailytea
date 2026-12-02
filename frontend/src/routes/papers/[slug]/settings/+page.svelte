<script lang="ts">
/**
 * The v5 paper settings surface (ADR-0126).
 *
 * One draft owns arrival and source choices. Only values the curated engine
 * reads can be saved; the Look, section format, name, order and hide drawings
 * are visibly disabled and say so beside the control.
 */
import { applyAction, enhance } from '$app/forms';
import { beforeNavigate } from '$app/navigation';
import { onMount, untrack } from 'svelte';
import { WEEKDAYS } from '../../../../lib/paper/schedule';
import { readerBase } from '../../../../lib/paper/routes';
import { DESKS } from '../../../../lib/settingsV5/desks';
import { LOOKS } from '../../../../lib/settingsV5/looks';
import { arrivalLine, changeCount, memoryLine, receipt, treatmentLabel } from '../../../../lib/settingsV5/summary';
import type { LibrarySource, PaperSettingsData, SourceChange, Treatment } from '../../../../lib/settingsV5/types';
import type { PageProps } from './$types';

let { data, form }: PageProps = $props();

let enhanced = $state(false);
onMount(() => { enhanced = true; });

let days = $state<number[]>(untrack(() => [...data.days]));
let time = $state(untrack(() => data.time));
let sources = $state<LibrarySource[]>(untrack(() => data.sources.map((one) => ({ ...one }))));
let changes = $state.raw<Record<string, SourceChange>>({});
let savedDays = $state(untrack(() => [...data.days]));
let savedTime = $state(untrack(() => data.time));
let message = $state<string | null>(untrack(() => form && 'message' in form ? String(form.message) : null));
let receiptLines = $state<string[]>(untrack(() =>
	form && Array.isArray((form as { saved?: unknown }).saved)
		? (form as { saved: string[] }).saved
		: []
));
let forgetTimer: ReturnType<typeof setTimeout> | null = null;
let forgetPending = $state(false);
let memoryOpened = $state(untrack(() => data.memory.opened));

const dirty = $derived(
	changeCount(changes, days.join() !== savedDays.join(), time !== savedTime) > 0
);
const changeLabel = $derived(
	changeCount(changes, days.join() !== savedDays.join(), time !== savedTime)
);
const inPaper = $derived(sources.filter((one) => one.in_paper));
const libraryRow = $derived(data.scope === 'all' || sources.length > 0);

$effect(() => {
	if (!dirty) return;
	const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = ''; };
	addEventListener('beforeunload', warn);
	return () => removeEventListener('beforeunload', warn);
});
beforeNavigate(({ cancel }) => {
	if (!dirty) return;
	if (!confirm('You have unsaved changes to this paper. Leave without saving?')) cancel();
});

function toggleDay(iso: number, on: boolean) {
	days = on ? [...new Set([...days, iso])].sort((a, b) => a - b) : days.filter((day) => day !== iso);
}

function setChange(id: string, patch: SourceChange) {
	changes = { ...changes, [id]: { ...changes[id], ...patch } };
}

function chooseDesk(id: string, value: string) {
	const desk = value || null;
	setChange(id, { desk });
	sources = sources.map((one) => one.id === id ? { ...one, desk } : one);
}

function chooseTreatment(id: string, value: string) {
	const treatment = value === 'always' ? 'always_feature' : value === 'list' ? 'list_only' : null;
	setChange(id, { treatment });
	sources = sources.map((one) => one.id === id ? { ...one, treatment } : one);
}

function chooseRemove(id: string, on: boolean) {
	setChange(id, { remove: on });
}

function discard() {
	days = [...savedDays];
	time = savedTime;
	changes = {};
	sources = data.sources.map((one) => ({ ...one }));
	message = null;
}

function applySaved() {
	const removed = new Set(Object.entries(changes).filter(([, change]) => change.remove).map(([id]) => id));
	sources = sources
		.filter((one) => !removed.has(one.id))
		.map((one) => {
			const change = changes[one.id];
			if (!change || change.remove) return one;
			return {
				...one,
				desk: change.desk !== undefined ? change.desk : one.desk,
				treatment: change.treatment !== undefined ? change.treatment : one.treatment,
				in_paper: true,
				changed: true
			};
		});
	savedDays = [...days];
	savedTime = time;
	receiptLines = receipt(changes, days, time);
	changes = {};
}

function onSubmit() {
	return async ({ result, update }: {
		result: { type: string; data?: unknown };
		update: (opts: { reset: boolean }) => Promise<void>;
	}) => {
		await update({ reset: false });
		if (result.type === 'success') {
			applySaved();
			message = null;
		} else if (result.type === 'failure') {
			message = String((result.data as { message?: string } | undefined)?.message ?? 'The paper was not saved.');
		} else {
			await applyAction(result as Parameters<typeof applyAction>[0]);
		}
	};
}

/** Forget is delayed: the toast's Undo only cancels a timer, so no restore API exists. */
function forgetClicked(event: SubmitEvent) {
	if (!enhanced) return;
	event.preventDefault();
	if (forgetTimer) clearTimeout(forgetTimer);
	forgetPending = true;
	forgetTimer = setTimeout(async () => {
		const response = await fetch(`/api/papers/${encodeURIComponent(data.slug)}/memory`, { method: 'DELETE' });
		forgetPending = false;
		forgetTimer = null;
		if (!response.ok) { message = 'The opens were not cleared.'; return; }
		memoryOpened = 0;
		receiptLines = [`Memory: forgot this paper's opens`];
	}, 8000);
}

function undoForget() {
	if (forgetTimer) clearTimeout(forgetTimer);
	forgetTimer = null;
	forgetPending = false;
	message = 'Nothing was cleared.';
}

function formatArt(format: string): string {
	if (format === 'briefing') return 'M2';
	if (format === 'agenda') return 'MT';
	if (format === 'watch_grid' || format === 'watch_channels') return 'WW';
	if (format === 'feature') return 'TH';
	return 'DM';
}
</script>

<svelte:head><title>Paper settings · {data.paperName}</title></svelte:head>

<main class="v5 paper-ground">
	<nav class="tabs" aria-label="Paper sections">
		<a href="?view=paper" aria-current={data.view === 'paper' ? 'page' : undefined}>Papers</a>
		<a href="?view=library" aria-current={data.view === 'library' ? 'page' : undefined}>Library</a>
		<span class="tab-name">{data.paperName}</span>
		<a class="today" href={data.latest ? `${readerBase(data.slug)}/${data.latest}` : `${readerBase(data.slug)}`}>Open today’s paper</a>
	</nav>

	<header class="masthead">
			<div>
				<p class="kick">Settings</p>
				<h1>{data.paperName}</h1>
				<p class="line">{arrivalLine(days, time)}<span class="sep"> · </span>{inPaper.length} sources in this paper</p>
			</div>
			<div class="actions">
				{#if enhanced && dirty}
					<button type="button" class="quiet" onclick={discard}>Discard</button>
				{/if}
				<button type="submit" form="settings-form" class="primary" disabled={!dirty && enhanced}>Save changes</button>
				<p class="sr-only" role="status" data-testid="save-hint" data-dirty={dirty}>
					{dirty ? `${changeLabel} unsaved ${changeLabel === 1 ? 'change' : 'changes'}` : 'All changes saved'}
				</p>
			</div>
		</header>

		{#if message}<p role="alert" class="alert" data-testid="settings-error">{message}</p>{/if}
		{#if receiptLines.length}
			<aside class="receipt" aria-label="What was saved" data-testid="save-receipt">
				<strong>Saved</strong>
				<ul>{#each receiptLines as line}<li>{line}</li>{/each}</ul>
			</aside>
		{/if}

		{#if data.view === 'library'}
			<section class="panel" aria-labelledby="library-title">
				<div class="panel-head">
					<h2 id="library-title">Library</h2>
					<span class="right">{data.summary.total} sources · {inPaper.length} in this paper</span>
				</div>
				<form method="GET" class="search" role="search">
					<input type="hidden" name="view" value="library" />
					<input type="search" name="q" value={data.q} placeholder="Search sources, writers, bundles" aria-label="Search sources" />
					<input type="hidden" name="scope" value={data.scope} />
					<button type="submit">Search</button>
				</form>
				<div class="chips" role="group" aria-label="Library scope">
					<a class="chip" href="?view=library&scope=paper&q={encodeURIComponent(data.q)}" aria-current={data.scope === 'paper' ? 'true' : undefined}>In this paper · {data.summary.in_paper}</a>
					<a class="chip" href="?view=library&scope=all&q={encodeURIComponent(data.q)}" aria-current={data.scope === 'all' ? 'true' : undefined}>All your sources · {data.summary.total}</a>
				</div>
				<form id="settings-form" method="POST" action="?/save" use:enhance={onSubmit} data-testid="settings-form">
				{#if !libraryRow}
					<p class="empty">No sources here yet. Search the Library and follow one to give this paper something to print.</p>
				{:else}
					<ul class="source-list" data-testid="library-rows">
						{#each sources as source (source.id)}
							<li class:removing={changes[source.id]?.remove === true}>
								<div class="source-name">
									<strong>{source.name}</strong>
									<span>{source.alias ?? 'No alias'} · {source.failing ? 'failing' : source.health} · {source.kinds.join(', ') || 'unknown kind'}</span>
								</div>
								<label>
									<span>Section</span>
									<select name="desk:{source.id}" value={source.desk ?? 'auto'} onchange={(event) => chooseDesk(source.id, event.currentTarget.value)}>
										<option value="auto">Paper decides</option>
										{#each DESKS as desk}<option value={desk.id}>{desk.name}</option>{/each}
									</select>
								</label>
								<label>
									<span>Treatment</span>
									<select name="treatment:{source.id}" value={source.treatment === 'always_feature' ? 'always' : source.treatment === 'list_only' ? 'list' : 'auto'} onchange={(event) => chooseTreatment(source.id, event.currentTarget.value)}>
										<option value="auto">Paper decides</option>
										<option value="always">Always feature</option>
										<option value="list">List only</option>
									</select>
								</label>
								<label class="remove">
									<input type="checkbox" name="remove:{source.id}" checked={changes[source.id]?.remove === true} onchange={(event) => chooseRemove(source.id, event.currentTarget.checked)} />
									<span>Remove from paper</span>
								</label>
							</li>
						{/each}
					</ul>
				{/if}
				</form>
			</section>
		{:else}
			<form id="settings-form" method="POST" action="?/save" use:enhance={onSubmit} data-testid="settings-form">
			<div class="two-col">
				<section class="panel" aria-labelledby="arrival-title">
					<div class="panel-head">
						<h2 id="arrival-title">When your paper arrives</h2>
						<span class="right">{arrivalLine(days, time)}</span>
					</div>
					<p class="hint">The paper is made on these days at this time, in {data.timezone}.</p>
					<div class="days" role="group" aria-label="Days this paper prints">
						{#each WEEKDAYS as day}
							<label class:on={days.includes(day.iso)}>
								<input type="checkbox" name="day" value={day.iso} checked={days.includes(day.iso)} onchange={(event) => toggleDay(day.iso, event.currentTarget.checked)} />
								<abbr title={day.long}>{day.short}</abbr>
							</label>
						{/each}
					</div>
					<label class="clock">Press runs at <input type="time" name="time" required bind:value={time} /></label>
					<p class="future">A second time, a custom length and a named cut need another schedule row. <span>Not saved yet.</span></p>
				</section>

				<section class="panel" aria-labelledby="sections-title">
					<div class="panel-head">
						<h2 id="sections-title">Sections of your paper</h2>
						<span class="right">The paper sorts what arrives into these.</span>
					</div>
					<ul class="section-list">
						{#each data.desks as desk}
							<li>
								<span class="art" aria-hidden="true">{formatArt(desk.format)}</span>
								<span class="section-name"><strong>{desk.name}</strong><small>{desk.sources} sources · {treatmentLabel(null)}</small></span>
								<span class="unsaved" title="No stored field exists for a section's name, format, order or hide flag">Not saved yet</span>
							</li>
						{/each}
					</ul>
				</section>
			</div>

			<section class="panel look-panel" aria-labelledby="look-title">
				<div class="panel-head">
					<h2 id="look-title">Look</h2>
					<span class="right">Today’s lead page · not saved yet</span>
				</div>
				<div class="gallery">
					{#each LOOKS as look}
						<div class="look" style:--stock={look.stock} style:--ink={look.ink} style:--accent={look.accent} style:--second={look.second} aria-disabled="true">
							<div class="lead" style:font-weight={look.weight}>
								<span class="ms">{data.paperName}</span>
								<span class="plate" class:type={look.lead === 'type'} class:split={look.lead === 'split'}></span>
								<strong>The paper the valley kept</strong>
								<small>Ines Varga · 12 min</small>
							</div>
							<span class="look-name">{look.name}<small>{look.group} · {look.sentence}</small></span>
						</div>
					{/each}
				</div>
			</section>
			</form>
		{/if}

		<details class="more" data-testid="more-panel">
			<summary>More</summary>
			<section class="memory" aria-labelledby="memory-title">
				<h2 id="memory-title">Memory</h2>
				<p>{memoryLine({ ...data.memory, opened: memoryOpened })}</p>
				<p class="hint">Forget clears what you opened in this paper. The paper’s back numbers stay.</p>
				<form method="POST" action="?/forget" onsubmit={forgetClicked}>
					<button type="submit" class="quiet danger">Forget what I opened in this paper</button>
				</form>
			</section>
		</details>

	{#if forgetPending}
		<div class="toast" role="status">Opens will be cleared in 8 seconds. <button type="button" onclick={undoForget}>Undo</button></div>
	{/if}
</main>

<style>
	.v5 { max-width: 1180px; margin: 0 auto; padding: 0 24px 5rem; color: var(--pp-ink); font-family: var(--font-body); }
	.tabs { display: flex; align-items: baseline; gap: 22px; border-bottom: 1px solid var(--pp-edge-2); padding: 22px 0 12px; }
	.tabs a { color: var(--pp-ink-2); text-decoration: none; border-bottom: 2px solid transparent; padding-bottom: 5px; }
	.tabs a[aria-current='page'] { color: var(--pp-ink); border-bottom-color: var(--pp-tea); }
	.tabs .tab-name { font-style: italic; color: var(--pp-ink-3); }
	.tabs .today { margin-left: auto; color: var(--pp-tea); border-bottom: 1px solid currentColor; }
	.masthead { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 16px; padding: 30px 0 18px; border-bottom: 3px double var(--pp-ink); }
	.kick { margin: 0; font: 600 12px/1 var(--font-ui, system-ui); letter-spacing: .12em; text-transform: uppercase; color: var(--pp-tea); }
	h1 { margin: 6px 0; font-size: clamp(36px, 6vw, 58px); font-weight: 600; line-height: 1; letter-spacing: -.02em; }
	.line { margin: 0; color: var(--pp-ink-2); }
	.sep { color: var(--pp-ink-3); }
	.actions { display: flex; align-items: center; gap: 10px; }
	button, select, input { font: inherit; }
	.primary, .quiet { min-height: 36px; padding: 7px 14px; border: 1px solid var(--pp-ink); border-radius: 0; background: var(--pp-ink); color: var(--pp-paper); cursor: pointer; }
	.primary:disabled { opacity: .45; cursor: default; }
	.quiet { background: transparent; color: var(--pp-ink); border-color: var(--pp-edge-2); }
	.quiet.danger { color: var(--pp-red); border-color: var(--pp-red); }
	button:focus-visible, select:focus-visible, input:focus-visible, a:focus-visible, summary:focus-visible { outline: 2px solid var(--pp-tea); outline-offset: 2px; }
	.alert { padding: 12px 14px; border-left: 3px solid var(--pp-red); background: var(--pp-deep); }
	.receipt { margin-top: 16px; padding: 12px 14px; border: 1px solid var(--pp-edge-2); background: var(--paper-band); }
	.receipt strong { font: 600 13px/1 var(--font-ui, system-ui); letter-spacing: .08em; text-transform: uppercase; }
	.receipt ul { margin: 8px 0 0; padding-left: 18px; font-size: 14px; }
	.two-col { display: grid; grid-template-columns: minmax(0, 320px) minmax(0, 1fr); gap: 32px; margin-top: 28px; }
	.panel { margin-top: 28px; }
	.panel-head { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; border-bottom: 1px solid var(--pp-edge-2); padding-bottom: 7px; }
	h2 { margin: 0; font-size: 21px; font-weight: 600; }
	.right, .hint, .future { color: var(--pp-ink-2); font-size: 14px; }
	.hint { margin: 10px 0; }
	.days { display: flex; gap: 6px; margin: 14px 0; }
	.days label { display: grid; place-items: center; width: 42px; height: 38px; border: 1px solid var(--pp-edge-2); cursor: pointer; }
	.days label.on { background: var(--pp-ink); color: var(--pp-paper); }
	.days input { position: absolute; opacity: 0; width: 1px; height: 1px; }
	.days label:has(input:focus-visible) { outline: 2px solid var(--pp-tea); outline-offset: 2px; }
	.clock { display: block; margin: 12px 0; }
	.clock input { margin-left: 8px; padding: 6px; border: 1px solid var(--pp-edge-2); background: var(--pp-paper); }
	.future span { color: var(--pp-tea); }
	.section-list, .source-list { list-style: none; margin: 0; padding: 0; }
	.section-list li { display: flex; align-items: center; gap: 12px; padding: 11px 0; border-bottom: 1px solid var(--pp-edge); }
	.art { display: grid; place-items: center; width: 36px; height: 48px; border: 1px solid var(--pp-ink); font: 600 11px/1 var(--font-ui, system-ui); letter-spacing: .08em; }
	.section-name { display: flex; flex-direction: column; gap: 3px; }
	.section-name small { color: var(--pp-ink-2); }
	.unsaved { margin-left: auto; color: var(--pp-ink-3); font: 600 11px/1 var(--font-ui, system-ui); letter-spacing: .08em; text-transform: uppercase; }
	.search { display: flex; gap: 8px; margin-top: 14px; }
	.search input[type='search'] { flex: 1; min-height: 38px; padding: 8px 10px; border: 1px solid var(--pp-edge-2); background: var(--pp-paper); }
	.search button { padding: 8px 14px; border: 1px solid var(--pp-ink); background: var(--pp-ink); color: var(--pp-paper); cursor: pointer; }
	.chips { display: flex; gap: 8px; flex-wrap: wrap; margin: 12px 0; }
	.chip { padding: 6px 11px; border: 1px solid var(--pp-edge-2); border-radius: 999px; color: var(--pp-ink-2); text-decoration: none; font-size: 13px; }
	.chip[aria-current='true'] { background: var(--pp-ink); color: var(--pp-paper); border-color: var(--pp-ink); }
	.source-list li { display: grid; grid-template-columns: minmax(0, 1fr) 150px 150px 120px; gap: 12px; align-items: center; padding: 10px 0; border-bottom: 1px solid var(--pp-edge); }
	.source-list li.removing { opacity: .5; }
	.source-name { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
	.source-name span { color: var(--pp-ink-2); font-size: 13px; overflow: hidden; text-overflow: ellipsis; }
	.source-list label { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--pp-ink-2); }
	.source-list select { min-height: 36px; padding: 5px; border: 1px solid var(--pp-edge-2); background: var(--pp-paper); }
	.source-list .remove { flex-direction: row; align-items: center; }
	.empty { padding: 22px 0; color: var(--pp-ink-2); }
	.gallery { display: grid; grid-template-columns: repeat(auto-fill, minmax(136px, 1fr)); gap: 14px; margin-top: 14px; }
	.look { color: var(--pp-ink-2); }
	.lead { display: flex; flex-direction: column; gap: 6px; aspect-ratio: 3/4; padding: 10px; background: var(--stock); color: var(--ink); }
	.lead .ms { font: 600 7px/1 var(--font-ui, system-ui); letter-spacing: .14em; text-transform: uppercase; color: var(--accent); }
	.plate { display: block; height: 36%; background: linear-gradient(160deg, var(--accent), var(--second)); }
	.plate.type { background: none; border-top: 3px double var(--ink); }
	.plate.split { width: 45%; align-self: flex-end; }
	.lead strong { font-size: 14px; line-height: 1.05; }
	.lead small { font-size: 8px; opacity: .8; }
	.look-name { display: block; margin-top: 6px; color: var(--pp-ink); }
	.look-name small { display: block; color: var(--pp-ink-2); font-size: 12px; }
	.more { margin-top: 30px; border-top: 1px solid var(--pp-edge-2); padding-top: 14px; }
	.more summary { cursor: pointer; font: 600 13px/1 var(--font-ui, system-ui); letter-spacing: .1em; text-transform: uppercase; }
	.memory p { max-width: 62ch; }
	.toast { position: fixed; left: 50%; bottom: 24px; transform: translateX(-50%); background: var(--pp-ink); color: var(--pp-paper); padding: 12px 16px; box-shadow: 0 12px 30px -12px #0008; }
	.toast button { margin-left: 10px; background: none; border: 0; color: var(--pp-paper); text-decoration: underline; cursor: pointer; }
	@media (width <= 900px) {
		.two-col { grid-template-columns: 1fr; }
		.source-list li { grid-template-columns: 1fr 1fr; }
	}
	@media (prefers-reduced-motion: reduce) { * { transition: none !important; } }
</style>
