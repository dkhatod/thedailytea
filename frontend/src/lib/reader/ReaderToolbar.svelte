<script lang="ts">
	/**
	 * The reader's bar: what you are reading, the way back, and the three doors
	 * out of the page — the notebook, the comments panel and the reading
	 * appearance.
	 *
	 * It is chrome and nothing else. It holds no state of its own, reads no
	 * store, and knows nothing about the article: every value it prints arrives
	 * as a prop and every press leaves as a callback.
	 */
	import type { Snippet } from 'svelte';

	interface Props {
		/** The story's own headline, so a long article still says what it is. */
		title: string | null;
		backLabel: string;
		/** A study host names its own way back; production keeps "Return to …". */
		annotationStudy?: boolean;
		/** When present, the bar offers the notebook. */
		notebookHref?: string | null;
		/** Prevent an unhydrated study navigation control from accepting lost clicks. */
		navigationReady?: boolean;
		notesOpen: boolean;
		markCount: number;
		appearanceOpen: boolean;
		/** Anchored comments replace the notes panel, so the toggle goes away. */
		anchoredPresentation: boolean;
		/** Host actions that sit between the title and the bar's own buttons. */
		headerTools?: Snippet<[close: () => void]>;
		/** The back control, so the reader can take focus when it opens. */
		backButton?: HTMLButtonElement | null;
		appearanceButton?: HTMLButtonElement | null;
		onBack: () => void;
		onNotebook?: () => void;
		onToggleNotes: () => void;
		onToggleAppearance: () => void;
	}

	let {
		title,
		backLabel,
		annotationStudy = false,
		notebookHref = null,
		navigationReady = true,
		notesOpen,
		markCount,
		appearanceOpen,
		anchoredPresentation,
		headerTools,
		backButton = $bindable(null),
		appearanceButton = $bindable(null),
		onBack,
		onNotebook,
		onToggleNotes,
		onToggleAppearance
	}: Props = $props();

	/** A comment has words to point at; a bare highlight does not. */
	const notebookNavigation = $derived(
		annotationStudy && (backLabel === 'Notebook' || backLabel === 'Back to notebook')
	);
</script>

<header class="article-bar">
	{#if !notebookNavigation}
		<button type="button" class="back" disabled={!navigationReady} bind:this={backButton} onclick={onBack} aria-label={annotationStudy ? backLabel : backLabel === 'Paper' ? 'Return to the paper' : `Return to ${backLabel.toLowerCase()}`}>
			<svg viewBox="0 0 18 18" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.5">
				<path d="M10.8 3.6 5.4 9l5.4 5.4M5.9 9H16" />
			</svg>
			<span>{backLabel}</span>
		</button>
	{/if}
	<span class="bar-title">{title ?? 'Full article'}</span>
	<span class="bar-space"></span>
	{@render headerTools?.(onBack)}
	{#if notebookHref}
		<a class="bar-button notebook-link" href={notebookHref} data-sveltekit-preload-code="eager" onclick={onNotebook} title="Open the notebook">Notebook</a>
	{/if}
	{#if notebookNavigation}
		<button type="button" class="bar-button notebook-toggle" disabled={!navigationReady} bind:this={backButton} onclick={onBack} aria-label={backLabel} title={backLabel}>
			<svg width="16" height="16" viewBox="0 0 18 18" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.5">
				<path d="M4 2.5h10v13H4zM6.5 2.5v13M2 5h4M2 9h4M2 13h4" />
			</svg>
		</button>
	{/if}
	<button
		type="button"
		class="bar-button notes-toggle"
		class:hidden={anchoredPresentation}
		aria-expanded={notesOpen}
		aria-controls="article-notes"
		onclick={onToggleNotes}
	>
		Comments
		<span class="count" aria-label="{markCount} marks">{markCount}</span>
	</button>
	<button
		type="button"
		class="bar-button icon-only"
		aria-expanded={appearanceOpen}
		aria-label="Reading appearance"
		title="Reading appearance"
		bind:this={appearanceButton}
		onclick={onToggleAppearance}
	>
		<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.5">
			<circle cx="12" cy="12" r="3.1" />
			<path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33h.09a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51h.09a1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v.09a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1Z" />
		</svg>
	</button>
</header>

<style>
	/* A word, not a glyph: the reading bar already carries four small icons, and a
	   fifth would be one more thing to hunt for. */
	.notebook-link {
		display: inline-flex;
		align-items: center;
		height: 28px;
		padding: 0 12px;
		border: 1px solid rgb(255 255 255 / 0.16);
		border-radius: 999px;
		color: inherit;
		font: 500 11px/1 system-ui, sans-serif;
		letter-spacing: 0.06em;
		text-transform: uppercase;
		text-decoration: none;
		white-space: nowrap;
	}

	.notebook-link:hover,
	.notebook-link:focus-visible {
		background: rgb(255 255 255 / 0.1);
	}

	.article-bar {
		position: sticky;
		top: 0;
		z-index: 6;
		display: flex;
		align-items: center;
		gap: 10px;
		min-height: 56px;
		padding: 0 max(14px, calc((100vw - 1120px) / 2));
		background: var(--r-bar);
		border-bottom: 1px solid var(--r-line);
		backdrop-filter: blur(20px) saturate(1.25);
		-webkit-backdrop-filter: blur(20px) saturate(1.25);
		font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
	}
	.back,
	.bar-button {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		height: 32px;
		padding: 0 11px;
		border: 1px solid var(--r-line);
		border-radius: 8px;
		background: transparent;
		color: var(--r-fg);
		font: 500 12px/1 system-ui, -apple-system, sans-serif;
		cursor: pointer;
		white-space: nowrap;
	}
	.back:hover,
	.bar-button:hover,
	.bar-button[aria-expanded='true'] {
		background: var(--r-soft);
	}
	.back svg {
		width: 16px;
		height: 16px;
	}
	.bar-title {
		min-width: 0;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
		color: var(--r-muted);
		font: 500 12px/1 system-ui, -apple-system, sans-serif;
	}
	.bar-space {
		flex: 1;
	}
	.count {
		display: inline-grid;
		place-items: center;
		min-width: 17px;
		height: 17px;
		padding: 0 4px;
		border-radius: 99px;
		background: var(--r-soft);
		color: var(--r-muted);
		font-size: 10px;
		font-variant-numeric: tabular-nums;
	}
	.icon-only {
		width: 32px;
		padding: 0;
		justify-content: center;
	}
	.icon-only svg {
		width: 16px;
		height: 16px;
	}
	.bar-button.hidden { display: none; }

	@media (max-width: 640px) {
		.article-bar {
			min-height: 52px;
			padding: 0 10px;
			gap: 6px;
		}
		.bar-title {
			display: none;
		}
		.back,
		.bar-button {
			padding: 0 9px;
		}
	}
	@media (max-width: 600px), (pointer: coarse) {
		.back,
		.bar-button {
			min-width: 44px;
			height: 44px;
		}
		.notebook-link {
			height: 44px;
		}
		.icon-only {
			width: 44px;
		}
	}
</style>
