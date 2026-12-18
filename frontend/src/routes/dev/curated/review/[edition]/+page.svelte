<script lang="ts">
	/**
	 * The review station: one edition, page by page, beside its reasons (DK0375).
	 *
	 * The owner reads every composed page here before he judges the paper, and the team
	 * reads every composer change here. The station owns one piece of state — where the
	 * reader is and what is switched on — and hands everything else down. It composes
	 * nothing and measures nothing: the bundle is what the engine did.
	 *
	 * Keys: ←/→ (or PageUp/PageDown) turn, Home/End jump, `f` fit, `n` findings,
	 * `r` the reference.
	 */
	import { onMount } from 'svelte';
	import { page as current } from '$app/state';
	import { goto } from '$app/navigation';
	import '../../../../../lib/curated/curated-fonts.css';
	import ReviewPlate, { type Selection } from '../../../../../lib/curated/review/ReviewPlate.svelte';
	import ReviewInspector from '../../../../../lib/curated/review/ReviewInspector.svelte';
	import FeatureVerdicts from '../../../../../lib/curated/review/FeatureVerdicts.svelte';
	import NotesBox from '../../../../../lib/curated/review/NotesBox.svelte';
	import ReferencePanel from '../../../../../lib/curated/review/ReferencePanel.svelte';
	import { builtWhen } from '../../../../../lib/curated/review/bundle';
	import {
		badness,
		findingsOnPage,
		frameOf,
		type ReviewBundle,
		type ReviewIndex
	} from '../../../../../lib/curated/review/bundle';
	import type { Page } from '../../../../../lib/curated/page-plan';
	import type { PageNote } from '../../../../../lib/curated/review/notes';
	import type { FeatureVerdict, Verdict } from '../../../../../lib/curated/review/verdicts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	const bundle = $derived(data.bundle as ReviewBundle);
	const index = $derived(data.index as ReviewIndex);
	/** The notes he saved this session, over the ones the server read for this edition. */
	let saved = $state<Record<number, PageNote | null>>({});
	const notes = $derived({ ...(data.notes ?? {}), ...saved });

	/**
	 * The owner's verdicts on the editor's features: the ones the server read, over the ones
	 * he gave this session (a `null` is a tap he took back, like an emptied page note).
	 */
	let answered = $state<Record<string, FeatureVerdict | null>>({});
	const verdicts = $derived.by(() => {
		const all: Record<string, FeatureVerdict> = { ...(data.verdicts ?? {}) };
		for (const [itemId, verdict] of Object.entries(answered)) {
			if (verdict) all[itemId] = verdict;
			else delete all[itemId];
		}
		return all;
	});
	let verdictBusy = $state<Record<string, boolean>>({});
	let verdictStatus = $state<'idle' | 'saved' | 'failed'>('idle');
	let verdictFailure = $state('');

	/** The features the editor chose, lead first, as the side panel asks about them. */
	const features = $derived(
		[...bundle.editorial.features]
			.sort((a, b) => (a.item_id === bundle.editorial.lead ? -1 : b.item_id === bundle.editorial.lead ? 1 : 0))
			.map((feature) => ({
				item_id: feature.item_id,
				title: bundle.items[feature.item_id]?.title ?? feature.item_id,
				lead: feature.item_id === bundle.editorial.lead,
				mode: feature.mode
			}))
	);
	/** The features the page on the stage prints, which the inspector asks about. */
	function featuresOn(pageN: number) {
		const page = pages.find((entry) => entry.n === pageN);
		const on = new Set(page?.feats ?? []);
		return features.filter((feature) => on.has(feature.item_id));
	}

	/** One owner for the save: both the panel and the inspector call this. */
	async function saveVerdict(itemId: string, verdict: Verdict | null) {
		verdictBusy = { ...verdictBusy, [itemId]: true };
		verdictStatus = 'idle';
		try {
			const response = await fetch('/dev/curated/review/verdicts', {
				method: 'POST',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify({ edition: bundle.edition_id, item_id: itemId, verdict })
			});
			if (!response.ok) {
				verdictFailure = await response.text();
				verdictStatus = 'failed';
				return;
			}
			const saved = (await response.json()) as { verdict: FeatureVerdict | null };
			answered = { ...answered, [itemId]: saved.verdict };
			verdictStatus = 'saved';
		} catch (error) {
			verdictFailure = error instanceof Error ? error.message : 'The verdict did not save.';
			verdictStatus = 'failed';
		} finally {
			const busy = { ...verdictBusy };
			delete busy[itemId];
			verdictBusy = busy;
		}
	}

	/** The frame the station draws: the URL's, or the first the style declares. */
	let frameId = $state(current.url.searchParams.get('frame') ?? '');
	const frame = $derived(frameOf(bundle, frameId === '' ? null : frameId));
	/** The page the reader is on, as a 0-based index into the frame's pages. */
	let pageIndex = $state(Math.max(0, Number(current.url.searchParams.get('page') ?? '1') - 1));
	let fit = $state(current.url.searchParams.get('fit') === '1');
	let findings = $state(current.url.searchParams.get('findings') !== '0');
	let reference = $state(current.url.searchParams.get('reference') === '1');	let selected = $state<Selection | null>(null);
	/** Whether the station is interactive: a click on server HTML arrives here first. */
	let hydrated = $state(false);
	onMount(() => {
		hydrated = true;
	});

	const pages = $derived((frame?.plan?.pages ?? []) as Page[]);
	let host = $state<HTMLElement | null>(null);
	let width = $state(0);
	let height = $state(0);
	/** One page on a narrow stage (as the reader will see the phone), two on a wide one. */
	const perSpread = $derived(width > 0 && width < 760 ? 1 : 2);
	const start = $derived(
		Math.min(
			pageIndex - (pageIndex % perSpread),
			Math.max(0, pages.length - 1)
		)
	);
	const shown = $derived(pages.slice(start, start + perSpread));
	/** The page the reader is on. A spread draws two; a link to `?page=2` focuses the second. */
	const focused = $derived(pages[pageIndex] ?? shown[0] ?? null);
	const position = $derived(
		shown.length > 1
			? `${shown[0].n}–${shown[shown.length - 1].n} of ${pages.length}`
			: `${shown[0]?.n ?? 0} of ${pages.length}`
	);
	/** The page the inspector explains: the selected one, or the page the reader is on. */
	const inspected = $derived.by(() => {
		const at = selected?.page_n;
		const chosen = at === undefined ? undefined : pages.find((page) => page.n === at);
		return chosen || focused || shown[0] || null;
	});
	const primitive = $derived(
		inspected && selected && selected.page_n === inspected.n
			? (inspected.primitives[selected.index] ?? null)
			: null
	);
	const critic = $derived(bundle.critic);
	/** The critic's report for the frame on the stage: the two frames earn different costs. */
	const report = $derived(critic.frames?.[frame?.frame.frame_id ?? ''] ?? null);

	$effect(() => {
		if (!host) return;
		const observer = new ResizeObserver(() => {
			width = host!.clientWidth;
			height = host!.clientHeight;
		});
		observer.observe(host);
		return () => observer.disconnect();
	});

	/** The one transform: every page box is drawn at its composed size and scaled here. */
	const gap = 28;
	const scale = $derived.by(() => {
		if (!frame?.plan || width === 0 || height === 0) return 1;
		const natural = shown.length * frame.frame.width_px + (shown.length - 1) * gap;
		return Math.max(0.05, Math.min(width / natural, height / frame.frame.height_px));
	});

	/** Keep the URL shareable: a link to a page, a frame and the switches (no reload). */
	$effect(() => {
		if (!hydrated || !frame) return;
		const query = new URLSearchParams();
		query.set('page', String(focused?.n ?? shown[0]?.n ?? 1));
		if (frame.frame.frame_id !== bundle.frames[0]?.frame.frame_id) {
			query.set('frame', frame.frame.frame_id);
		}
		if (fit) query.set('fit', '1');
		if (!findings) query.set('findings', '0');
		if (reference) query.set('reference', '1');
		void goto(`${current.url.pathname}?${query.toString()}`, {
			shallow: true,
			replace: true,
			reset: false
		});
	});

	function turn(delta: number) {
		const next = Math.min(
			Math.max(0, pageIndex + delta * perSpread),
			Math.max(0, pages.length - 1)
		);
		if (next === pageIndex) return;
		pageIndex = next;
		selected = null;
	}

	function turnTo(pageN: number) {
		pageIndex = Math.max(0, pages.findIndex((page) => page.n === pageN));
		selected = null;
	}

	function select(selection: Selection) {
		selected = selection;
	}

	function selectItem(itemId: string) {
		const at = inspected?.primitives.findIndex((entry) => entry.item_id === itemId) ?? -1;
		if (at >= 0 && inspected) selected = { page_n: inspected.n, index: at };
	}

	function switchFrame(id: string) {
		frameId = id;
		pageIndex = 0;
		selected = null;
	}

	function onkey(event: KeyboardEvent) {
		const tag = (event.target as HTMLElement | null)?.tagName ?? '';
		if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
		switch (event.key) {
			case 'ArrowRight':
			case 'PageDown':
				turn(1);
				break;
			case 'ArrowLeft':
			case 'PageUp':
				turn(-1);
				break;
			case 'Home':
				turnTo(1);
				break;
			case 'End':
				turnTo(pages.at(-1)?.n ?? 1);
				break;
			case 'f':
				fit = !fit;
				break;
			case 'n':
				findings = !findings;
				break;
			case 'r':
				reference = !reference;
				break;
			default:
				return;
		}
		event.preventDefault();
	}

	const nearby = $derived.by(() => {
		const at = index.editions.findIndex((entry) => entry.edition_id === bundle.edition_id);
		return {
			previous: at > 0 ? index.editions[at - 1] : null,
			next: at >= 0 && at < index.editions.length - 1 ? index.editions[at + 1] : null
		};
	});
