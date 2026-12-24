<script lang="ts">
/**
 * The v5 paper settings surface (ADR-0126).
 *
 * One draft owns arrival and source choices. Only values the curated engine
 * reads can be saved; the Look, section format, name, order and hide drawings
 * are visibly disabled and say so beside the control.
 */
import { applyAction, enhance } from '$app/forms';
import { beforeNavigate, goto } from '$app/navigation';
import { onMount, untrack } from 'svelte';
import { WEEKDAYS } from '../../../../lib/paper/schedule';
import { readerBase } from '../../../../lib/paper/routes';
import SectionList from '../../../../lib/settingsV5/SectionList.svelte';
import SourceManager from '../../../../lib/paper/SourceManager.svelte';
import SourceSetupCard from '../../../../lib/settings/SourceSetupCard.svelte';
import SourceSettingsCard from '../../../../lib/settings/SourceSettingsCard.svelte';
import SettingsPopup from '../../../../lib/settings/SettingsPopup.svelte';
import { lastSuccessOf } from '../../../../lib/paper/sources';
import { page } from '$app/state';
import { changedDesks, draftsFrom, move, payload, type DeskDraft, type Room } from '../../../../lib/settingsV5/deskChoices';
import { LOOKS } from '../../../../lib/settingsV5/generated/styleRows';
import { arrivalLine, changeCount, memoryLine, receipt } from '../../../../lib/settingsV5/summary';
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
const firstDesks = untrack(() => draftsFrom(data.deskRows));
const styleOrder = firstDesks.styleOrder;
let desks = $state<DeskDraft[]>(firstDesks.drafts.map((one) => ({ ...one })));
let savedDesks = $state.raw<DeskDraft[]>(firstDesks.drafts.map((one) => ({ ...one })));
const deskChanges = $derived(changedDesks(desks, savedDesks));
let forgetTimer: ReturnType<typeof setTimeout> | null = null;
let forgetPending = $state(false);
let memoryOpened = $state(untrack(() => data.memory.opened));

const changeLabel = $derived(
	changeCount(changes, days.join() !== savedDays.join(), time !== savedTime) + deskChanges.size
);
const dirty = $derived(changeLabel > 0);
const inPaper = $derived(sources.filter((one) => one.in_paper));
const sourcesByDesk = $derived(
	Object.fromEntries(desks.map((desk) => [desk.id, inPaper.filter((one) => one.desk === desk.id).map((one) => one.alias ?? one.name)]))
);
const recentSources = $derived(Object.fromEntries(data.deskRows.map((row) => [row.desk_id, row.recent_sources ?? []])));
const unfiled = $derived(inPaper.filter((one) => !one.desk || !desks.some((desk) => desk.id === one.desk)));
const shownDesks = $derived(desks.filter((desk) => !desk.hidden).length);
const libraryRow = $derived(data.scope === 'all' || sources.length > 0);

