<script lang="ts">
	/**
	 * The notes panel: every mark this reader has left on the article, with the
	 * passage quoted, the note beside it, and the buttons that edit or remove it.
	 *
	 * It is a list, a composer and an undo slot. The reader owns the marks, the
	 * drafts and what a press means; the panel draws them and reports presses, so
	 * the same draft reads the same here and in the gutter beside the text.
	 */
	import type { Snippet } from 'svelte';
	import type { Mark } from './marks';
	import ReaderComposerActions from './ReaderComposerActions.svelte';

	interface Props {
		marks: Mark[];
		annotationStudy?: boolean;
		/** The mark whose comment is open in the panel's own editor. */
		editingId: string | null;
		/** The text that editor holds; the reader saves it. */
		editText?: string;
		/** The mark the reader is being shown, when a card was pressed elsewhere. */
		activeComment: string | null;
		/** The passage a note is being written about, before it is saved. */
		pendingNote: { quote: string } | null;
		/** The draft; the gutter composer writes the same one. */
		noteText?: string;
		/** The panel's own field, so the reader can put the caret in it. */
		field?: HTMLTextAreaElement | null;
		/** The undo notices, which the reader also floats over the anchored view. */
		undo: Snippet;
		onClose: () => void;
		onSaveDraft: () => void;
		onCancelDraft: () => void;
		onQuote: (id: string) => void;
		onEdit: (mark: Mark) => void;
		onRemove: (mark: Mark) => void;
		onSaveEdit: (id: string) => void;
		onCancelEdit: () => void;
	}

	let {
		marks,
		annotationStudy = false,
		editingId,
		editText = $bindable(''),
		activeComment,
		pendingNote,
		noteText = $bindable(''),
		field = $bindable(null),
		undo,
		onClose,
		onSaveDraft,
		onCancelDraft,
		onQuote,
		onEdit,
		onRemove,
		onSaveEdit,
		onCancelEdit
	}: Props = $props();
