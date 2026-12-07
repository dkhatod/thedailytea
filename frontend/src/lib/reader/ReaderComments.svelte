<script lang="ts">
	/**
	 * The article's comment cards, in the one place there is room for them.
	 *
	 * Beside the text when the window is wide enough for a gutter of its own, so
	 * the words never move when a comment appears; under the article when it is
	 * not, so nothing is lost. Each card sits at the offset the reader measured
	 * for it, and a card that would collide is pushed down. A card the reader has
	 * not measured yet is not drawn at all, because a card at the top of the
	 * column reads as a comment that escaped its passage. The draft lives in the
	 * reader and arrives as a binding, so the same words read the same here and in
	 * the notes panel.
	 */
	import CommentCard from './CommentCard.svelte';
	import ReaderComposerActions from './ReaderComposerActions.svelte';
	import type { Mark } from './marks';

	interface Props {
		/** Where the cards go; `none` draws nothing, because there is no room. */
		where: 'gutter' | 'below' | 'none';
		/** The marks that carry words worth a card. */
		commented: Mark[];
		/** The passage a note is being written about, before it is saved. */
		pendingNote: { quote: string } | null;
		/** The draft; the notes panel writes the same one. */
		noteText?: string;
		/** The composer's own field, so the reader can put the caret in it. */
		field?: HTMLTextAreaElement | null;
		/** The mark whose comment is open in its card. */
		editingId: string | null;
		editText?: string;
		annotationStudy?: boolean;
		/** Card id to its measured top offset inside the reading wrap. A card the
		 *  gutter has not measured yet has no entry, and is not drawn. */
		tops: Record<string, number>;
		/** The heading's top offset, above the highest card. */
		headingTop: number;
		/** Two comments can name the same words, so a reveal follows the range too. */
		isActive: (mark: Mark) => boolean;
		onSaveDraft: () => void;
		onCancelDraft: () => void;
		onComposerKeys: (event: KeyboardEvent) => void;
		onQuote: (id: string) => void;
		onEdit: (mark: Mark) => void;
		onRemove: (mark: Mark) => void;
		onSaveEdit: (id: string) => void;
		onCancelEdit: () => void;
	}

	let {
		where,
		commented,
		pendingNote,
		noteText = $bindable(''),
		field = $bindable(null),
		editingId,
		editText = $bindable(''),
		annotationStudy = false,
		tops,
		headingTop,
		isActive,
		onSaveDraft,
		onCancelDraft,
		onComposerKeys,
		onQuote,
		onEdit,
		onRemove,
		onSaveEdit,
		onCancelEdit
	}: Props = $props();
</script>

