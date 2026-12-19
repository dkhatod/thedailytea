<script lang="ts">
	/**
	 * The keepsake studio. The sheet on the right is the sheet that prints: the
	 * choices on the left remove things from it, so what is shown is exactly
	 * what leaves the private collection. Notes and highlights start switched
	 * off; the reader decides.
	 */
	import AtlasChart from './AtlasChart.svelte';
	import { buildIndex, dayLabel, sceneAt } from './model';
	import { deriveFacts } from './terms';
	import type { Layout } from './place';
	import type { Evidence } from './types';

	interface Props { evidence: Evidence; lay: Layout; at: number; night: boolean; onclose: () => void }
	let { evidence, lay, at, night, onclose }: Props = $props();

	let dlg: HTMLDialogElement | undefined = $state();
	let places = $state(true), shelfNames = $state(true), keepsakes = $state(false), rivers = $state(true), ghosts = $state(false);
	let size = $state<'a3' | 'a4' | 'square'>('a3');
	let left = $state(new Set<string>());
	const shelfList = $derived(lay.shelves.filter((s) => s.sourceIds.length));
	const included = $derived(shelfList.filter((s) => !left.has(s.id)));

	// The poster is built from what is allowed to leave, with the same positions as the chart.
	const poster = $derived.by(() => {
		const out = new Set(shelfList.filter((s) => left.has(s.id)).flatMap((s) => s.sourceIds));
		const sources = evidence.sources.filter((s) => !out.has(s.id));
		const keep = new Set(sources.map((s) => s.id));
		const ev: Evidence = {
			...evidence, sources, appearances: evidence.appearances.filter((a) => keep.has(a.sourceId)),
			highlights: keepsakes ? evidence.highlights.filter((h) => !h.sourceId || keep.has(h.sourceId)) : [],
			notes: keepsakes ? evidence.notes : [], suggestions: []
		};
		const facts = deriveFacts(ev);
		const idx = buildIndex(ev);
		return { ev, facts, scene: sceneAt(ev, facts, lay, idx, at, { maxRivers: 3 }) };
	});
	const summary = $derived(`${poster.scene.sources.length} places in ${included.length} of ${shelfList.length} shelves, ${places ? 'with' : 'without'} place names, ${keepsakes ? 'with' : 'without'} your highlights and notes.`);

	$effect(() => { dlg?.showModal(); });
	function toggleShelf(id: string, on: boolean) { const n = new Set(left); if (on) n.delete(id); else n.add(id); left = n; }
</script>

