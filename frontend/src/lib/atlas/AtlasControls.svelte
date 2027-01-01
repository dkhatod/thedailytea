<script lang="ts">
	/** Lens, planting a name, suggestions, and the way back. Small, plain, out of the picture's way. */
	import { plant, type Thing } from './terms';
	import type { Evidence } from './types';

	type Lens = 'print' | 'follow' | 'keep';
	interface Props { slug: string; evidence: Evidence; lens: Lens; onlens: (l: Lens) => void; planted: Thing[]; onplant: (t: Thing[]) => void; ghosts: boolean; onghosts: (v: boolean) => void; onkeepsake: () => void }
	let { slug, evidence, lens, onlens, planted, onplant, ghosts, onghosts, onkeepsake }: Props = $props();

	const LENSES: { id: Lens; label: string; line: string }[] = [
		{ id: 'print', label: 'Printed', line: 'What this paper printed, day by day.' },
		{ id: 'follow', label: 'Followed', line: 'Follow dates are not kept, so this shows what is followed now.' },
		{ id: 'keep', label: 'Kept', line: 'Your highlights and notes, at the source each came from.' }
	];
	let query = $state('');
	let miss = $state('');
	function submit(e: SubmitEvent) {
		e.preventDefault();
		const q = query.trim();
		if (!q) return;
		const t = plant(evidence, q);
		if (!t) { miss = `Nothing printed in this paper mentions “${q}” yet.`; return; }
		miss = '';
		onplant([...planted.filter((p) => p.id !== t.id), t]);
		query = '';
	}
	const current = $derived(LENSES.find((l) => l.id === lens)!);
</script>

<div class="controls">
	<div class="row">
		<a class="back" href={`/papers/${slug}/settings`}>Settings</a>
		<div class="lens" role="radiogroup" aria-label="What to show">
			{#each LENSES as l (l.id)}
				<button type="button" role="radio" aria-checked={lens === l.id} class:on={lens === l.id} onclick={() => onlens(l.id)}>{l.label}</button>
			{/each}
		</div>
		<button type="button" class="keepsake" onclick={onkeepsake}>Print</button>
	</div>
	<p class="line">{current.line}</p>
	<form onsubmit={submit} class="plant">
		<label class="sr" for="plant-q">Ask about a name</label>
		<input id="plant-q" type="text" bind:value={query} placeholder="Ask about a name, such as Jensen" autocomplete="off" spellcheck="false" />
	</form>
	{#if miss}<p class="miss" role="status">{miss}</p>{/if}
	{#if planted.length}
		<ul class="chips">{#each planted as t (t.id)}<li><span>{t.label}</span><button type="button" aria-label={`Remove ${t.label}`} onclick={() => onplant(planted.filter((p) => p.id !== t.id))}>×</button></li>{/each}</ul>
	{/if}
	<label class="ghosts"><input type="checkbox" checked={ghosts} onchange={(e) => onghosts(e.currentTarget.checked)} /><span>Show suggestions</span></label>
</div>

<style>
	.controls { position: relative; width: 100%; display: grid; gap: 8px; color: var(--ink); font: 400 13px/1.35 'Inter', system-ui, sans-serif; z-index: 2; }
	.row { display: flex; align-items: center; gap: 10px; justify-content: flex-end; }
	.back { margin-right: auto; color: var(--ink); text-underline-offset: 3px; text-decoration-color: color-mix(in srgb, var(--ink) 40%, transparent); }
	.back::before { content: '← '; }
	.lens { display: inline-flex; border: 1px solid color-mix(in srgb, var(--ink) 55%, transparent); border-radius: 999px; padding: 2px; background: color-mix(in srgb, var(--paper) 90%, transparent); }
	.lens button { font: inherit; border: 0; background: none; color: var(--ink); padding: 5px 13px; border-radius: 999px; cursor: pointer; transition: background 160ms ease, color 160ms ease, transform 140ms cubic-bezier(0.23, 1, 0.32, 1); }
	.lens button.on { background: var(--ink); color: var(--paper); }
	.lens button:active { transform: scale(0.97); }
	.keepsake { font: inherit; border: 1px solid color-mix(in srgb, var(--ink) 55%, transparent); background: color-mix(in srgb, var(--paper) 90%, transparent); color: var(--ink); padding: 5px 14px; border-radius: 999px; cursor: pointer; transition: transform 140ms cubic-bezier(0.23, 1, 0.32, 1); }
	.keepsake:active { transform: scale(0.97); }
	button:focus-visible, a:focus-visible, input:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
	.line { margin: 0; text-align: right; font: italic 400 13px/1.35 'Source Serif 4', Georgia, serif; color: color-mix(in srgb, var(--ink) 72%, transparent); }
	.plant input { width: 100%; box-sizing: border-box; font: inherit; color: var(--ink); background: color-mix(in srgb, var(--paper) 92%, transparent); border: 1px solid color-mix(in srgb, var(--ink) 45%, transparent); border-radius: 999px; padding: 8px 16px; }
	.plant input::placeholder { color: color-mix(in srgb, var(--ink) 55%, transparent); font-style: italic; }
	.miss { margin: 0; font-style: italic; color: color-mix(in srgb, var(--ink) 75%, transparent); text-align: right; }
	.chips { list-style: none; margin: 0; padding: 0; display: flex; gap: 6px; flex-wrap: wrap; justify-content: flex-end; }
	.chips li { display: inline-flex; align-items: center; gap: 4px; padding: 2px 4px 2px 12px; border: 1px solid #23585d; border-radius: 999px; color: var(--ink); background: color-mix(in srgb, #23585d 14%, var(--paper)); }
	.chips button { border: 0; background: none; color: inherit; cursor: pointer; font-size: 16px; line-height: 1; padding: 2px 6px; }
	.ghosts { display: inline-flex; gap: 8px; align-items: center; justify-self: end; color: color-mix(in srgb, var(--ink) 75%, transparent); cursor: pointer; }
	.sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
	@media (max-width: 720px) {
		.controls { width: auto; pointer-events: auto; }
		.line, .ghosts, .plant, .miss, .chips { display: none; }
		.row { flex-wrap: wrap; gap: 6px 8px; }
		.back { padding: 6px 0; }
		.keepsake { padding: 6px 14px; }
		.lens { order: 2; flex: 1 1 100%; display: flex; box-sizing: border-box; }
		.lens button { flex: 1 1 0; padding: 6px 8px; }
		.back::before { content: ''; }
	}
</style>
