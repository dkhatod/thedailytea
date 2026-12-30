<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import AtlasChart from '#lib/atlas/AtlasChart.svelte';
	import AtlasControls from '#lib/atlas/AtlasControls.svelte';
	import AtlasKeepsake from '#lib/atlas/AtlasKeepsake.svelte';
	import AtlasSlip from '#lib/atlas/AtlasSlip.svelte';
	import AtlasTimeline from '#lib/atlas/AtlasTimeline.svelte';
	import { since as sinceOf } from '../../../../lib/atlas/detail';
	import { buildIndex, sceneAt, toMs } from '../../../../lib/atlas/model';
	import { layout } from '../../../../lib/atlas/place';
	import type { Selection } from '../../../../lib/atlas/selection';
	import { deriveFacts, type Thing } from '../../../../lib/atlas/terms';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
	const evidence = $derived(data.evidence);
	const facts = $derived(deriveFacts(evidence));
	const lay = $derived(layout(evidence, facts));
	const idx = $derived(buildIndex(evidence));

	const params = $derived(page.url.searchParams);
	const lens = $derived((['print', 'follow', 'keep'] as const).find((l) => l === params.get('lens')) ?? 'print');
	const poster = $derived(params.has('poster'));
	const first = $derived(evidence.editions.length ? toMs(evidence.editions[0].date) : toMs(evidence.now));
	const last = $derived(toMs(evidence.now));
	let at = $state<number | null>(null);
	const when = $derived(at ?? (params.get('at') ? toMs(params.get('at')!) : last));

	let night = $state(false);
	$effect(() => {
		const t = params.get('theme');
		if (t) { night = t === 'night'; return; }
		const read = () => (night = document.body.dataset.time === 'night');
		read();
		const mo = new MutationObserver(read);
		mo.observe(document.body, { attributes: true, attributeFilter: ['data-time'] });
		return () => mo.disconnect();
	});

	// The reader's last look lives on this device only, and holds a date, never an open.
	const lookKey = $derived(`atlas:last-look:${data.slug}`);
	let stored = $state<number | null>(null);
	$effect(() => {
		const raw = localStorage.getItem(lookKey);
		stored = raw ? Number(raw) : null;
		const save = () => { if (data.source !== 'fixture') localStorage.setItem(lookKey, String(Date.now())); };
		addEventListener('pagehide', save);
		return () => { removeEventListener('pagehide', save); save(); };
	});
	const sinceMs = $derived(params.get('since') ? toMs(params.get('since')!) : stored);

	let vw = $state(1440);
	let sideH = $state(0);
	let headerBottom = $state(64);
	$effect(() => {
		const el = document.querySelector('.cartouche');
		if (!el) return;
		const read = () => {
			const h1 = el.querySelector('h1')?.getBoundingClientRect().bottom ?? 0;
			headerBottom = Math.ceil(Math.max(el.getBoundingClientRect().bottom, h1) + 10);
		};
		read();
		const ro = new ResizeObserver(read);
		ro.observe(el);
		return () => ro.disconnect();
	});
	const inset = $derived(poster ? { top: 60, right: 60, bottom: 60, left: 60 } : vw > 900 ? { top: 52, right: 392, bottom: 118, left: 52 } : vw > 720 ? { top: 128, right: 8, bottom: 96, left: 8 } : { top: Math.max(128, headerBottom + sideH + 12), right: 16, bottom: 104, left: 16 });
	let chart: ReturnType<typeof AtlasChart> | undefined = $state();
	let planted = $state<Thing[]>([]);
	let selected = $state<Selection | null>(null);
	let ghosts = $state(typeof window === 'undefined' || window.innerWidth > 720);
	let playing = $state(false);
	// A link from elsewhere (settings, a work) opens the Atlas on that source.
	let linked = false;
	$effect(() => {
		const id = params.get('source');
		if (!id || linked || !chart) return;
		const p = lay.points[id];
		if (!p) return;
		linked = true;
		selected = { kind: 'source', id };
		chart.focus(p.x, p.y, 2.2);
	});
	let printing = $state(false);
	$effect(() => { if (params.has('print')) printing = true; });

	const full = $derived(sceneAt(evidence, facts, lay, idx, when, { planted, maxRivers: 9999, since: sinceMs }));
	const scene = $derived.by(() => {
		const keep = new Set(planted.map((p) => p.id));
		if (selected?.kind === 'river') keep.add(selected.id);
		const top = full.rivers.filter((r) => !r.planted && !keep.has(r.id)).slice(0, 3);
		const picked = full.rivers.filter((r) => keep.has(r.id));
		return { ...full, rivers: [...picked, ...top] };
	});
	const since = $derived(sinceMs ? sinceOf(full, idx, facts, sinceMs) : null);

	// Replaying the paper: ease from where we are to today.
	$effect(() => {
		if (!playing) return;
		const from = when >= last - 1 ? first : when;
		const dur = Math.max(4000, Math.min(14000, 12000 * ((last - from) / (last - first || 1))));
		const t0 = performance.now();
		let raf = 0;
		const step = (now: number) => {
			const p = Math.min(1, (now - t0) / dur);
			const eased = p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2;
			at = from + (last - from) * eased;
			if (p < 1) raf = requestAnimationFrame(step); else playing = false;
		};
		raf = requestAnimationFrame(step);
		return () => cancelAnimationFrame(raf);
	});

	function setLens(l: 'print' | 'follow' | 'keep') {
		const q = new URLSearchParams(page.url.searchParams.toString());
		q.set('lens', l);
		void goto(`?${q}`, { replaceState: true });
	}
