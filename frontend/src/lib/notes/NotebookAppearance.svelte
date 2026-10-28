<script lang="ts">
	import { defaultView, type NotebookView } from './preferences';

	let { view = $bindable() }: { view: NotebookView } = $props();

	function reset(): void {
		// Reset appearance without unexpectedly reopening or resizing the workspace.
		view = { ...defaultView(), libraryOpen: view.libraryOpen, marginOpen: view.marginOpen, marginWidth: view.marginWidth };
	}
</script>

<div class="appearance-panel">
	<header><strong>Appearance</strong><span>On this device</span></header>
	<fieldset>
		<legend>Theme</legend>
		<div class="view-row">
			{#each [['light', 'Paper'], ['sepia', 'Sepia'], ['night', 'Slate']] as [value, label] (value)}
				<button aria-pressed={view.theme === value} onclick={() => (view.theme = value as NotebookView['theme'])}>{label}</button>
			{/each}
		</div>
	</fieldset>
	<fieldset>
		<legend>Accent</legend>
		<div class="view-row">
			{#each [['default', 'Theme'], ['blue', 'Blue'], ['sage', 'Sage'], ['plum', 'Plum']] as [value, label] (value)}
				<button aria-pressed={view.accent === value} onclick={() => (view.accent = value as NotebookView['accent'])}>{label}</button>
			{/each}
		</div>
	</fieldset>
	<fieldset>
		<legend>Writing font</legend>
		<div class="view-row">
			{#each [['serif', 'Serif'], ['sans', 'Sans'], ['mono', 'Mono']] as [value, label] (value)}
				<button aria-pressed={view.font === value} onclick={() => (view.font = value as NotebookView['font'])}>{label}</button>
			{/each}
		</div>
	</fieldset>
	<label class="size-row">
		<span>Text size</span>
		<select aria-label="Text size" value={view.size} onchange={(event) => (view.size = Number(event.currentTarget.value))}>
			{#each [15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25] as size (size)}
				<option value={size}>{size} px</option>
			{/each}
		</select>
	</label>
	<fieldset>
		<legend>Page width</legend>
		<div class="view-row">
			<button aria-pressed={view.width === 'focused'} onclick={() => (view.width = 'focused')}>Focused</button>
			<button aria-pressed={view.width === 'full'} onclick={() => (view.width = 'full')}>Full width</button>
		</div>
	</fieldset>
	<fieldset>
		<legend>Note list</legend>
		<div class="view-row">
			<button aria-pressed={view.density === 'comfortable'} onclick={() => (view.density = 'comfortable')}>Comfortable</button>
			<button aria-pressed={view.density === 'compact'} onclick={() => (view.density = 'compact')}>Compact</button>
		</div>
	</fieldset>
	<footer><button onclick={reset}>Reset appearance</button></footer>
</div>

<style>
	.appearance-panel {
		width: min(300px, calc(100vw - 32px));
		max-height: calc(100dvh - 112px);
		overflow-y: auto;
		overscroll-behavior: contain;
		padding: 16px;
		border-radius: 12px;
		background: var(--n-note);
		color: var(--n-fg);
	}
	header { display: flex; justify-content: space-between; align-items: baseline; gap: 12px; padding-bottom: 14px; }
	header strong { font-size: 13px; font-weight: 600; }
	header span { font-size: 10px; color: var(--n-muted); }
	fieldset { min-width: 0; margin: 0 0 14px; padding: 0; border: 0; }
	legend, .size-row { font-size: 12px; color: var(--n-muted); }
	legend { margin-bottom: 7px; }
	.view-row button { min-height: 34px; font-size: 12px; border-radius: 7px; }
	.size-row { display: flex; align-items: center; justify-content: space-between; gap: 16px; margin-bottom: 16px; }
	select { min-height: 32px; padding: 4px 8px; border: 1px solid var(--n-line); border-radius: 7px; background: var(--n-bg); color: var(--n-fg); font-size: 12px; }
	footer { border-top: 1px solid var(--n-line); padding-top: 10px; }
	footer button { border: 0; background: transparent; padding: 6px 0; color: var(--n-muted); font-size: 11px; }
	footer button:hover { color: var(--n-fg); }
</style>
