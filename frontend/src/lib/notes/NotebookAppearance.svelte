<script lang="ts">
	import { accentColor, accountAppearance, defaultView, type AccountAppearance } from './preferences';
	import type { NotebookPreferences } from './preferencesStore.svelte';

	let { preferences, legacy = null }: { preferences: NotebookPreferences; legacy?: AccountAppearance | null } = $props();
	const view = $derived(preferences.appearance);

	/** The paper each theme paints, so the choice is a colour and not a word. */
	const themeColours = { light: '#f4f4f1', sepia: '#f8efdb', night: '#1c1a17' } as const;
	/** "Theme" keeps the study's own accent, so it shows that accent. */
	const accentSwatch = (accent: AccountAppearance['accent']): string =>
		accent === 'default' ? 'var(--n-accent)' : accentColor({ ...defaultView(), ...view, accent }) ?? 'var(--n-accent)';
</script>

<div class="appearance-panel">
	<header><strong>Appearance</strong><span>Account defaults</span></header>
	<p class="preference-status" role="status" data-preference-status={preferences.status}>
		{#if preferences.status === 'saved'}Saved to your account
		{:else if preferences.status === 'ready'}Changes save to your account
		{:else if preferences.status === 'saving'}Saving appearance…
		{:else if preferences.status === 'loading'}Loading appearance…
		{:else if preferences.status === 'load-error'}Appearance could not load. Your saved choices are unchanged.
		{:else}Appearance not saved. Your choices are still here.
		{/if}
		{#if preferences.status === 'load-error' || preferences.status === 'save-error'}
			<button onclick={() => preferences.retry()}>Retry appearance</button>
		{/if}
	</p>
	{#if legacy && !preferences.hasSaved && preferences.userId}
		<div class="legacy-import">
			<p>Earlier appearance is available on this browser. Use it for this account?</p>
			<button disabled={!preferences.ready || preferences.status === 'saving'} onclick={() => legacy && preferences.importLegacy(legacy)}>Use previous appearance</button>
		</div>
	{/if}
	<fieldset class="appearance-controls" disabled={!preferences.ready}>
		<legend class="sr-only">Account appearance</legend>
		<fieldset>
			<legend>Theme</legend>
			<div class="swatch-row" role="group" aria-label="Theme">
				{#each [['light', 'Paper'], ['sepia', 'Sepia'], ['night', 'Slate']] as [value, label] (value)}
					<button
						class="swatch paper-{value}"
						aria-pressed={view.theme === value}
						aria-label={label}
						title={label}
						onclick={() => preferences.edit({ theme: value as AccountAppearance['theme'] })}
					><span aria-hidden="true" style:background={themeColours[value as AccountAppearance['theme']]}></span></button>
				{/each}
			</div>
		</fieldset>
		<fieldset>
			<legend>Accent</legend>
			<div class="swatch-row" role="group" aria-label="Accent">
				{#each [['default', 'Theme'], ['blue', 'Blue'], ['sage', 'Sage'], ['plum', 'Plum']] as [value, label] (value)}
					<button
						class="swatch"
						aria-pressed={view.accent === value}
						aria-label={label}
						title={label}
						onclick={() => preferences.edit({ accent: value as AccountAppearance['accent'] })}
					><span aria-hidden="true" style:background={accentSwatch(value as AccountAppearance['accent'])}></span></button>
				{/each}
			</div>
		</fieldset>
		<fieldset>
			<legend>Writing font</legend>
			<div class="view-row">
				{#each [['serif', 'Serif'], ['sans', 'Sans'], ['mono', 'Mono']] as [value, label] (value)}
					<button aria-pressed={view.font === value} onclick={() => preferences.edit({ font: value as AccountAppearance['font'] })}>{label}</button>
				{/each}
			</div>
		</fieldset>
		<label class="size-row">
			<span>Text size</span>
			<select aria-label="Text size" value={view.size} onchange={(event) => preferences.edit({ size: Number(event.currentTarget.value) })}>
				{#each [15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25] as size (size)}
					<option value={size}>{size} px</option>
				{/each}
			</select>
		</label>
		<fieldset>
			<legend>Page width</legend>
			<div class="view-row">
				<button aria-pressed={view.width === 'focused'} onclick={() => preferences.edit({ width: 'focused' })}>Focused</button>
				<button aria-pressed={view.width === 'full'} onclick={() => preferences.edit({ width: 'full' })}>Full width</button>
			</div>
		</fieldset>
		<fieldset>
			<legend>Note list</legend>
			<div class="view-row">
				<button aria-pressed={view.density === 'comfortable'} onclick={() => preferences.edit({ density: 'comfortable' })}>Comfortable</button>
				<button aria-pressed={view.density === 'compact'} onclick={() => preferences.edit({ density: 'compact' })}>Compact</button>
			</div>
		</fieldset>
	</fieldset>
	<footer>
		<button disabled={!preferences.ready} onclick={() => preferences.edit(accountAppearance(defaultView()))}>Reset appearance</button>
		<p>Pane layout stays on this device.</p>
	</footer>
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
	header { display: flex; justify-content: space-between; align-items: baseline; gap: 12px; padding-bottom: 10px; }
	header strong { font-size: 13px; font-weight: 600; }
	header span { font-size: 10px; color: var(--n-muted); }
	.preference-status, .legacy-import, footer p { margin: 0 0 14px; color: var(--n-muted); font-size: 11px; line-height: 1.5; }
	.preference-status button { display: block; margin-top: 6px; }
	.legacy-import { padding: 10px; border: 1px solid var(--n-line); border-radius: 7px; }
	.legacy-import p { margin: 0 0 8px; }
	.preference-status button, .legacy-import button { padding: 5px 8px; background: var(--n-bg); color: var(--n-fg); border: 1px solid var(--n-line); border-radius: 7px; font-size: 11px; }
	fieldset { min-width: 0; margin: 0 0 14px; padding: 0; border: 0; }
	.appearance-controls { margin: 0; }
	.appearance-controls:disabled { opacity: 0.5; }
	legend, .size-row { font-size: 12px; color: var(--n-muted); }
	legend { margin-bottom: 7px; }
	.view-row button { min-height: 34px; font-size: 12px; border-radius: 7px; }
	/* Colour, not a word: a swatch shows the paper or accent it will apply. */
	.swatch-row { display: flex; gap: 7px; }
	.swatch {
		display: grid;
		place-items: center;
		width: 34px;
		height: 34px;
		padding: 0;
		border: 1px solid var(--n-line);
		border-radius: 9px;
		background: var(--n-bg);
		cursor: pointer;
		transition: border-color 120ms ease, box-shadow 120ms ease;
	}
	.swatch > span { width: 18px; height: 18px; border-radius: 50%; box-shadow: inset 0 0 0 1px rgb(0 0 0 / 0.14); }
	.swatch:hover { border-color: var(--n-muted); }
	.swatch[aria-pressed='true'] { border-color: var(--n-accent); box-shadow: 0 0 0 2px color-mix(in srgb, var(--n-accent) 22%, transparent); }
	.swatch:focus-visible { outline: 2px solid var(--n-accent); outline-offset: 2px; }
	@media (hover: none), (pointer: coarse) { .swatch { width: 44px; height: 44px; } }
	@media (prefers-reduced-motion: reduce) { .swatch { transition: none; } }
	.size-row { display: flex; align-items: center; justify-content: space-between; gap: 16px; margin-bottom: 16px; }
	select { min-height: 32px; padding: 4px 8px; border: 1px solid var(--n-line); border-radius: 7px; background: var(--n-bg); color: var(--n-fg); font-size: 12px; }
	footer { border-top: 1px solid var(--n-line); padding-top: 10px; }
	footer button { border: 0; background: transparent; padding: 6px 0; color: var(--n-muted); font-size: 11px; }
	footer button:hover { color: var(--n-fg); }
	footer p { margin: 4px 0 0; }
</style>
