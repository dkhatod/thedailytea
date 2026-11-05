<script lang="ts">
	import { loadSource } from '../api/itemVersions';
	import type { KeptMaterial } from '../api/notes';
	import type { ReadingContext } from './readingContext';

	let { context, noteKey, ready, kept, onAttach }: {
		context: ReadingContext; noteKey: string; ready: boolean; kept: KeptMaterial | null;
		onAttach?: (id: string) => Promise<boolean>;
	} = $props();
	let title = $state<string | null>(null);
	let dismissed = $state(false);
	let status = $state<'idle' | 'pending' | 'error'>('idle');
	let generation = 0;
	$effect(() => { void noteKey; generation++; status = 'idle'; });
	const attached = $derived(kept?.sources.some((source) => source.itemId === context.itemId) ?? false);
	$effect(() => {
		const current = context;
		let live = true;
		title = null;
		void loadSource({ kind: 'version', id: current.versionId, title: 'Current article' }).then((source) => {
			if (live && source?.itemId === current.itemId) title = source.item.title ?? 'Untitled article';
		});
		return () => { live = false; };
	});
	async function attach() {
		if (!onAttach || !ready || status === 'pending') return;
		const request = generation;
		status = 'pending';
		const ok = await onAttach(context.itemId);
		if (generation === request) status = ok ? 'idle' : 'error';
	}
</script>

{#if ready && title && !dismissed && !attached}
	<aside class="suggestion" aria-label="From your reading">
		<div><span>From your reading</span><strong>{title}</strong><small>Attach the latest saved version to browse its comments.</small></div>
		<div class="actions"><button disabled={!ready || status === 'pending'} onclick={attach}>{status === 'pending' ? 'Attaching…' : 'Attach'}</button><button aria-label="Dismiss article suggestion" onclick={() => dismissed = true}>×</button></div>
		{#if status === 'error'}<p role="status">Could not attach. Try again.</p>{/if}
	</aside>
{/if}

<style>
	.suggestion { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; margin: 0 0 18px; padding: 12px 14px; border: 1px solid var(--n-line); border-radius: 8px; color: var(--n-fg); background: var(--n-note); font: 12px/1.4 system-ui, sans-serif; }
	.suggestion div:first-child { display: grid; gap: 3px; min-width: 0; }
	.suggestion span, .suggestion small { color: var(--n-muted); }
	.suggestion strong { overflow-wrap: anywhere; }
	.actions { display: flex; gap: 6px; }
	.actions button { min-height: 32px; padding: 0 10px; border: 1px solid var(--n-line); border-radius: 6px; background: transparent; }
	.actions button:disabled { opacity: .55; }
	.suggestion p { width: 100%; margin: 0; color: var(--n-error); }
	@media (hover: none), (pointer: coarse) { .actions button { min-width: 44px; min-height: 44px; } }
</style>
