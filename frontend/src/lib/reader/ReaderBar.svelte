<script lang="ts">
	/**
	 * The reader's only chrome (docs/reader.md (Orientation and chrome)).
	 *
	 * Left answers *where am I* (paper name, page strip); right answers *how am
	 * I viewing this* (modes │ scale │ settings). The gallery is the outermost
	 * rung of the scale ladder, never a control inside the page list.
	 */
	import type { ReaderMode } from './settings';

	interface Props {
		paperName: string;
		mode: ReaderMode;
		rangeLabel: string;
		pageKeys: string[];
		activeKeys: string[];
		scaleLabel: string;
		canZoomOut: boolean;
		canZoomIn: boolean;
		galleryOpen: boolean;
		settingsOpen: boolean;
		/** The page to return to after following a continuation, when one exists. */
		returnLabel?: string | null;
		onMode: (mode: ReaderMode) => void;
		onJump: (key: string) => void;
		onGallery: () => void;
		onZoom: (direction: -1 | 1) => void;
		onSettings: () => void;
		/** Present when the reader has a notebook to open. Absent, no link is shown. */
		notebookHref?: string | null;
		onNotebook?: () => void;
		onReturn?: () => void;
	}

	let {
		paperName,
		mode,
		rangeLabel,
		pageKeys,
		activeKeys,
		scaleLabel,
		canZoomOut,
		canZoomIn,
		galleryOpen,
		settingsOpen,
		returnLabel = null,
		onMode,
		onJump,
		onGallery,
		onZoom,
		onSettings,
		notebookHref = null,
		onNotebook,
		onReturn
	}: Props = $props();

	let strip = $state<HTMLDivElement | null>(null);

	// Centre the active page(s) when they change. A manual scroll of the strip
	// never changes `activeKeys`, so a browsing reader is not yanked back.
	$effect(() => {
		const keys = activeKeys.join(',');
		if (!strip || keys === '') return;
		const active = strip.querySelector<HTMLElement>('[aria-current="page"]');
		if (!active) return;
		const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
		active.scrollIntoView({ block: 'nearest', inline: 'center', behavior: reduce ? 'instant' : 'smooth' });
	});

	const modes: { value: ReaderMode; label: string }[] = [
		{ value: 'newspaper', label: 'Newspaper' },
		{ value: 'magazine', label: 'Magazine' },
		{ value: 'single', label: 'Single page' }
	];
</script>