<dialog bind:this={dlg} class="studio" class:night {onclose} aria-label="Print your Atlas">
	<div class="panel">
		<h2>Print your Atlas</h2>
		<p class="lede">The sheet shows exactly what leaves your private collection. Everything is as it stood on {dayLabel(at)}.</p>

		<fieldset>
			<legend>Show</legend>
			<label><input type="checkbox" bind:checked={places} /> Names of places</label>
			<label><input type="checkbox" bind:checked={shelfNames} /> Names of shelves</label>
			<label><input type="checkbox" bind:checked={rivers} /> Shared names</label>
			<label><input type="checkbox" bind:checked={keepsakes} /> Your highlights and notes</label>
			<label><input type="checkbox" bind:checked={ghosts} /> Suggestions</label>
		</fieldset>
		<fieldset>
			<legend>Shelves</legend>
			{#each shelfList as s (s.id)}
				<label><input type="checkbox" checked={!left.has(s.id)} onchange={(e) => toggleShelf(s.id, e.currentTarget.checked)} /> {s.name}</label>
			{/each}
		</fieldset>
		<fieldset>
			<legend>Paper</legend>
			<div class="sizes" role="radiogroup" aria-label="Paper size">
				{#each [['a3', 'A3'], ['a4', 'A4'], ['square', 'Square']] as [id, label]}
					<button type="button" role="radio" aria-checked={size === id} class:on={size === id} onclick={() => (size = id as typeof size)}>{label}</button>
				{/each}
			</div>
		</fieldset>
		<p class="summary" role="status">{summary}</p>
		<div class="actions">
			<button type="button" class="primary" onclick={() => window.print()}>Print or save as PDF</button>
			<button type="button" onclick={() => dlg?.close()}>Done</button>
		</div>
	</div>
	<div class="preview">
		<div class="sheet" class:a3={size === 'a3'} class:a4={size === 'a4'} class:square={size === 'square'} style:--paper={night ? '#171310' : '#f5efe3'} style:--ink={night ? '#f0e6d2' : '#1f1a14'}>
			<AtlasChart evidence={poster.ev} facts={poster.facts} {lay} scene={poster.scene} {at} {night} lens="print" selected={null} onselect={() => {}} ghosts={ghosts} poster={true} show={{ places, shelves: shelfNames, keepsakes, rivers }} inset={{ top: 70, right: 60, bottom: 110, left: 60 }} />
		</div>
	</div>
</dialog>

<style>
	.studio { width: min(1280px, 96vw); height: min(840px, 94vh); max-width: none; max-height: none; padding: 0; border: 1px solid var(--ink, #1f1a14); background: #e9e1d0; color: #1f1a14; display: none; }
	.studio[open] { display: grid; grid-template-columns: 300px 1fr; }
	.studio.night { background: #241b15; color: #f0e6d2; }
	.studio::backdrop { background: rgb(20 14 10 / 62%); }
	.panel { padding: 24px 22px; overflow: auto; font: 400 13.5px/1.45 'Inter', system-ui, sans-serif; border-right: 1px solid color-mix(in srgb, currentColor 30%, transparent); }
	h2 { font: italic 400 26px/1.1 'Playfair Display', Georgia, serif; margin: 0 0 8px; }
	.lede { font: italic 400 14px/1.45 'Source Serif 4', Georgia, serif; margin: 0 0 16px; opacity: 0.8; }
	fieldset { border: 0; padding: 0; margin: 0 0 16px; display: grid; gap: 6px; }
	legend { font-weight: 600; padding: 0; margin-bottom: 6px; }
	label { display: flex; gap: 8px; align-items: flex-start; cursor: pointer; }
	.sizes { display: inline-flex; border: 1px solid color-mix(in srgb, currentColor 50%, transparent); border-radius: 999px; padding: 2px; width: fit-content; }
	.sizes button { font: inherit; border: 0; background: none; color: inherit; padding: 5px 14px; border-radius: 999px; cursor: pointer; }
	.sizes button.on { background: #1f1a14; color: #e9e1d0; }
	.studio.night .sizes button.on { background: #f0e6d2; color: #241b15; }
	.summary { font-style: italic; margin: 8px 0 16px; opacity: 0.85; }
	.actions { display: flex; gap: 10px; flex-wrap: wrap; }
	.actions button { font: inherit; padding: 9px 18px; border-radius: 999px; border: 1px solid currentColor; background: none; color: inherit; cursor: pointer; transition: transform 140ms cubic-bezier(0.23, 1, 0.32, 1); }
	.actions button:active { transform: scale(0.97); }
	.actions .primary { background: #1f1a14; color: #e9e1d0; }
	.studio.night .actions .primary { background: #f0e6d2; color: #241b15; }
	button:focus-visible, input:focus-visible { outline: 2px solid #7a2a18; outline-offset: 2px; }
	.preview { display: grid; place-items: center; padding: 22px; overflow: auto; min-height: 0; }
	.sheet { position: relative; background: var(--paper); box-shadow: 0 0 0 1px rgb(0 0 0 / 25%); overflow: hidden; width: 100%; max-height: 100%; }
	.sheet.a3, .sheet.a4 { aspect-ratio: 1.4142; }
	.sheet.square { aspect-ratio: 1; max-width: 640px; }
	@media (max-width: 800px) {
		.studio[open] { grid-template-columns: 1fr; grid-template-rows: auto 1fr; overflow: auto; }
		.panel { border-right: 0; border-bottom: 1px solid color-mix(in srgb, currentColor 30%, transparent); }
	}
	@media print {
		@page { margin: 0; size: A3 landscape; }
		:global(body *) { visibility: hidden !important; }
		.studio, .studio :global(*) { visibility: visible !important; }
		.studio[open] { position: fixed; inset: 0; width: 100vw; height: 100vh; border: 0; display: block; background: white; }
		.panel { display: none; }
		.preview { padding: 0; display: block; }
		.sheet { width: 100vw; height: 100vh; box-shadow: none; aspect-ratio: auto; max-width: none; }
	}
</style>
