<script lang="ts">
	/**
	 * The appearance and saving controls. Presentational: it receives the current
	 * values and reports a choice. Choosing a value keeps the menu open so you can
	 * compare options; a click outside dismisses it.
	 */
	let { theme, intensity, writeOnSave, density, onTheme, onIntensity, onWriteOnSave, onDensity }: {
		theme: 'light' | 'sepia' | 'night';
		intensity: 'quiet' | 'balanced' | 'visible';
		writeOnSave: boolean;
		density: 'comfortable' | 'compact';
		onTheme: (value: 'light' | 'sepia' | 'night') => void;
		onIntensity: (value: 'quiet' | 'balanced' | 'visible') => void;
		onWriteOnSave: (value: boolean) => void;
		onDensity: (value: 'comfortable' | 'compact') => void;
	} = $props();

	const savingOptions: [boolean, string][] = [[true, 'On save'], [false, 'Manual']];
	let viewMenu = $state<HTMLDetailsElement>();

	function dismiss(event: PointerEvent) {
		if (!viewMenu?.open) return;
		if (event.target instanceof Node && viewMenu.contains(event.target)) return;
		viewMenu.open = false;
	}
</script>

<svelte:window onpointerdown={dismiss} />

<details class="view-menu" bind:this={viewMenu}>
	<summary aria-label="Settings" title="Settings">
		<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-2.9 1.2V21a2 2 0 1 1-4 0v-.1A1.7 1.7 0 0 0 7 19.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1A1.7 1.7 0 0 0 3 13.6H3a2 2 0 1 1 0-4h.1A1.7 1.7 0 0 0 4.7 7l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1A1.7 1.7 0 0 0 10 3V3a2 2 0 1 1 4 0v.1A1.7 1.7 0 0 0 16.9 4.7l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0 1.2 2.9H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z" /></svg>
	</summary>
	<div>
		<p class="eyebrow">Theme</p>
		<div class="view-row">{#each [['light', 'Paper'], ['sepia', 'Sepia'], ['night', 'Slate']] as [value, label] (value)}<button aria-pressed={theme === value} onclick={() => onTheme(value as typeof theme)}>{label}</button>{/each}</div>
		<p class="eyebrow">Highlights in the article</p>
		<div class="view-row">{#each [['quiet', 'Quiet'], ['balanced', 'Balanced'], ['visible', 'Visible']] as [value, label] (value)}<button aria-pressed={intensity === value} onclick={() => onIntensity(value as typeof intensity)}>{label}</button>{/each}</div>
		<p class="eyebrow">Saving</p>
		<div class="view-row">{#each savingOptions as [value, label] (label)}<button aria-pressed={writeOnSave === value} onclick={() => onWriteOnSave(value)}>{label}</button>{/each}</div>
		<p class="eyebrow">Note list</p>
		<div class="view-row">{#each [['comfortable', 'Comfortable'], ['compact', 'Compact']] as [value, label] (value)}<button aria-pressed={density === value} onclick={() => onDensity(value as typeof density)}>{label}</button>{/each}</div>
	</div>
</details>