</script>

		<aside class="notes" id="article-notes" aria-label="Highlights and comments">
			<div class="notes-head">
				<div>
					<p class="notes-kicker">Your reading</p>
					<h2>Comments and highlights <span>{marks.length}</span></h2>
				</div>
				<button type="button" class="close-notes" aria-label="Close comments" onclick={onClose}>×</button>
			</div>

			{#if pendingNote}
				<form
					class="note-form"
					onsubmit={(event) => {
						event.preventDefault();
						void onSaveDraft();
					}}
				>
					<blockquote>{pendingNote.quote}</blockquote>
					<label for="new-note">Add comment</label>
					<textarea
						id="new-note"
						bind:this={field}
						bind:value={noteText}
						placeholder="What would you like to remember?"
						rows="3"
					></textarea>
					<ReaderComposerActions submit onCancel={onCancelDraft} onSave={onSaveDraft} />
				</form>
			{/if}

			{#if marks.length === 0 && !pendingNote}
				<div class="empty">
					<p class="empty-title">Nothing marked yet</p>
					<p>Select a passage to highlight it or add a comment. Only you can see your marks.</p>
				</div>
			{/if}

			{#each marks as mark (mark.id)}
				<article class="note" class:active-comment={activeComment === mark.id} data-comment-id={mark.id}>
					<div class="note-head">
						<button type="button" class="quote" onclick={() => onQuote(mark.id)}>
							{mark.quote}
						</button>
						{#if editingId !== mark.id}
							<div class="note-tools">
								<button type="button" class="quiet" class:icon-control={annotationStudy} aria-label={annotationStudy ? (mark.note ? 'Edit comment' : 'Add comment') : undefined} title={annotationStudy ? (mark.note ? 'Edit comment' : 'Add comment') : undefined} onclick={() => onEdit(mark)}>
									{#if annotationStudy}<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m15 5 4 4M4 20l5-1L20 8a2.8 2.8 0 0 0-4-4L5 15z" /></svg>{:else}{mark.note ? 'Edit note' : 'Add note'}{/if}
								</button>
								<button type="button" class="danger" class:icon-control={annotationStudy} aria-label={annotationStudy ? (mark.note ? 'Delete comment' : 'Delete highlight') : undefined} title={annotationStudy ? (mark.note ? 'Delete comment' : 'Delete highlight') : undefined} onclick={() => onRemove(mark)}>{#if annotationStudy}<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7" /></svg>{:else}Remove{/if}</button>
							</div>
						{/if}
					</div>
					{#if mark.note && editingId !== mark.id}
						<p class="note-text">{mark.note}</p>
					{/if}
					{#if editingId === mark.id}
						<textarea bind:value={editText} rows="3" aria-label={annotationStudy ? 'Edit comment' : 'Edit note'}></textarea>
						<ReaderComposerActions
							saveLabel="Save"
							onCancel={onCancelEdit}
							onSave={() => onSaveEdit(mark.id)}
						/>
					{/if}
				</article>
			{/each}

			{@render undo()}
			<p class="notes-foot">Marks are private and stay with this article version.</p>
		</aside>

<style>
	.note-head { display: flex; align-items: flex-start; gap: 8px; }
	.note-head .quote { flex: 1; min-width: 0; }
	.note-tools { display: flex; gap: 0; margin: -6px -6px 0 0; flex: 0 0 auto; }
	.note-tools button { display: grid; place-items: center; width: 26px; height: 26px; padding: 0; border-radius: 6px; }
	.note .note-text { margin-top: 9px; }
	.note-tools svg { width: 13px; height: 13px; fill: none; stroke: currentColor; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; }
	.note.active-comment { outline: 2px solid var(--r-accent); }
	.icon-control svg { width: 18px; height: 18px; fill: none; stroke: currentColor; stroke-width: 1.6; }

	.notes {
		position: sticky;
		top: 56px;
		align-self: start;
		height: calc(100vh - 56px);
		overflow-y: auto;
		padding: 24px 20px 40px;
		border-left: 1px solid var(--r-line);
		background: var(--r-panel);
		font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
	}
	.notes-head {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 10px;
		margin-bottom: 18px;
	}
	.notes-kicker {
		margin: 0 0 3px;
		color: var(--r-muted);
		font-size: 9.5px;
		font-weight: 650;
		letter-spacing: 0.16em;
		text-transform: uppercase;
	}
	.notes h2 {
		margin: 0;
		font-size: 20px;
		font-weight: 550;
		letter-spacing: -0.015em;
	}
	.notes h2 span {
		margin-left: 4px;
		color: var(--r-muted);
		font-size: 13px;
		font-weight: 500;
	}
	.close-notes {
		width: 28px;
		height: 28px;
		border: 0;
		border-radius: 7px;
		background: transparent;
		color: var(--r-muted);
		font-size: 20px;
		line-height: 1;
		cursor: pointer;
	}
	.close-notes:hover {
		background: var(--r-soft);
		color: var(--r-fg);
	}
	.empty {
		margin: 30px 0;
		padding: 18px;
		border-radius: 12px;
		background: var(--r-note);
		color: var(--r-muted);
		font-size: 12px;
		line-height: 1.55;
	}
	.empty-title {
		margin: 0 0 4px;
		color: var(--r-fg);
		font-size: 13px;
		font-weight: 600;
	}
	.empty p:last-child {
		margin: 0;
	}
	.note-form {
		margin-bottom: 18px;
		padding: 14px;
		border-radius: 12px;
		border: 1px solid var(--r-line);
		background: var(--r-note);
	}
	.note-form blockquote {
		margin: 0 0 12px;
		padding-left: 10px;
		border-left: 2px solid var(--r-accent);
		color: var(--r-fg);
		font-family: 'Source Serif 4', Georgia, serif;
		font-size: 14px;
		font-style: italic;
		line-height: 1.5;
	}
	.note-form label {
		display: block;
		margin-bottom: 6px;
		color: var(--r-muted);
		font-size: 11px;
		font-weight: 550;
	}
	.note-form textarea,
	.note textarea {
		display: block;
		width: 100%;
		min-height: 76px;
		margin: 0 0 10px;
		padding: 9px 10px;
		border: 1px solid var(--r-line);
		border-radius: 8px;
		background: var(--r-bg);
		color: var(--r-fg);
		font: 13px/1.5 system-ui, -apple-system, sans-serif;
		resize: vertical;
	}
	.note {
		margin: 0 0 10px;
		padding: 12px;
		border-radius: 12px;
		border-left: 3px solid var(--r-accent);
		background: var(--r-note);
	}
	.quote {
		display: block;
		width: 100%;
		margin: 0 0 7px;
		padding: 0;
		border: 0;
		background: none;
		color: var(--r-fg);
		font: italic 14px/1.45 'Source Serif 4', Georgia, serif;
		text-align: left;
		cursor: pointer;
	}
	.quote:hover {
		text-decoration: underline;
		text-underline-offset: 2px;
	}
	.note-text {
		margin: 0 0 9px;
		color: var(--r-fg);
		font-size: 12.5px;
		line-height: 1.5;
	}
	.notes-foot {
		margin: 22px 0 0;
		padding-top: 12px;
		border-top: 1px solid var(--r-line);
		color: var(--r-muted);
		font-size: 9.5px;
		line-height: 1.45;
	}

	@media (max-width: 1000px) {
		.notes {
			position: fixed;
			z-index: 5;
			top: auto;
			left: 0;
			right: 0;
			bottom: 0;
			height: auto;
			max-height: 62vh;
			padding: 18px 18px 28px;
			border-left: 0;
			border-top: 1px solid var(--r-line);
			border-radius: 18px 18px 0 0;
			box-shadow: 0 -16px 44px rgb(20 15 10 / 0.2);
		}
		.notes::before {
			content: '';
			display: block;
			width: 36px;
			height: 4px;
			margin: -6px auto 14px;
			border-radius: 99px;
			background: var(--r-line);
		}
	}

	@media (prefers-reduced-motion: reduce) {
		.quote {
			scroll-behavior: auto;
		}
	}
</style>