{#snippet modeIcon(value: ReaderMode)}
	{#if value === 'newspaper'}
		<svg viewBox="0 0 20 20" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.4">
			<rect x="2.2" y="4" width="7.4" height="12" rx="1.1" />
			<rect x="10.4" y="2.6" width="7.4" height="13.4" rx="1.1" />
			<path d="M4.4 7h3M4.4 9.6h3M4.4 12.2h3M12.6 5.6h3M12.6 8.2h3M12.6 10.8h3" />
		</svg>
	{:else if value === 'magazine'}
		<svg viewBox="0 0 20 20" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.4">
			<path d="M10 4.2c-1.8-1.2-4-1.7-6.6-1.5v12.4c2.6-.2 4.8.3 6.6 1.5 1.8-1.2 4-1.7 6.6-1.5V2.7C14 2.5 11.8 3 10 4.2Z" />
			<path d="M10 4.2v12.4" />
		</svg>
	{:else}
		<svg viewBox="0 0 20 20" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.4">
			<rect x="4.2" y="2.6" width="11.6" height="14.8" rx="1.2" />
			<path d="M7 6.2h6M7 9h6M7 11.8h3.6" />
		</svg>
	{/if}
{/snippet}

{#snippet galleryIcon()}
	<svg viewBox="0 0 20 20" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.4">
		<rect x="2.6" y="2.6" width="6" height="6" rx="1" />
		<rect x="11.4" y="2.6" width="6" height="6" rx="1" />
		<rect x="2.6" y="11.4" width="6" height="6" rx="1" />
		<rect x="11.4" y="11.4" width="6" height="6" rx="1" />
	</svg>
{/snippet}

{#snippet notebookIcon()}
	<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.5">
		<path d="M5 4h11a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3z" />
		<path d="M8 4v16" />
		<path d="M11.5 8.5h4" />
	</svg>
{/snippet}

{#snippet gearIcon()}
	<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.5">
		<circle cx="12" cy="12" r="3.1" />
		<path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1Z" />
	</svg>
{/snippet}

<header class="reader-bar" aria-label="Reader controls">
	<a class="brand" href="/home" title="The Daily Tea home">{paperName}</a>

	{#if returnLabel}
		<button
			type="button"
			class="return"
			aria-label="Return to {returnLabel}"
			title="Return to {returnLabel}"
			onclick={onReturn}
		>
			<svg viewBox="0 0 16 16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.5">
				<path d="M6.5 3.5 2.8 7.2l3.7 3.7M3.2 7.2h6.1a3.4 3.4 0 0 1 0 6.8H6.1" />
			</svg>
			<span class="return-long">Return to {returnLabel}</span>
			<span class="return-short">{returnLabel}</span>
		</button>
	{/if}

	<div class="tools">
		<span class="range" aria-live="polite">{rangeLabel}</span>

		<div class="segmented" role="group" aria-label="Reading mode">
			{#each modes as option (option.value)}
				<button
					type="button"
					class="mode"
					aria-pressed={mode === option.value}
					aria-label={option.label}
					title={option.label}
					onclick={() => onMode(option.value)}
				>
					{@render modeIcon(option.value)}
				</button>
			{/each}
		</div>

		<span class="hair" aria-hidden="true"></span>

		<div class="segmented scale" role="group" aria-label="Reading scale">
			<button
				type="button"
				class="icon"
				aria-pressed={galleryOpen}
				aria-label={galleryOpen ? (mode === 'magazine' ? 'Return to the pages' : 'Return to the page') : mode === 'magazine' ? 'Open the cover' : 'See all pages'}
				title={galleryOpen ? (mode === 'magazine' ? 'Return to the pages' : 'Return to the page') : mode === 'magazine' ? 'Open the cover' : 'See all pages'}
				onclick={onGallery}
			>
				{@render galleryIcon()}
			</button>
			<button
				type="button"
				class="icon"
				aria-label="Zoom out"
				title="Zoom out to fitted paper"
				disabled={!canZoomOut}
				onclick={() => onZoom(-1)}
			>
				−
			</button>
			<output class="readout" aria-label="Current reading scale">{scaleLabel}</output>
			<button
				type="button"
				class="icon"
				aria-label="Zoom in"
				title="Zoom in"
				disabled={!canZoomIn}
				onclick={() => onZoom(1)}
			>
				+
			</button>
		</div>

		<span class="hair" aria-hidden="true"></span>

		{#if notebookHref}
			<a class="notebook" href={notebookHref} data-sveltekit-preload-code="eager" onclick={onNotebook} aria-label="Open the notebook" title="Open the notebook">
				{@render notebookIcon()}
				<span>Notebook</span>
			</a>
		{/if}

		<button
			type="button"
			class="icon settings"
			aria-label="Reader settings"
			title="Reader settings"
			aria-expanded={settingsOpen}
			onclick={onSettings}
		>
			{@render gearIcon()}
		</button>
	</div>

	<div class="strip" bind:this={strip} aria-label="Edition pages" role="group">
		{#each pageKeys as key (key)}
			<button
				type="button"
				class="tab"
				aria-current={activeKeys.includes(key) ? 'page' : undefined}
				aria-label={activeKeys.includes(key) ? `${key}, current page` : key}
				onclick={() => onJump(key)}
			>
				{key}
			</button>
		{/each}
	</div>
</header>

<style>
	.reader-bar {
		--bar-ink: #f4ecd9;
		--bar-muted: rgb(244 236 217 / 0.55);
		--bar-line: rgb(255 255 255 / 0.1);
		display: flex;
		align-items: center;
		gap: 10px;
		min-height: 58px;
		padding: 0 14px;
		color: var(--bar-ink);
		font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
		-webkit-font-smoothing: antialiased;
		background:
			linear-gradient(to bottom, rgb(34 30 25 / 0.94), rgb(28 25 21 / 0.9));
		border-bottom: 1px solid var(--bar-line);
		box-shadow:
			0 1px 0 rgb(0 0 0 / 0.35),
			0 10px 30px -18px rgb(0 0 0 / 0.7);
		backdrop-filter: blur(20px) saturate(1.35);
		-webkit-backdrop-filter: blur(20px) saturate(1.35);
	}
	.brand {
		order: 1;
		color: var(--bar-ink);
		text-decoration: none;
		font-size: 11px;
		font-weight: 700;
		letter-spacing: 0.19em;
		text-transform: uppercase;
		white-space: nowrap;
		padding: 5px 2px;
		border-radius: 5px;
	}
	.brand:hover {
		color: #fff8e9;
	}
	.strip {
		order: 3;
		display: flex;
		align-items: center;
		gap: 4px;
		flex: 1 1 280px;
		min-width: 0;
		overflow-x: auto;
		scrollbar-width: none;
		padding: 6px 2px;
		scroll-behavior: smooth;
	}
	.strip::-webkit-scrollbar {
		display: none;
	}
	.tab {
		flex: none;
		height: 26px;
		padding: 0 9px;
		border-radius: 7px;
		border: 1px solid rgb(244 236 217 / 0.14);
		background: transparent;
		color: rgb(244 236 217 / 0.64);
		font: 600 10.5px/1 system-ui, -apple-system, sans-serif;
		letter-spacing: 0.08em;
		text-transform: uppercase;
		cursor: pointer;
		transition:
			background 140ms ease,
			color 140ms ease,
			border-color 140ms ease,
			transform 140ms ease;
	}
	.tab:hover {
		color: #fff8e9;
		background: rgb(244 236 217 / 0.1);
		border-color: rgb(244 236 217 / 0.28);
	}
	.tab:active {
		transform: scale(0.96);
	}
	.tab[aria-current='page'] {
		background: #efe4cf;
		border-color: transparent;
		color: #241f18;
		box-shadow:
			0 1px 2px rgb(0 0 0 / 0.35),
			inset 0 1px 0 rgb(255 255 255 / 0.6);
	}
	.tools {
		order: 4;
		display: flex;
		align-items: center;
		gap: 8px;
		margin-left: auto;
	}
	.range {
		max-width: 92px;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
		color: var(--bar-muted);
		font-size: 11px;
		font-variant-numeric: tabular-nums;
	}
	.segmented {
		display: flex;
		align-items: center;
		gap: 1px;
		padding: 2px;
		border-radius: 9px;
		border: 1px solid rgb(255 255 255 / 0.08);
		background: rgb(0 0 0 / 0.24);
		box-shadow: inset 0 1px 1px rgb(0 0 0 / 0.28);
	}
	.mode,
	.icon {
		display: grid;
		place-items: center;
		width: 30px;
		height: 27px;
		padding: 0;
		border: 0;
		border-radius: 7px;
		background: transparent;
		color: rgb(244 236 217 / 0.62);
		cursor: pointer;
		transition:
			background 140ms ease,
			color 140ms ease,
			box-shadow 140ms ease,
			transform 140ms ease;
	}
	.mode svg,
	.icon svg {
		width: 17px;
		height: 17px;
	}
	.mode:hover,
	.icon:hover {
		color: #fff8e9;
		background: rgb(244 236 217 / 0.11);
	}
	.mode:active,
	.icon:active {
		transform: scale(0.94);
	}
	.mode[aria-pressed='true'],
	.icon[aria-pressed='true'] {
		background: #efe4cf;
		color: #241f18;
		box-shadow:
			0 1px 2px rgb(0 0 0 / 0.36),
			inset 0 1px 0 rgb(255 255 255 / 0.7);
	}
	.icon:disabled {
		opacity: 0.3;
		cursor: default;
		transform: none;
		background: transparent;
	}
	.scale .icon {
		width: 26px;
		font: 500 16px/1 system-ui, -apple-system, sans-serif;
	}
	.scale .readout {
		min-width: 44px;
		padding: 0 3px;
		text-align: center;
		color: rgb(244 236 217 / 0.72);
		font: 500 10.5px/1 system-ui, -apple-system, sans-serif;
		font-variant-numeric: tabular-nums;
	}
	.hair {
		width: 1px;
		height: 20px;
		background: rgb(255 255 255 / 0.1);
		margin: 0 1px;
	}
	.settings {
		width: 34px;
		height: 32px;
		border-radius: 8px;
	}

	.notebook {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		height: 27px;
		padding: 0 9px 0 7px;
		border-radius: 7px;
		color: rgb(244 236 217 / 0.72);
		font-family: var(--bar-label, system-ui, sans-serif);
		font-size: 10px;
		font-weight: 500;
		line-height: 1;
		letter-spacing: 0.08em;
		text-transform: uppercase;
		text-decoration: none;
		white-space: nowrap;
		transition: color 120ms ease, background 120ms ease;
	}

	.notebook:hover,
	.notebook:focus-visible {
		color: var(--bar-ink, #f4ecd9);
		background: rgb(255 255 255 / 0.07);
	}

	.notebook svg {
		width: 17px;
		height: 17px;
	}

	.return {
		order: 2;
		display: inline-flex;
		align-items: center;
		gap: 5px;
		height: 28px;
		padding: 0 10px;
		border-radius: 8px;
		border: 1px solid rgb(241 204 132 / 0.35);
		background: rgb(241 204 132 / 0.12);
		color: #f5d990;
		font: 600 11px/1 system-ui, -apple-system, sans-serif;
		white-space: nowrap;
		cursor: pointer;
	}
	.return svg {
		width: 13px;
		height: 13px;
	}
	.return-short {
		display: none;
	}
	.return:hover {
		background: rgb(241 204 132 / 0.2);
	}
	.reader-bar :focus-visible {
		outline: 2px solid #e3b978;
		outline-offset: 2px;
	}
	@media (max-width: 1050px) {
		.reader-bar {
			flex-wrap: wrap;
			gap: 4px 8px;
			padding: 6px 10px 0;
			min-height: 0;
		}
		.strip {
			order: 5;
			flex-basis: 100%;
			padding: 5px 0 6px;
			border-top: 1px solid rgb(255 255 255 / 0.07);
		}
		.range {
			display: none;
		}
		.tools {
			gap: 6px;
		}
		.mode,
		.icon {
			width: 34px;
			height: 30px;
		}
	}
	@media (max-width: 760px) {
		.return-long {
			display: none;
		}
		.return-short {
			display: inline;
		}
	}
	@media (max-width: 600px) {
		.reader-bar {
			gap: 0 6px;
			padding: 0 8px;
			align-content: center;
		}
		.brand {
			order: 1;
			display: inline-flex;
			align-items: center;
			min-height: 44px;
			font-size: 9px;
			letter-spacing: 0.1em;
		}
		.return {
			order: 2;
			height: 44px;
		}
		.hair {
			display: none;
		}
		.tools {
			display: contents;
		}
		.tools > .segmented:not(.scale) {
			order: 3;
		}
		.tools > .notebook {
			order: 4;
		}
		.tools > .settings {
			order: 5;
		}
		.tools > .scale {
			order: 6;
		}
		.strip {
			order: 7;
			flex: 1 1 120px;
			padding: 0;
		}
		.range {
			display: none;
		}
		.scale .readout {
			min-width: 36px;
		}
		.mode,
		.icon {
			width: 44px;
			height: 44px;
		}
		.mode svg,
		.icon svg {
			width: 17px;
			height: 17px;
		}
		.scale .icon {
			width: 44px;
		}
		.settings {
			width: 44px;
			height: 44px;
		}
		.notebook {
			justify-content: center;
			min-width: 44px;
			height: 44px;
			padding: 0 8px;
		}
		.notebook span {
			display: none;
		}
		.tab {
			min-width: 44px;
			height: 44px;
			padding: 0 12px;
		}
	}
	@media (pointer: coarse) {
		.mode,
		.icon {
			width: 44px;
			height: 44px;
		}
		.scale .icon {
			width: 44px;
		}
		.settings {
			width: 44px;
			height: 44px;
		}
		.notebook {
			min-width: 44px;
			height: 44px;
		}
		.tab {
			min-width: 44px;
			height: 44px;
		}
		.return {
			height: 44px;
		}
	}
	@media (prefers-reduced-motion: reduce) {
		.tab,
		.mode,
		.icon,
		.strip {
			transition: none;
			scroll-behavior: auto;
		}
	}
</style>
