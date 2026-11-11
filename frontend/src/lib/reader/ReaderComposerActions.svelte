<script lang="ts">
	/**
	 * The Cancel / Save row under a comment, in the one place its three callers
	 * can share it: the notes panel's draft, the notes panel's editor, and the
	 * composer that sits beside or under the article.
	 *
	 * It owns the row's styling because the split made the duplication visible:
	 * the same two buttons were written four times, and the rules that drew them
	 * lived in one component while the buttons lived in three.
	 */
	interface Props {
		/** The gutter's smaller row; the notes panel keeps the full height. */
		compact?: boolean;
		saveLabel?: string;
		/** True when the row is inside a form, so Save submits it. */
		submit?: boolean;
		onCancel: () => void;
		onSave: () => void;
	}

	let { compact = false, saveLabel = 'Save comment', submit = false, onCancel, onSave }: Props = $props();
</script>

<div class="note-actions" class:compact>
	<button type="button" class="quiet" onclick={onCancel}>Cancel</button>
	{#if submit}
		<button type="submit" class="solid">{saveLabel}</button>
	{:else}
		<button type="button" class="solid" onclick={onSave}>{saveLabel}</button>
	{/if}
</div>

<style>
	.note-actions {
		display: flex;
		justify-content: flex-end;
		gap: 6px;
	}
	.note-actions button {
		height: 27px;
		padding: 0 9px;
		border-radius: 7px;
		font: 500 11px/1 system-ui, -apple-system, sans-serif;
		cursor: pointer;
	}
	.note-actions .quiet {
		border: 1px solid var(--r-line);
		background: transparent;
		color: var(--r-fg);
	}
	.note-actions .quiet:hover {
		background: var(--r-soft);
	}
	.note-actions .solid {
		border: 1px solid transparent;
		background: var(--r-fg);
		color: var(--r-bg);
	}
	/* Small, quiet controls: the words are the content, not the buttons. */
	.note-actions.compact {
		margin-top: 11px;
	}
	.note-actions.compact button {
		height: 25px;
		padding-inline: 9px;
		font-size: 11px;
	}
</style>