</script>

<svelte:head><title>{evidence.paper.name}: Atlas</title></svelte:head>

<svelte:window bind:innerWidth={vw} />

<main class="atlas" class:night aria-label="Atlas of {evidence.paper.name}">
	<AtlasChart bind:this={chart} {evidence} {facts} {lay} {scene} at={when} {night} {lens} {selected} onselect={(s) => (selected = s)} {ghosts} {poster} {inset} />
	{#if !poster}
		<div class="side" bind:clientHeight={sideH} style:--side-top={headerBottom + 'px'}>
		<AtlasControls slug={data.slug} {evidence} {lens} onlens={setLens} {planted} onplant={(t) => { const grew = t.length > planted.length; planted = t; if (grew) selected = { kind: 'river', id: t[t.length - 1].id }; }} {ghosts} onghosts={(v) => (ghosts = v)} onkeepsake={() => (printing = true)} />
		<AtlasSlip slug={data.slug} {evidence} {facts} {idx} {lay} scene={full} rivers={full.rivers} {selected} onselect={(s) => (selected = s)} onat={(t) => { playing = false; at = t; }} {since} {night} />
		{#if evidence.limits.length}
			<div class="limits">
				<h2>What this Atlas cannot prove</h2>
				<ul>{#each evidence.limits as limit}<li>{limit}</li>{/each}</ul>
			</div>
		{/if}
		</div>
		<AtlasTimeline {evidence} {facts} at={when} onat={(t) => { playing = false; at = t; }} {playing} onplay={() => (playing = !playing)} />
	{/if}
	{#if printing}<AtlasKeepsake {evidence} {lay} at={when} {night} onclose={() => (printing = false)} />{/if}
</main>

<style>
	.atlas { position: fixed; inset: 0; z-index: 5; --paper: #f5efe3; --ink: #1f1a14; --accent: #7a2a18; background: var(--paper); color: var(--ink); }
	.side { position: absolute; right: 30px; top: 30px; bottom: 112px; width: 330px; display: flex; flex-direction: column; min-height: 0; pointer-events: none; z-index: 3; }
	.limits { margin-top: 12px; padding: 10px 12px; border-top: 1px solid color-mix(in srgb, var(--ink) 25%, transparent); font-size: 12px; line-height: 1.45; }
	.limits h2 { font-size: 12px; margin: 0 0 6px; }
	.limits ul { margin: 0; padding-left: 16px; }
	.side > :global(*) { pointer-events: auto; }
	@media (max-width: 720px) { .side { right: 14px; left: 14px; top: var(--side-top, 64px); bottom: auto; width: auto; } }
	.atlas.night { --paper: #171310; --ink: #f0e6d2; --accent: #d97b5a; }
</style>