{#snippet composer(inline: boolean)}
	{@const top = inline ? tops['__composer'] : undefined}
	<form
		class={inline ? 'card-slot inline-note inline-composer' : 'composer below'}
		data-comment-id={inline ? undefined : '__composer'}
		data-inline-card={inline ? '__composer' : undefined}
		data-placed={top === undefined ? undefined : 'true'}
		style:top={top === undefined ? undefined : `${top}px`}
		onsubmit={(event) => {
			event.preventDefault();
			onSaveDraft();
		}}
	>
		<blockquote>{pendingNote?.quote}</blockquote>
		<textarea
			id={inline ? 'new-note-inline' : undefined}
			bind:this={field}
			bind:value={noteText}
			aria-label="Add comment"
			placeholder="Add a comment…"
			rows="2"
			onkeydown={onComposerKeys}
		></textarea>
		<ReaderComposerActions compact submit onCancel={onCancelDraft} onSave={onSaveDraft} />
	</form>
{/snippet}

{#snippet commentCard(mark: Mark, mode: 'gutter' | 'below')}
	{@const top = mode === 'gutter' ? tops[mark.id] : undefined}
	<div
		class="card-slot"
		class:inline-note={mode === 'gutter'}
		class:active-comment={isActive(mark)}
		data-comment-id={mark.id}
		data-inline-card={mode === 'gutter' ? mark.id : undefined}
		data-placed={top === undefined ? undefined : 'true'}
		style:top={top === undefined ? undefined : `${top}px`}
	>
		<CommentCard
			quote={mark.quote}
			note={mark.note ?? ''}
			editing={editingId === mark.id}
			bind:editText
			onQuote={() => onQuote(mark.id)}
			onEdit={() => onEdit(mark)}
			deleteLabel={annotationStudy ? 'Delete comment' : 'Remove highlight and comment'}
			onDelete={() => onRemove(mark)}
			onSave={() => onSaveEdit(mark.id)}
			onCancel={onCancelEdit}
		/>
	</div>
{/snippet}

{#if where === 'below'}
	<section class="below-comments" aria-label="Comments">
		<p class="inline-notes-head static">Comments<span>{commented.length}</span></p>
		{#if pendingNote}
			{@render composer(false)}
		{/if}
		{#each commented as mark (mark.id)}
			{@render commentCard(mark, 'below')}
		{/each}
	</section>
{:else if where === 'gutter'}
	<div class="inline-notes" aria-label="Comments beside the text">
		<p class="inline-notes-head" style:top="{headingTop}px">Comments<span>{commented.length}</span></p>
		{#if pendingNote}
			<!-- card-slot makes it position:absolute so the computed top places it
				side by side with its block; the cards below get the same from this class. -->
			{@render composer(true)}
		{/if}
		{#each commented as mark (mark.id)}
			{@render commentCard(mark, 'gutter')}
		{/each}
	</div>
{/if}

<style>
	.inline-notes { position: absolute; top: 0; left: calc(100% + 22px); width: 264px; }
	/* Same card as the notebook margin, so a comment reads the same in both. */
	.card-slot.inline-note { position: absolute; left: 0; width: 100%; }
	/* A card the gutter has not measured yet stays invisible rather than showing
	   at the top of the column, which reads as a comment that moved away. It is
	   measured while hidden, so its height is still counted. */
	.inline-notes > .card-slot:not([data-placed]) { visibility: hidden; }
	.composer,
	.inline-composer {
		box-sizing: border-box;
		padding: 14px;
		border: 1px solid var(--r-line);
		border-radius: 12px;
		background: var(--r-note);
		box-shadow: 0 8px 24px rgb(20 15 10 / 0.08);
	}
	.composer textarea,
	.inline-composer textarea {
		display: block;
		box-sizing: border-box;
		width: 100%;
		min-height: 68px;
		margin: 0;
		padding: 10px 12px;
		border: 1px solid var(--r-line);
		border-radius: 9px;
		background: var(--r-bg);
		color: var(--r-fg);
		font: 13px/1.55 system-ui, sans-serif;
		resize: none;
	}
	.composer textarea:focus-visible,
	.inline-composer textarea:focus-visible {
		border-color: var(--r-accent);
		outline: 2px solid color-mix(in srgb, var(--r-accent) 28%, transparent);
		outline-offset: 1px;
	}
	.composer blockquote,
	.inline-composer blockquote {
		margin: 0 0 10px;
		padding-left: 10px;
		border-left: 2px solid var(--r-accent);
		color: var(--r-muted);
	}
	.below-comments { display: grid; gap: 12px; margin: 34px 0 0; padding-top: 20px; border-top: 1px solid var(--r-line); }
	.inline-notes-head.static { position: static; margin: 0 0 -2px; }
	.inline-notes-head { position: absolute; top: 0; left: 0; margin: 0; color: var(--r-muted); font: 11px/1.4 system-ui, sans-serif; letter-spacing: 0.08em; text-transform: uppercase; }
	.inline-notes-head span { margin-left: 4px; }
	.card-slot.active-comment > :global(.comment-card) { border-color: var(--r-accent); box-shadow: 0 0 0 2px color-mix(in srgb, var(--r-accent) 30%, transparent); }
	.below-comments blockquote, .inline-composer blockquote { padding-right: 0; font: italic 13px/1.5 'Source Serif 4', Georgia, serif; }
</style>