$effect(() => {
	if (!dirty) return;
	const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = ''; };
	addEventListener('beforeunload', warn);
	return () => removeEventListener('beforeunload', warn);
});
let saving = false;
beforeNavigate(({ cancel }) => {
	if (!dirty || saving) return;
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

function setRoom(id: string, room: Room) {
	desks = desks.map((one) => (one.id === id ? { ...one, room } : one));
}
function setHidden(id: string, hidden: boolean) {
	desks = desks.map((one) => (one.id === id ? { ...one, hidden } : one));
}
function moveDesk(id: string, by: -1 | 1) {
	desks = move(desks, id, by);
}

function discard() {
	desks = savedDesks.map((one) => ({ ...one }));
	days = [...savedDays];
	time = savedTime;
	changes = {};
	sources = data.sources.map((one) => ({ ...one }));
	message = null;
}

function applySaved() {
	const deskCount = deskChanges.size;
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
	savedDesks = desks.map((one) => ({ ...one }));
	savedDays = [...days];
	savedTime = time;
	receiptLines = [...receipt(changes, days, time), ...(deskCount ? [`Sections: ${deskCount} changed`] : [])];
	changes = {};
}

function onSubmit() {
	saving = true;
	return async ({ result, update }: {
		result: { type: string; data?: unknown };
		update: (opts: { reset: boolean }) => Promise<void>;
	}) => {
		if (result.type === 'success') applySaved();
		await update({ reset: false });
		saving = false;
		if (result.type === 'success') {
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

</script>

<svelte:head><title>Paper settings · {data.paperName}</title></svelte:head>

<div class="app" data-hydrated={enhanced ? 'true' : undefined}>
	<aside class="rail" aria-label="Settings">
		<div>
			<a class="brand" href="/home">The Daily Tea</a>
			<p class="papername">{data.paperName} · {inPaper.length} sources</p>
		</div>
		<nav aria-label="Paper settings">
			<a href="?view=paper#sections" aria-current={data.view === 'paper' ? 'page' : undefined}>Sections <small>{shownDesks} of {desks.length}</small></a>
			<a href="?view=paper#arrival">Arrival <small>{arrivalLine(days, time)}</small></a>
			<a href="?view=paper#look">Look <small>Paper</small></a>
			<a href="?view=library" aria-current={data.view === 'library' ? 'page' : undefined}>Sources <small>{inPaper.length}</small></a>
			<a href={`/papers/${data.slug}/atlas`} data-testid="atlas-door">Atlas <small>How it grew</small></a>
		</nav>
		<a class="back" href={data.latest ? `${readerBase(data.slug)}/${data.latest}` : `${readerBase(data.slug)}`}>&larr; Open today’s paper</a>
	</aside>

	<main class="paper-ground">
		<header class="masthead">
			<div>
				<p class="kick">Settings</p>
				<h1>{data.paperName}</h1>
				<p class="line">Choose what the paper gives room to. It takes effect with the next edition.</p>
			</div>
			<form method="POST" action="?/generate" class="generate">
				<button type="submit" class="btn" disabled={enhanced && dirty} title={enhanced && dirty ? 'Save your changes first: the paper is made from what is saved' : 'Make a new edition now'}>Generate now</button>
			</form>
		</header>

		{#if message}<p role="alert" class="alert" data-testid="settings-error">{message}</p>{/if}
		{#if receiptLines.length}
			<aside class="receipt" aria-label="What was saved" data-testid="save-receipt">
				<strong>Saved</strong>
				<ul>{#each receiptLines as line}<li>{line}</li>{/each}</ul>
			</aside>
		{/if}

		{#if data.view === 'library'}
			<section class="card" aria-labelledby="library-title">
				<header class="card-head">
					<h2 id="library-title">Sources</h2>
					<span>{data.summary.total} sources · {inPaper.length} in this paper</span>
				</header>
				<div class="card-body">
				{#if data.sourceWorkspace}
					<div class="source-workspace"><SourceManager sources={data.sourceWorkspace.sources} catalog={data.sourceWorkspace.catalog} plugins={data.sourceWorkspace.plugins} providers={data.sourceWorkspace.providers} connections={data.sourceWorkspace.connections} notice={data.sourceWorkspace.notice} form={form as never} actionPath={`/papers/${data.slug}/settings`} showHeading={false} /></div>
				{/if}
				<h3 class="assignment-title">Section assignments</h3>
				<form method="GET" class="search" role="search">
					<input type="hidden" name="view" value="library" />
					<input type="search" name="q" value={data.q} placeholder="Search sources, writers, bundles" aria-label="Search sources" />
					<input type="hidden" name="scope" value={data.scope} />
					<button type="submit" class="btn">Search</button>
				</form>
				<div class="chips" role="group" aria-label="Library scope">
					<a class="chip" href="?view=library&scope=paper&q={encodeURIComponent(data.q)}" aria-current={data.scope === 'paper' ? 'true' : undefined}>In this paper · {data.summary.in_paper}</a>
					<a class="chip" href="?view=library&scope=all&q={encodeURIComponent(data.q)}" aria-current={data.scope === 'all' ? 'true' : undefined}>All your sources · {data.summary.total}</a>
				</div>
				<form id="settings-form" method="POST" action="?/save" use:enhance={onSubmit} data-testid="settings-form">
				{#if !libraryRow}
					<p class="empty">No sources in this paper yet. <a href="/sources">Add a source</a> to give it something to print.</p>
				{:else}
					<ul class="source-list" data-testid="library-rows">
						{#each sources as source (source.id)}
							<li class:removing={changes[source.id]?.remove === true}>
								<div class="source-name">
									<strong>{source.name}</strong>
									<span>{source.alias ?? 'No alias'} · {source.failing ? 'failing' : source.health} · {source.kinds.join(', ') || 'unknown kind'}{#if source.in_paper} · <a href={`/papers/${data.slug}/atlas?source=${encodeURIComponent(source.id)}`}>See it in the Atlas</a>{/if}</span>
								</div>
								<label>
									<span>Section</span>
									<select name="desk:{source.id}" value={source.desk ?? 'auto'} onchange={(event) => chooseDesk(source.id, event.currentTarget.value)}>
										<option value="auto">Paper decides</option>
										{#each desks as desk}<option value={desk.id}>{desk.name}</option>{/each}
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
				</div>
			</section>
		{:else}
			<form id="settings-form" method="POST" action="?/save" use:enhance={onSubmit} data-testid="settings-form">
				<input type="hidden" name="desks" value={JSON.stringify(payload(desks, styleOrder))} />

				<section class="card" id="sections" aria-labelledby="sections-title">
					<header class="card-head">
						<h2 id="sections-title">Sections</h2>
						<span>Room is how much of the paper a section gets. Hide one to leave it out.</span>
					</header>
					<SectionList drafts={desks} changed={deskChanges} sources={sourcesByDesk} recentSources={recentSources} addPath={`/papers/${data.slug}/settings`} onroom={setRoom} onhide={setHidden} onmove={moveDesk} />
					<p class="foot">
						{#if unfiled.length}{unfiled.length} {unfiled.length === 1 ? 'source is' : 'sources are'} filed by the paper by what {unfiled.length === 1 ? 'it is' : 'they are'}.{' '}{/if}Choose a section for one source in the <a href="?view=library">Sources</a>.
					</p>
				</section>

				<div class="two">
					<section class="card" id="arrival" aria-labelledby="arrival-title">
						<header class="card-head"><h2 id="arrival-title">When your paper arrives</h2><span>{data.timezone}</span></header>
						<div class="days" role="group" aria-label="Days this paper prints">
							{#each WEEKDAYS as day}
								<label class:on={days.includes(day.iso)}>
									<input type="checkbox" name="day" value={day.iso} checked={days.includes(day.iso)} onchange={(event) => toggleDay(day.iso, event.currentTarget.checked)} />
									<abbr title={day.long}>{day.short}</abbr>
								</label>
							{/each}
						</div>
						<label class="clock">Press runs at <input type="time" name="time" required bind:value={time} /></label>
						<p class="future">A second time or a custom length <b>Not saved yet</b></p>
					</section>

					<section class="card" id="look" aria-labelledby="look-title">
						<header class="card-head"><h2 id="look-title">Look</h2><span>Not saved yet</span></header>
						<div class="gallery">
							{#each LOOKS as look}
								<div class="look" style:--stock={look.stock} style:--ink={look.ink} style:--accent={look.accent} style:--second={look.second} aria-disabled="true">
									<div class="lead" style:font-weight={look.weight}>
										<span class="ms">{data.paperName}</span>
										<span class="plate" class:type={look.lead === 'type'} class:split={look.lead === 'split'}></span>
										<strong>The paper the valley kept</strong>
									</div>
									<span class="look-name">{look.name}</span>
								</div>
							{/each}
						</div>
					</section>
				</div>
			</form>
		{/if}

		<details class="more" data-testid="more-panel">
			<summary>More</summary>
			<section class="memory" aria-labelledby="memory-title">
				<h2 id="memory-title">Memory</h2>
				<p>{memoryLine({ ...data.memory, opened: memoryOpened })}</p>
				<p class="hint">Forget clears what you opened in this paper. The paper’s back numbers stay.</p>
				<form method="POST" action="?/forget" onsubmit={forgetClicked}>
					<button type="submit" class="btn ghost danger">Forget what I opened in this paper</button>
				</form>
			</section>
		</details>
	</main>
</div>


{#if data.sourceWorkspace && (data.sourceWorkspace.openSetup || data.sourceWorkspace.openSettings)}
	<SettingsPopup onclose={() => void goto(`?view=library`)}>
		{#if data.sourceWorkspace.openSetup}
			<SourceSetupCard plugin={data.sourceWorkspace.openSetup} link={data.sourceWorkspace.setupLink ?? ''} section={page.url.searchParams.get('section') ?? ''} result={form as never} action="?/setupSource" closeHref="?view=library" />
		{:else if data.sourceWorkspace.openSettings}
			<SourceSettingsCard settings={data.sourceWorkspace.openSettings} knownTags={data.sourceWorkspace.tags} lastSuccessAt={lastSuccessOf(data.sourceWorkspace.sources, data.sourceWorkspace.openSettings.id)} action={`?settings=${encodeURIComponent(data.sourceWorkspace.openSettings.id)}&/saveSource`} result={form as never} closeHref="?view=library" />
		{/if}
	</SettingsPopup>
{/if}

<div class="bar" class:on={dirty} role="status" data-testid="save-hint" data-dirty={dirty}>
	<span><em>{changeLabel}</em> unsaved {changeLabel === 1 ? 'change' : 'changes'}</span>
	{#if enhanced}<button type="button" class="btn ghost" onclick={discard}>Discard</button>{/if}
	<button type="submit" form="settings-form" class="btn" disabled={!dirty && enhanced}>Save changes</button>
</div>

{#if forgetPending}
	<div class="toast" role="status">Opens will be cleared in 8 seconds. <button type="button" onclick={undoForget}>Undo</button></div>
{/if}

<style>
	.app { display: grid; grid-template-columns: 248px minmax(0, 1fr); width: 100%; min-height: 100vh; color: var(--pp-ink); font-family: var(--font-body); }
	.rail { position: sticky; top: 0; display: flex; flex-direction: column; gap: 26px; height: 100vh; padding: 28px 18px; background: #3e2413; color: #f3e7d3; }
	.brand { font: 600 20px/1 var(--font-display, 'TDT Playfair', Georgia, serif); color: inherit; text-decoration: none; }
	.papername { margin: 6px 0 0; color: #d9c3a3; font-size: 14px; }
	.rail nav { display: flex; flex-direction: column; gap: 2px; }
	.rail nav a { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 10px 12px; border-radius: 8px; color: #e9d9bf; text-decoration: none; font: 600 12px/1 var(--font-ui, system-ui); letter-spacing: 0.1em; text-transform: uppercase; }
	.rail nav a[aria-current] { background: #5a3a24; color: #fff; }
	.rail nav a small { overflow: hidden; max-width: 110px; color: #cdb690; font: 500 12px/1 var(--font-body); letter-spacing: 0; text-overflow: ellipsis; text-transform: none; white-space: nowrap; }
	.back { margin-top: auto; padding-top: 16px; border-top: 1px solid #5a3a24; color: #e0c79d; text-decoration: none; font: 600 12px/1 var(--font-ui, system-ui); letter-spacing: 0.1em; text-transform: uppercase; }
	main { min-width: 0; padding: 34px 40px 140px; }
	.masthead { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 20px; padding-bottom: 16px; border-bottom: 3px double var(--pp-ink); }
	.kick { margin: 0; color: var(--pp-tea); font: 600 11px/1 var(--font-ui, system-ui); letter-spacing: 0.14em; text-transform: uppercase; }
	h1 { margin: 8px 0 0; font-family: var(--font-display, 'TDT Playfair', Georgia, serif); font-size: clamp(34px, 5vw, 46px); font-weight: 700; line-height: 1.05; letter-spacing: -0.01em; }
	.line { margin: 6px 0 0; color: var(--pp-ink-2); }
	h2 { margin: 0; font-family: var(--font-display, 'TDT Playfair', Georgia, serif); font-size: 24px; font-weight: 600; }
	.btn { padding: 11px 18px; border: 1px solid var(--pp-coffee); border-radius: 6px; background: var(--pp-coffee); color: var(--pp-paper); font: 600 11px/1 var(--font-ui, system-ui); letter-spacing: 0.14em; text-transform: uppercase; cursor: pointer; }
	.btn:disabled { opacity: 0.4; cursor: default; }
	.btn.ghost { background: transparent; color: var(--pp-coffee); border-color: var(--pp-edge-2); }
	.btn.danger { color: var(--pp-red); border-color: var(--pp-red); }
	button, select, input { font: inherit; }
	select, input { color: var(--pp-ink); }
	.btn { font: 600 11px/1 var(--font-ui, system-ui); }
	a:focus-visible, button:focus-visible, select:focus-visible, input:focus-visible, summary:focus-visible { outline: 2px solid var(--pp-tea); outline-offset: 2px; }
	.alert { margin-top: 18px; padding: 12px 14px; border-left: 3px solid var(--pp-red); background: var(--pp-deep); }
	.receipt { margin-top: 18px; padding: 12px 14px; border: 1px solid var(--pp-edge-2); border-radius: 10px; background: var(--pp-paper); }
	.receipt strong { font: 600 12px/1 var(--font-ui, system-ui); letter-spacing: 0.08em; text-transform: uppercase; }
	.receipt ul { margin: 8px 0 0; padding-left: 18px; font-size: 14px; }
	.card { margin-top: 26px; border: 1px solid var(--pp-edge); border-radius: 14px; background: var(--pp-paper); box-shadow: 0 14px 30px -22px rgb(62 36 19 / 45%); }
	.card-head { display: flex; align-items: baseline; justify-content: space-between; gap: 14px; padding: 18px 22px 12px; border-bottom: 1px solid var(--pp-edge); }
	.card-head span { color: var(--pp-ink-3); font-size: 14px; text-align: right; }
	.card-body { padding: 8px 22px 18px; }
	.source-workspace { padding: 1px 16px 16px; border-radius: 8px; background: #fbf9f4; }
	.foot { margin: 0; padding: 14px 22px; border-top: 1px dashed var(--pp-edge-2); color: var(--pp-ink-3); font-size: 15px; }
	.foot a, .empty a { color: var(--pp-tea); }
	.two { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.2fr); gap: 26px; }
	.days { display: flex; gap: 6px; padding: 16px 22px 6px; }
	.days label { display: grid; place-items: center; width: 44px; height: 40px; border: 1px solid var(--pp-edge-2); border-radius: 8px; background: var(--pp-paper); color: var(--pp-ink-2); font: 600 12px/1 var(--font-ui, system-ui); cursor: pointer; }
	.days label.on { border-color: var(--pp-coffee); background: var(--pp-coffee); color: var(--pp-paper); }
	.days abbr { text-decoration: none; }
	.days input { position: absolute; width: 1px; height: 1px; opacity: 0; }
	.days label:has(input:focus-visible) { outline: 2px solid var(--pp-tea); outline-offset: 2px; }
	.clock { display: block; padding: 10px 22px 8px; color: var(--pp-ink-2); }
	.clock input { margin-left: 10px; padding: 8px 10px; border: 1px solid var(--pp-edge-2); border-radius: 8px; background: var(--pp-paper); }
	:global(body[data-time='night']) .clock input { color-scheme: dark; }
	.future { margin: 0; padding: 4px 22px 18px; color: var(--pp-ink-3); font-size: 14px; }
	.future b { margin-left: 6px; color: var(--pp-tea); font: 600 10px/1 var(--font-ui, system-ui); letter-spacing: 0.12em; text-transform: uppercase; }
	.gallery { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; padding: 16px 22px 20px; }
	.look { overflow: hidden; border: 1px solid var(--pp-edge); border-radius: 10px; background: var(--pp-paper); color: var(--pp-ink-2); font-size: 12px; }
	.lead { display: flex; flex-direction: column; gap: 4px; height: 96px; padding: 8px; overflow: hidden; background: var(--stock); color: var(--ink); }
	.lead .ms { color: var(--accent); font: 600 6px/1 var(--font-ui, system-ui); letter-spacing: 0.14em; text-transform: uppercase; }
	.plate { display: block; height: 34%; background: linear-gradient(160deg, var(--accent), var(--second)); }
	.plate.type { background: none; border-top: 3px double var(--ink); }
	.plate.split { align-self: flex-end; width: 45%; }
	.lead strong { font-size: 11px; line-height: 1.05; }
	.look-name { display: block; padding: 6px 8px; border-top: 1px solid var(--pp-edge); }
	.assignment-title { margin: 28px 0 0; padding-top: 22px; border-top: 1px solid var(--pp-edge); font-family: var(--font-display, Georgia, serif); font-size: 20px; }
	.search { display: flex; gap: 8px; margin-top: 14px; }
	.search input[type='search'] { flex: 1; min-height: 38px; padding: 8px 10px; border: 1px solid var(--pp-edge-2); border-radius: 8px; background: var(--pp-paper); }
	.chips { display: flex; flex-wrap: wrap; gap: 8px; margin: 12px 0; }
	.chip { padding: 6px 11px; border: 1px solid var(--pp-edge-2); border-radius: 999px; color: var(--pp-ink-2); font-size: 13px; text-decoration: none; }
	.chip[aria-current='true'] { border-color: var(--pp-coffee); background: var(--pp-coffee); color: var(--pp-paper); }
	.source-list { margin: 0; padding: 0; list-style: none; }
	.source-list li { display: grid; grid-template-columns: minmax(0, 1fr) 150px 150px 120px; gap: 12px; align-items: center; padding: 10px 0; border-bottom: 1px solid var(--pp-edge); }
	.source-list li.removing { opacity: 0.5; }
	.source-name { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
	.source-name span { overflow: hidden; color: var(--pp-ink-2); font-size: 13px; text-overflow: ellipsis; }
	.source-list label { display: flex; flex-direction: column; gap: 4px; color: var(--pp-ink-2); font-size: 12px; }
	.source-list select { min-height: 36px; padding: 5px; border: 1px solid var(--pp-edge-2); border-radius: 8px; background: var(--pp-paper); }
	.source-list .remove { flex-direction: row; align-items: center; }
	.empty { padding: 22px 0; color: var(--pp-ink-2); }
	.more { margin-top: 30px; padding-top: 14px; border-top: 1px solid var(--pp-edge-2); }
	.more summary { cursor: pointer; font: 600 13px/1 var(--font-ui, system-ui); letter-spacing: 0.1em; text-transform: uppercase; }
	.memory p { max-width: 62ch; }
	.hint { color: var(--pp-ink-2); font-size: 14px; }
	.bar { position: fixed; z-index: 5; bottom: 22px; left: calc(50% + 124px); display: flex; align-items: center; gap: 16px; padding: 12px 14px 12px 20px; border-radius: 12px; background: var(--pp-coffee); color: var(--pp-paper); box-shadow: 0 22px 40px -18px rgb(0 0 0 / 60%); transform: translate(-50%, 140%); transition: transform 0.22s cubic-bezier(0.2, 0.8, 0.2, 1); }
	.bar.on { transform: translate(-50%, 0); } @media (scripting: none) { .bar { transform: translate(-50%, 0); } }
	.bar em { color: inherit; font-style: normal; }
	.bar .btn { border-color: var(--pp-paper); background: var(--pp-paper); color: var(--pp-coffee); }
	.bar .btn.ghost { border-color: var(--pp-paper); background: transparent; color: var(--pp-paper); }
	.toast { position: fixed; bottom: 24px; left: 50%; padding: 12px 16px; background: var(--pp-ink); color: var(--pp-paper); box-shadow: 0 12px 30px -12px #0008; transform: translateX(-50%); }
	.toast button { margin-left: 10px; border: 0; background: none; color: var(--pp-paper); text-decoration: underline; cursor: pointer; }
	@media (width <= 900px) {
		.app { grid-template-columns: 1fr; }
		.rail { position: static; flex-direction: row; flex-wrap: wrap; height: auto; }
		.rail nav { flex-direction: row; flex-wrap: wrap; }
		.back { margin-top: 0; padding-top: 0; border-top: 0; }
		main { padding: 24px 16px 140px; }
		.two { grid-template-columns: minmax(0, 1fr); }
		.days { gap: 4px; }
		.days label { flex: 1 1 0; min-width: 0; }
		.gallery { grid-template-columns: repeat(2, minmax(0, 1fr)); }
		.source-list li { grid-template-columns: 1fr 1fr; }
		.bar { left: 50%; }
	}
	@media (prefers-reduced-motion: reduce) { * { transition: none !important; } }
</style>