</script>

<svelte:window onkeydown={onkey} />

<svelte:head>
	<title>{bundle.label} — review station</title>
	<meta name="robots" content="noindex" />
</svelte:head>

<div class="station" data-edition={bundle.edition_id} data-kind={bundle.kind} data-hydrated={hydrated}>
	<header class="topbar">
		<div class="identity">
			<a class="back" href="/dev/curated/review">All editions</a>
			<span class="label">{bundle.label}</span>
			<span class="date">{bundle.date}</span>
			<span class="kind" data-kind={bundle.kind}>{bundle.kind}</span>
			{#if nearby.previous}
				<a class="step" href={`/dev/curated/review/${nearby.previous.edition_id}`} title={`Previous edition: ${nearby.previous.label}`}>‹</a>
			{/if}
			{#if nearby.next}
				<a class="step" href={`/dev/curated/review/${nearby.next.edition_id}`} title={`Next edition: ${nearby.next.label}`}>›</a>
			{/if}
		</div>

		<div class="controls">
			<div class="frames" role="group" aria-label="Frame">
				{#each bundle.frames as entry (entry.frame.frame_id)}
					<button
						type="button"
						aria-pressed={entry.frame.frame_id === frame?.frame.frame_id}
						disabled={entry.plan === null}
						title={entry.refusal ?? `${entry.frame.frame_id}, ${entry.frame.width_px} × ${entry.frame.height_px} px`}
						onclick={() => switchFrame(entry.frame.frame_id)}
					>
						{entry.frame.frame_id}
					</button>
				{/each}
			</div>

			{#if pages.length > 0}
				<div class="turns" role="group" aria-label="Turn the pages">
					<button type="button" onclick={() => turn(-1)} disabled={start === 0} aria-label="Previous page">←</button>
					<span class="position" data-position={position}>{position}</span>
					<button
						type="button"
						onclick={() => turn(1)}
						disabled={start + perSpread >= pages.length}
						aria-label="Next page">→</button
					>
				</div>
			{/if}

			<div class="switches" role="group" aria-label="Overlays">
				<button type="button" aria-pressed={fit} onclick={() => (fit = !fit)}>Fit</button>
				<button type="button" aria-pressed={findings} onclick={() => (findings = !findings)}>
					Findings
				</button>
				<button type="button" aria-pressed={reference} onclick={() => (reference = !reference)}>
					Reference
				</button>
			</div>
		</div>
	</header>

	<div class="body">
		<main class="stage" bind:this={host} data-scale={scale} data-frame={frame?.frame.frame_id}>
			{#if !frame || frame.plan === null}
				<div class="refusal" data-refusal>
					<h2>The composer refused this edition</h2>
					<p>{frame?.refusal ?? 'The bundle holds no page plan for this frame.'}</p>
					<p class="hint">
						A refusal is a fact about the engine, shown as it is. Run
						<code>uv run python -m app.curated.probes.review</code> again after a fix.
					</p>
				</div>
			{:else}
				<div class="spread" style:gap="{gap}px" style:transform="scale({scale})">
					{#each shown as page (page.n)}
						<ReviewPlate
							{page}
							plan={frame.plan}
							frame={frame.frame}
							{selected}
							{fit}
							{findings}
							pins={findingsOnPage(bundle, frame.frame.frame_id, page.n)}
							onselect={select}
						/>
					{/each}
				</div>
			{/if}
		</main>

		<ReferencePanel
			bundle={bundle}
			pageN={focused?.n ?? shown[0]?.n ?? 1}
			open={reference}
			ontoggle={() => (reference = !reference)}
		/>

		{#if frame && pages.length > 0}
			<div class="side">
				<ReviewInspector
					{bundle}
					{frame}
					page={inspected}
					selected={primitive}
					onselectitem={selectItem}
					{verdicts}
					pageFeatures={inspected ? featuresOn(inspected.n) : []}
					onsaveverdict={saveVerdict}
					busy={verdictBusy}
				/>
				<FeatureVerdicts
					features={features}
					{verdicts}
					onsave={saveVerdict}
					busy={verdictBusy}
					heading="Would you have featured these?"
					empty="This edition has no features."
				/>
				{#if verdictStatus === 'saved'}
					<p class="verdict-state" data-verdict-state="saved">verdict saved</p>
				{:else if verdictStatus === 'failed'}
					<p class="verdict-state fail" data-verdict-state="failed">{verdictFailure}</p>
				{/if}
				<NotesBox
					editionId={bundle.edition_id}
					pageN={focused?.n ?? 1}
					note={notes[focused?.n ?? 1] ?? null}
					where={data.source}
					onsaved={(note) => {
						saved = { ...saved, [focused?.n ?? 1]: note };
					}}
				/>
			</div>
		{/if}
	</div>

	<footer class="foot">
		<span>{pages.length} pages</span>
		<span class="sep">·</span>
		<span>{data.source}</span>
		<span class="sep">·</span>
		<span data-built={index.built_at ?? 'unknown'}>built {builtWhen(index)}</span>
		{#if bundle.kind === 'real'}
			<span class="sep">·</span>
			<span title="real sources’ text: never committed">private source text</span>
		{/if}
		<span class="sep">·</span>
		<span>
			{bundle.badness === null ? 'badness not computed' : `badness ${badness(bundle.badness)}`}
			{#if critic.status === 'absent'}
				· <span class="muted">the critic is absent: {critic.note}</span>
			{:else}
				· {report?.findings ?? 0} findings in this frame
			{/if}
		</span>
		<span class="sep">·</span>
		<span class="keys">← → turn · f fit · n findings · r reference</span>
	</footer>
</div>

<style>
	.station {
		position: fixed;
		inset: 0;
		z-index: 1000;
		display: flex;
		flex-direction: column;
		background: #131615;
		color: #d9dbd7;
		font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
		font-size: 12px;
	}
	.topbar {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 16px;
		padding: 10px 16px;
		border-bottom: 1px solid #2c302e;
		background: #191c1b;
	}
	.identity,
	.controls {
		display: flex;
		align-items: center;
		gap: 10px;
		min-width: 0;
	}
	.back {
		color: #9aa3a0;
		text-decoration: none;
		border-bottom: 1px solid #39403c;
	}
	.back:hover,
	.back:focus-visible {
		color: #fff;
		border-color: #6b7a72;
	}
	.label {
		font-weight: 600;
		color: #f2f1ee;
		white-space: nowrap;
	}
	.date,
	.kind {
		color: #79837d;
		white-space: nowrap;
	}
	.kind {
		border: 1px solid #39403c;
		border-radius: 999px;
		padding: 0 7px;
		font-size: 10px;
		letter-spacing: 0.04em;
		text-transform: uppercase;
	}
	.kind[data-kind='real'] {
		color: #d8a05a;
		border-color: #4a3b26;
	}
	.step {
		color: #79837d;
		text-decoration: none;
		padding: 0 2px;
	}
	.step:hover,
	.step:focus-visible {
		color: #fff;
	}
	button {
		padding: 4px 9px;
		border: 1px solid #39403c;
		border-radius: 3px;
		background: #202523;
		color: #cfd5d0;
		font: inherit;
		cursor: pointer;
	}
	button:hover:not(:disabled) {
		border-color: #5b6b63;
		color: #fff;
	}
	button:focus-visible {
		outline: 2px solid #4d6f92;
		outline-offset: 1px;
	}
	button[aria-pressed='true'] {
		background: #33403a;
		border-color: #56695f;
		color: #fff;
	}
	button:disabled {
		opacity: 0.4;
		cursor: default;
	}
	.frames,
	.turns,
	.switches {
		display: flex;
		align-items: center;
		gap: 2px;
	}
	.switches {
		gap: 6px;
	}
	.position {
		min-width: 74px;
		text-align: center;
		color: #9aa3a0;
		font-variant-numeric: tabular-nums;
	}
	.body {
		flex: 1;
		display: flex;
		min-height: 0;
	}
	/* The inspector column: it scrolls, and the note box stays under it. */
	.side {
		width: 340px;
		flex: none;
		display: flex;
		flex-direction: column;
		min-height: 0;
		background: #1b1e1d;
		border-left: 1px solid #2c302e;
	}
	.side :global(.inspector) {
		width: auto;
		flex: 1;
		border-left: 0;
	}
	.side :global(.notes) {
		flex: none;
		padding: 14px 20px 16px;
		border-top: 1px solid #2c302e;
	}
	.stage {
		flex: 1;
		min-width: 0;
		display: flex;
		align-items: center;
		justify-content: center;
		padding: 20px;
		overflow: hidden;
	}
	.spread {
		display: flex;
		align-items: flex-start;
		flex: none;
		transform-origin: center center;
	}
	.refusal {
		max-width: 520px;
		padding: 20px 24px;
		border: 1px solid #4a3b26;
		border-radius: 4px;
		background: #201b15;
	}
	.refusal h2 {
		margin: 0 0 8px;
		font-size: 15px;
		color: #e8c79a;
	}
	.refusal p {
		margin: 0 0 8px;
		line-height: 20px;
		color: #cfc4b4;
	}
	.refusal code {
		font-family: ui-monospace, 'SFMono-Regular', monospace;
		font-size: 11px;
	}
	.hint {
		color: #8d8375;
	}
	.foot {
		display: flex;
		flex-wrap: wrap;
		gap: 6px;
		padding: 7px 16px;
		border-top: 1px solid #2c302e;
		background: #191c1b;
		color: #79837d;
		font-size: 11px;
	}
	.sep {
		color: #3f4744;
	}
	.muted {
		color: #6f7973;
	}
	.keys {
		margin-left: auto;
		color: #5f6a65;
	}

	/* A narrow screen shows one page at a time, as the reader will see it, and the
	   inspector sits under the page rather than beside it. */
	@media (max-width: 1000px) {
		.body {
			flex-direction: column;
			overflow-y: auto;
		}
		.stage {
			flex: none;
			height: 48vh;
			padding: 12px;
		}
		.body :global(.inspector) {
			width: auto;
			border-left: 0;
			border-top: 1px solid #2c302e;
		}
		.side {
			width: auto;
			border-left: 0;
			border-top: 1px solid #2c302e;
		}
		.topbar {
			flex-wrap: wrap;
			gap: 8px;
			padding: 8px 10px;
		}
		.controls {
			flex-wrap: wrap;
			row-gap: 6px;
		}
		.identity .date {
			display: none;
		}
	}
</style>
