<script lang="ts">
	/**
	 * One comment on a passage, beside the article it belongs to.
	 *
	 * The quote comes first and is the way back to the words: the reader clicked
	 * dots under a passage, and this shows what passage the comment is about. A
	 * host that cannot scroll to the words shows the quote as plain text.
	 *
	 * Colours come from the host through `--card-*`, because the reader and the
	 * notebook use different palettes. The shape, the icon tools and the keyboard
	 * behaviour are defined here once, so they cannot drift.
	 */
	let {
		quote = '',
		note,
		label = '',
		editing = false,
		busy = false,
		deleteLabel = 'Delete comment',
		editText = $bindable(''),
		onQuote,
		onEdit,
		onDelete,
		onSave,
		onCancel
	}: {
		quote?: string;
		note: string;
		/** A quiet label above the comment, e.g. "Comment". */
		label?: string;
		editing?: boolean;
		busy?: boolean;
		deleteLabel?: string;
		editText?: string;
		/** Absent in hosts that cannot scroll to the passage. */
		onQuote?: () => void;
		onEdit?: () => void;
		onDelete?: () => void;
		onSave?: () => void;
		onCancel?: () => void;
	} = $props();

	function keys(event: KeyboardEvent) {
		if (event.key === 'Enter' && !event.shiftKey) {
			event.preventDefault();
			// A comment is words; an empty one is not a comment and not a save.
			if (!blank && !busy) onSave?.();
		} else if (event.key === 'Escape') {
			event.preventDefault();
			if (!busy) onCancel?.();
		}
	}
	/** Silence is a bare highlight, so there is nothing to save here. */
	const blank = $derived(!editText.trim());
	/** Opening a comment for editing puts the caret where the words are. */
	let field = $state<HTMLTextAreaElement>();
	$effect(() => {
		// preventScroll: a card opening for editing must not pull the reading away
		// from where the writer was.
		if (editing) field?.focus({ preventScroll: true });
	});
</script>

<article class="comment-card" class:editing data-comment-card>
	{#if label}<p class="kind">{label}</p>{/if}
	{#if quote}
		{#if onQuote}
			<button type="button" class="quote" title="Show this passage" onclick={onQuote}>“{quote}”</button>
		{:else}
			<p class="quote">“{quote}”</p>
		{/if}
	{/if}
	{#if editing}
		<textarea bind:this={field} bind:value={editText} readonly={busy} rows="2" aria-label="Edit comment" onkeydown={keys}></textarea>
		<div class="actions">
			<button type="button" class="icon" aria-label="Save comment" title={blank ? 'Write something first' : 'Save comment'} disabled={blank || busy} onclick={() => onSave?.()}><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m5 13 4 4L19 7" /></svg></button>
			<button type="button" class="icon" aria-label="Cancel editing" title="Cancel" disabled={busy} onclick={onCancel}><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" /></svg></button>
		</div>
	{:else}
		<p class="note" tabindex="-1">{note}</p>
		<div class="tools">
			<button type="button" aria-label="Edit comment" title="Edit comment" disabled={busy} onclick={onEdit}><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m15 5 4 4M4 20l5-1L20 8a2.8 2.8 0 0 0-4-4L5 15z" /></svg></button>
			<button type="button" aria-label={deleteLabel} title={deleteLabel} disabled={busy} onclick={onDelete}><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7" /></svg></button>
		</div>
	{/if}
</article>

<style>
	.comment-card {
		position: relative;
		min-width: 0;
		padding: 13px 14px;
		border: 1px solid var(--card-line, #ded7c8);
		border-radius: 10px;
		background: var(--card-bg, #fffdf8);
		transition: border-color 130ms ease, box-shadow 130ms ease;
	}
	.comment-card:hover {
		border-color: var(--card-accent, #c5a85d);
	}
	.kind {
		margin: 0 0 6px;
		color: var(--card-muted, #6f6353);
		font: 10px/1 system-ui, sans-serif;
		letter-spacing: 0.09em;
		text-transform: uppercase;
	}
	.quote {
		display: block;
		box-sizing: border-box;
		width: 100%;
		min-width: 0;
		margin: 0;
		padding: 0 0 0 9px;
		border: 0;
		border-left: 2px solid var(--card-accent, #c5a85d);
		background: none;
		color: var(--card-muted, #6f6353);
		font: italic 12.5px/1.55 'Source Serif 4', Georgia, serif;
		text-align: left;
		text-wrap: pretty;
		overflow-wrap: anywhere;
		cursor: default;
	}
	button.quote {
		cursor: pointer;
	}
	button.quote:hover,
	button.quote:focus-visible {
		color: var(--card-fg, #211e19);
	}
	.note {
		margin: 9px 0 0;
		color: var(--card-fg, #211e19);
		font: 12px/1.7 system-ui, sans-serif;
		text-wrap: pretty;
		white-space: pre-wrap;
	}
	textarea {
		width: 100%;
		margin-top: 8px;
		padding: 7px 9px;
		border: 1px solid var(--card-line, #ded7c8);
		border-radius: 8px;
		background: var(--card-bg, #fffdf8);
		color: var(--card-fg, #211e19);
		font: 12.5px/1.6 system-ui, sans-serif;
		resize: none;
		overflow: hidden;
		box-sizing: border-box;
	}
	.tools,
	.actions {
		position: absolute;
		top: 7px;
		right: 7px;
		display: flex;
		gap: 1px;
	}
	.tools {
		opacity: 0;
		transition: opacity 110ms ease;
	}
	.comment-card:hover .tools,
	.comment-card:focus-within .tools {
		opacity: 1;
	}
	.tools button,
	.actions button {
		display: grid;
		place-items: center;
		width: 24px;
		height: 24px;
		padding: 0;
		border: 0;
		border-radius: 6px;
		background: transparent;
		color: var(--card-muted, #6f6353);
		cursor: pointer;
	}
	.tools button:hover,
	.actions button:hover,
	.tools button:focus-visible,
	.actions button:focus-visible {
		background: var(--card-soft, #211e1914);
		color: var(--card-fg, #211e19);
	}
	.tools svg,
	.actions svg {
		width: 13px;
		height: 13px;
		fill: none;
		stroke: currentColor;
		stroke-width: 1.7;
		stroke-linecap: round;
		stroke-linejoin: round;
	}
	/* Touch has no hover: keep tools visible and outside the text's space. */
	@media (hover: none), (pointer: coarse) {
		.tools, .actions { position: static; opacity: 1; justify-content: flex-end; margin-top: 8px; }
		.tools button, .actions button { width: 44px; height: 44px; }
	}
	@media (prefers-reduced-motion: reduce) {
		.comment-card,
		.tools {
			transition: none;
		}
	}
</style>
