<script lang="ts">
	let { rendered, sourceMode, ready, onRead, onSource, onDelete }: {
		rendered: boolean; sourceMode: boolean; ready: boolean;
		onRead: () => void; onSource: () => void; onDelete: () => void;
	} = $props();
	let menu = $state<HTMLDetailsElement>();
	function close(event: KeyboardEvent) {
		if (event.key !== 'Escape' || !menu?.open) return;
		event.stopPropagation();
		menu.open = false;
		menu.querySelector<HTMLElement>('summary')?.focus();
	}
</script>

<div class="writing-tools" role="group" aria-label="Writing controls">
	<button class="mode-toggle" aria-pressed={rendered} aria-label={rendered ? 'Edit note' : 'Read note'} title={rendered ? 'Edit note' : 'Read note'} onclick={onRead}>
		<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m4 20 4-1L20 7l-3-3L5 16zM14 7l3 3" /></svg>
	</button>
	<button class="mode-toggle" aria-pressed={sourceMode} aria-label="Markdown source" title={sourceMode ? 'Back to Live Preview' : 'Show Markdown source'} disabled={rendered || !ready} onclick={onSource}>
		<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m8 7-5 5 5 5m8-10 5 5-5 5M14 4l-4 16" /></svg>
	</button>
	<details bind:this={menu} class="actions">
		<summary aria-label="Note actions" title="Note actions" onkeydown={close}>⋯</summary>
		<div><button onkeydown={close} onclick={() => { if (menu) menu.open = false; onDelete(); }}>Delete note</button></div>
	</details>
</div>

<style>
	.actions { position: relative; }
	.actions summary { display: grid; place-items: center; width: 30px; height: 30px; border-radius: 7px; cursor: pointer; list-style: none; font-size: 20px; line-height: 1; }
	.actions summary::-webkit-details-marker { display: none; }
	.actions summary:hover { background: var(--n-hover); }
	.actions div { position: absolute; right: 0; top: 34px; z-index: 30; min-width: 130px; padding: 5px; border: 1px solid var(--n-line); border-radius: 8px; background: var(--n-note); }
	.actions button { width: 100%; padding: 8px; border: 0; border-radius: 5px; text-align: left; background: transparent; color: var(--n-fg); }
	.actions button:hover { background: var(--n-hover); }
	@media (hover: none), (pointer: coarse) { .actions summary, .actions button { min-width: 44px; min-height: 44px; } }
</style>
