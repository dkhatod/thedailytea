<script lang="ts">
	import { applyAction, enhance } from '$app/forms';
	import { beforeNavigate, goto } from '$app/navigation';
	import { onMount, tick, untrack } from 'svelte';
	import { WEEKDAYS } from '../../../../lib/paper/schedule';
	import { readerBase } from '../../../../lib/paper/routes';
	import LookGallery from '../../../../lib/settingsV5/LookGallery.svelte';
	import MeasureSpine from '../../../../lib/settingsV5/MeasureSpine.svelte';
	import QuickAddSource from '../../../../lib/settingsV5/QuickAddSource.svelte';
	import SectionList from '../../../../lib/settingsV5/SectionList.svelte';
	import SourceManager from '../../../../lib/paper/SourceManager.svelte';
	import SourceSetupCard from '../../../../lib/settings/SourceSetupCard.svelte';
	import SourceSettingsCard from '../../../../lib/settings/SourceSettingsCard.svelte';
	import SettingsPopup from '../../../../lib/settings/SettingsPopup.svelte';
	import { lastSuccessOf } from '../../../../lib/paper/sources';
	import { page } from '$app/state';
	import { changedDesks, draftsFrom, move, payload, type DeskDraft, type Room } from '../../../../lib/settingsV5/deskChoices';
	import { ACTIVE_PAPER_DIRECTION, deskInk } from '../../../../lib/settingsV5/directions';
	import { arrivalLine, changeCount, memoryLine, receipt } from '../../../../lib/settingsV5/summary';
	import type { LibrarySource, PaperSettingsData, SourceChange, Treatment } from '../../../../lib/settingsV5/types';
	import type { Source } from '../../../../lib/paper/types';
	import type { PageProps } from './$types';
	import '../../../../lib/settingsV5/settings-direction.css';
	import '../../../../lib/settingsV5/settings-surface.css';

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
	let cabinetOpen = $state(false);
	let cabinetToggle: HTMLButtonElement | undefined = $state();
	let cabinetEl: HTMLElement | undefined = $state();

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
	const quickCatalog = $derived(data.sourceWorkspace?.catalog ?? data.quickAdd?.catalog ?? []);
	const quickPlugins = $derived(data.sourceWorkspace?.plugins ?? data.quickAdd?.plugins ?? []);
	const quickProviders = $derived(data.sourceWorkspace?.providers ?? data.quickAdd?.providers ?? null);
	const quickConnections = $derived(data.sourceWorkspace?.connections ?? data.quickAdd?.connections ?? null);
	const existingSources = $derived([
		...data.sources.map((source) => ({ name: source.name, alias: source.alias })),
		...(data.sourceWorkspace?.sources ?? []).map((source: Source) => ({ name: source.name, alias: source.alias, feed_url: source.feed_url ?? null }))
	]);

	$effect(() => {
		if (!dirty) return;
		const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = ''; };
		addEventListener('beforeunload', warn);
		return () => removeEventListener('beforeunload', warn);
	});
	let saving = false;
	beforeNavigate(({ cancel }) => {
		if (dirty && !saving) {
			if (!confirm('You have unsaved changes to this paper. Leave without saving?')) cancel();
		}
	});

	function toggleCabinet() {
		if (cabinetOpen) {
			cabinetOpen = false;
			cabinetToggle?.focus();
			return;
		}
		cabinetOpen = true;
		void tick().then(() => cabinetEl?.querySelector<HTMLElement>('a, button')?.focus());
	}
	function closeCabinet(restoreFocus = false) {
		if (!cabinetOpen) return;
		cabinetOpen = false;
		if (restoreFocus) cabinetToggle?.focus();
	}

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
			receiptLines = ["Memory: forgot this paper's opens"];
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

<svelte:window onkeydown={(event) => {
	if (event.key === 'Escape' && cabinetOpen && !document.querySelector('dialog[open]')) {
		event.preventDefault();
		closeCabinet(true);
	}
}} />

<div class="app ps-root" data-hydrated={enhanced ? 'true' : undefined} data-paper-direction={ACTIVE_PAPER_DIRECTION}>
	<a class="ps-skip" href="#bench">Skip to settings</a>
	<header class="ps-topbar">
		<div class="ps-brand">
			<button
				type="button"
				class="ps-cab-toggle"
				aria-expanded={cabinetOpen}
				aria-controls="cabinet"
				bind:this={cabinetToggle}
				onclick={toggleCabinet}
			>Cabinet</button>
			<a class="ps-home" href="/home">The Daily Tea</a>
			<span class="ps-top-paper">{data.paperName}</span>
		</div>
		<nav class="ps-lens" aria-label="Settings view">
			<a class="ps-lens-btn" href="?view=paper" aria-current={data.view === 'paper' ? 'page' : undefined}>Paper</a>
			<a class="ps-lens-btn" href="?view=library" aria-current={data.view === 'library' ? 'page' : undefined}>Sources</a>
		</nav>
		<div class="ps-top-actions">
			<form method="POST" action="?/generate" class="ps-generate">
				<button
					type="submit"
					class="ps-btn ps-btn-primary"
					disabled={enhanced && dirty}
					title={enhanced && dirty ? 'Save your changes first: the paper is made from what is saved' : 'Make a new edition now'}
				>Generate now</button>
			</form>
		</div>
	</header>

	<div class="ps-shell">
		<aside class="ps-cabinet" id="cabinet" class:open={cabinetOpen} aria-label="Settings" bind:this={cabinetEl}>
			<div class="ps-cab-head">
				<span class="ps-cab-title">Cabinet</span>
				<span class="ps-cab-counts">{shownDesks} of {desks.length} sections</span>
			</div>
			<div class="ps-cab-paper">
				<a class="ps-brand-link" href="/home">The Daily Tea</a>
				<p class="ps-papername">{data.paperName} · {inPaper.length} sources</p>
			</div>
			<nav class="ps-cab-nav" aria-label="Paper settings">
				<a href="?view=paper#sections" aria-current={data.view === 'paper' ? 'page' : undefined} onclick={() => closeCabinet()}>Sections <small>{shownDesks} of {desks.length}</small></a>
				<a href="?view=paper#arrival" onclick={() => closeCabinet()}>Arrival <small>{arrivalLine(days, time)}</small></a>
				<a href="?view=paper#look" onclick={() => closeCabinet()}>Look <small>Paper</small></a>
				<a href="?view=library" aria-current={data.view === 'library' ? 'page' : undefined} onclick={() => closeCabinet()}>Sources <small>{inPaper.length}</small></a>
				<a href={`/papers/${data.slug}/atlas`} data-testid="atlas-door" title="How this paper grew from what it printed" onclick={() => closeCabinet()}>Atlas <small>How it grew</small></a>
			</nav>
			<a class="ps-back" href={data.latest ? `${readerBase(data.slug)}/${data.latest}` : readerBase(data.slug)} onclick={() => closeCabinet()}>&larr; Open today’s paper</a>
		</aside>
		<button
			type="button"
			class="ps-cab-scrim"
			aria-label="Close cabinet"
			hidden={!cabinetOpen}
			onclick={() => closeCabinet(true)}
		></button>

		<main class="ps-main" id="bench">
			<header class="ps-masthead">
				<div class="ps-masthead-copy">
					<p class="ps-kicker">Settings / {data.view === 'paper' ? 'Paper' : 'Sources'}</p>
					<h1>{data.paperName}</h1>
					<p class="ps-lede">Choose what the paper gives room to. It takes effect with the next edition.</p>
				</div>
				<dl class="ps-mast-meta">
					<div><dt>Next press</dt><dd>{arrivalLine(days, time)}</dd></div>
					<div><dt>In this paper</dt><dd>{inPaper.length} {inPaper.length === 1 ? 'source' : 'sources'}</dd></div>
					<div><dt>Latest edition</dt><dd>{data.latest != null ? `No. ${data.latest}` : 'None yet'}</dd></div>
				</dl>
			</header>

			{#if message}<p role="alert" class="ps-alert" data-testid="settings-error">{message}</p>{/if}
			{#if receiptLines.length}
				<aside class="ps-receipt" aria-label="What was saved" data-testid="save-receipt">
					<strong class="ps-receipt-stamp">Saved</strong>
					<ul>{#each receiptLines as line, index (`${index}-${line}`)}<li>{line}</li>{/each}</ul>
				</aside>
			{/if}

			<QuickAddSource
				catalog={quickCatalog}
				plugins={quickPlugins}
				providers={quickProviders}
				connections={quickConnections}
				actionPath={`/papers/${data.slug}/settings`}
				slug={data.slug}
				existing={existingSources}
				form={form as never}
				uid="settings-quick"
			/>

			{#if data.view === 'library'}
				<section class="ps-sheet ps-library" aria-labelledby="library-title">
					<header class="ps-sheet-head">
						<h2 id="library-title">Sources</h2>
						<span>{data.summary.total} sources · {inPaper.length} in this paper</span>
					</header>
					<div class="ps-library-body">
						{#if data.sourceWorkspace}
							<div class="ps-source-workspace"><SourceManager sources={data.sourceWorkspace.sources} catalog={data.sourceWorkspace.catalog} plugins={data.sourceWorkspace.plugins} providers={data.sourceWorkspace.providers} connections={data.sourceWorkspace.connections} notice={data.sourceWorkspace.notice} form={form as never} actionPath={`/papers/${data.slug}/settings`} showHeading={false} /></div>
						{/if}
						<h3 class="ps-assignment-title">Section assignments</h3>
						<p class="ps-help">Paper decides files each source by what it publishes. Pick a section to route its stories there. Treatment changes how they print: Always feature makes its stories feature candidates first; List only keeps them as rows and never features them. Remove takes the source out of this paper; your account keeps it.</p>
						<form method="GET" class="ps-search" role="search">
							<input type="hidden" name="view" value="library" />
							<input type="search" name="q" value={data.q} placeholder="Search sources, writers, bundles" aria-label="Search sources" />
							<input type="hidden" name="scope" value={data.scope} />
							<button type="submit" class="ps-btn">Search</button>
						</form>
						<div class="ps-chips" role="group" aria-label="Library scope">
							<a class="ps-chip" href="?view=library&scope=paper&q={encodeURIComponent(data.q)}" aria-current={data.scope === 'paper' ? 'true' : undefined}>In this paper · {data.summary.in_paper}</a>
							<a class="ps-chip" href="?view=library&scope=all&q={encodeURIComponent(data.q)}" aria-current={data.scope === 'all' ? 'true' : undefined}>All your sources · {data.summary.total}</a>
						</div>
						<form id="settings-form" method="POST" action="?/save" use:enhance={onSubmit} data-testid="settings-form">
							{#if !libraryRow}
								<p class="ps-empty">No sources in this paper yet. <a href="/sources">Add a source</a> to give it something to print.</p>
							{:else}
								<ul class="ps-source-list" data-testid="library-rows">
									{#each sources as source (source.id)}
										<li class:removing={changes[source.id]?.remove === true} data-ink={deskInk(source.desk)}>
											<div class="ps-source-name">
												<strong>{source.name}</strong>
												<span>{source.alias ?? 'No alias'} · {source.failing ? 'failing' : source.health} · {source.kinds.join(', ') || 'unknown kind'}{#if source.in_paper} · <a href={`/papers/${data.slug}/atlas?source=${encodeURIComponent(source.id)}`}>See it in the Atlas</a>{/if}</span>
											</div>
											<label>
												<span>Section</span>
												<select name={`desk:${source.id}`} value={source.desk ?? 'auto'} onchange={(event) => chooseDesk(source.id, event.currentTarget.value)}>
													<option value="auto">Paper decides</option>
													{#each desks as desk (desk.id)}<option value={desk.id}>{desk.name}</option>{/each}
												</select>
											</label>
											<label>
												<span>Treatment</span>
												<select name={`treatment:${source.id}`} value={source.treatment === 'always_feature' ? 'always' : source.treatment === 'list_only' ? 'list' : 'auto'} onchange={(event) => chooseTreatment(source.id, event.currentTarget.value)}>
													<option value="auto">Paper decides</option>
													<option value="always">Always feature</option>
													<option value="list">List only</option>
												</select>
											</label>
											<label class="ps-remove">
												<input type="checkbox" name={`remove:${source.id}`} checked={changes[source.id]?.remove === true} onchange={(event) => chooseRemove(source.id, event.currentTarget.checked)} />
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
					<MeasureSpine drafts={desks} />
					<section class="ps-sheet ps-sections" id="sections" aria-labelledby="sections-title">
						<header class="ps-sheet-head">
							<h2 id="sections-title">Sections</h2>
							<span>Room is how much of the paper a section gets. Hide one to leave it out.</span>
						</header>
						<p class="ps-help ps-knob-help">Room sets how much space a section gets: less, usual or more. Move changes the print order; moving a section can also change which section claims a story. Hide leaves it out of the next edition. Collapse only folds this list and changes nothing in the paper.</p>
						<SectionList drafts={desks} changed={deskChanges} sources={sourcesByDesk} recentSources={recentSources} addPath={`/papers/${data.slug}/settings`} onroom={setRoom} onhide={setHidden} onmove={moveDesk} />
						<p class="ps-foot">
							{#if unfiled.length}{unfiled.length} {unfiled.length === 1 ? 'source is' : 'sources are'} filed by the paper by what {unfiled.length === 1 ? 'it is' : 'they are'}.{' '}{/if}Choose a section for one source in the <a href="?view=library">Sources</a>.
						</p>
						<p class="ps-not-yet"><strong>Not built yet</strong> Custom sections, your own sub-sections, routing rules by what a source publishes, and smart sorting are not available in this paper yet.</p>
					</section>

					<div class="ps-two">
						<section class="ps-sheet ps-arrival" id="arrival" aria-labelledby="arrival-title">
							<header class="ps-sheet-head">
								<h2 id="arrival-title">When your paper arrives</h2>
								<span class="ps-zone">{data.timezone}</span>
							</header>
							<p class="ps-help">Prints on these days at this local time ({data.timezone}). It takes effect with the next edition.</p>
							<div class="ps-days days" role="group" aria-label="Days this paper prints">
								{#each WEEKDAYS as day (day.iso)}
									<label class:on={days.includes(day.iso)}>
										<input type="checkbox" name="day" value={day.iso} checked={days.includes(day.iso)} onchange={(event) => toggleDay(day.iso, event.currentTarget.checked)} />
										<abbr title={day.long}>{day.short}</abbr>
									</label>
								{/each}
							</div>
							<label class="ps-clock">Press runs at <input type="time" name="time" required bind:value={time} /></label>
							<p class="ps-future">A second time or a custom length <b>Not saved yet</b></p>
						</section>

						<section class="ps-sheet ps-look-sheet" id="look" aria-labelledby="look-title">
							<header class="ps-sheet-head">
								<h2 id="look-title">Look</h2>
								<span class="ps-stamp">Not saved yet</span>
							</header>
							<LookGallery paperName={data.paperName} />
						</section>
					</div>
				</form>
			{/if}

			<details class="ps-more more" data-testid="more-panel">
				<summary>More</summary>
				<section class="ps-memory memory" aria-labelledby="memory-title">
					<h2 id="memory-title">Memory</h2>
					<p>{memoryLine({ ...data.memory, opened: memoryOpened })}</p>
					<p class="ps-help">Forget clears what you opened in this paper. The paper’s back numbers stay.</p>
					<form method="POST" action="?/forget" onsubmit={forgetClicked}>
						<button type="submit" class="ps-btn ps-btn-ghost ps-btn-danger">Forget what I opened in this paper</button>
					</form>
				</section>
			</details>
		</main>
	</div>
</div>

{#if data.sourceWorkspace && (data.sourceWorkspace.openSetup || data.sourceWorkspace.openSettings)}
	<div class="ps-popup-root" data-paper-direction={ACTIVE_PAPER_DIRECTION}>
		<SettingsPopup onclose={() => void goto(`?view=library`)}>
			{#if data.sourceWorkspace.openSetup}
				<SourceSetupCard plugin={data.sourceWorkspace.openSetup} link={data.sourceWorkspace.setupLink ?? ''} section={page.url.searchParams.get('section') ?? ''} result={form as never} action="?/setupSource" closeHref="?view=library" />
			{:else if data.sourceWorkspace.openSettings}
				<SourceSettingsCard settings={data.sourceWorkspace.openSettings} knownTags={data.sourceWorkspace.tags} lastSuccessAt={lastSuccessOf(data.sourceWorkspace.sources, data.sourceWorkspace.openSettings.id)} action={`?settings=${encodeURIComponent(data.sourceWorkspace.openSettings.id)}&/saveSource`} result={form as never} closeHref="?view=library" />
			{/if}
		</SettingsPopup>
	</div>
{/if}

<div class="bar ps-savebar" class:on={dirty} role="status" data-testid="save-hint" data-dirty={dirty}>
	<span><em>{changeLabel}</em> unsaved {changeLabel === 1 ? 'change' : 'changes'}</span>
	{#if enhanced}<button type="button" class="ps-btn ps-btn-ghost" onclick={discard}>Discard</button>{/if}
	<button type="submit" form="settings-form" class="ps-btn" disabled={!dirty && enhanced}>Save changes</button>
</div>

{#if forgetPending}
	<div class="ps-toast" role="status">Opens will be cleared in 8 seconds. <button type="button" onclick={undoForget}>Undo</button></div>
{/if}
