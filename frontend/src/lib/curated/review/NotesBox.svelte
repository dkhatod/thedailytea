<script lang="ts">
	/**
	 * The owner's note on one page (DK0375): he writes what he thinks of the page as he
	 * reads it, and the lanes read every note in `harness-local/review/notes.json`.
	 *
	 * One note per page: saving again replaces it, and clearing the text removes it. The
	 * box is the station's chrome, not the page's, so a page of print stays print.
	 */
	import type { PageNote } from './notes';

	interface Props {
		editionId: string;
		pageN: number;
		note: PageNote | null;
		onsaved: (note: PageNote | null) => void;
		where: string;
	}

	let { editionId, pageN, note, onsaved, where }: Props = $props();

	let text = $state('');
	let status = $state<'idle' | 'saving' | 'saved' | 'failed'>('idle');
	let savedAt = $state('');
	let failure = $state('');

	// A note the server hands us for another page replaces the text: one page owns the
	// box. The same page keeps what he typed and what he saved, so the "saved" line a
	// save just set is not wiped by the note coming back as a prop.
	let shownPage = $state(0);
	$effect(() => {
		if (shownPage === pageN) return;
		shownPage = pageN;
		text = note?.text ?? '';
		savedAt = note?.saved_at ?? '';
		status = 'idle';
		failure = '';
	});

	const dirty = $derived(text.trim() !== (note?.text ?? ''));

	async function save() {
		status = 'saving';
		try {
			const response = await fetch('/dev/curated/review/notes', {
				method: 'POST',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify({ edition_id: editionId, page_n: pageN, text })
			});
			if (!response.ok) {
				failure = await response.text();
				status = 'failed';
				return;
			}
			const saved = (await response.json()) as { note: PageNote | null };
			onsaved(saved.note);
			savedAt = saved.note?.saved_at ?? '';
			status = 'saved';
		} catch (error) {
			failure = error instanceof Error ? error.message : 'The note did not save.';
			status = 'failed';
		}
	}

	function when(iso: string): string {
		if (!iso) return '';
		const at = new Date(iso);
		return Number.isNaN(at.valueOf()) ? '' : at.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
	}
</script>

<section class="notes" aria-label="Your note on this page">
	<h2>Your note <span class="where">on page {pageN}</span></h2>
	<textarea
		bind:value={text}
		rows="4"
		placeholder="What do you think of this page?"
		aria-label={`Your note on page ${pageN}`}
		data-note-editor
	></textarea>
	<div class="row">
		<button type="button" onclick={save} disabled={status === 'saving' || !dirty} data-note-save>
			{note ? 'Save the note' : 'Add the note'}
		</button>
		{#if status === 'saved'}
			<span class="ok" data-note-state="saved">saved {when(savedAt)}</span>
		{:else if status === 'saving'}
			<span class="muted">saving…</span>
		{:else if status === 'failed'}
			<span class="fail" data-note-state="failed">{failure}</span>
		{:else if note}
			<span class="muted">saved {when(note.saved_at)}</span>
		{:else}
			<span class="muted">Empty the box to remove a note.</span>
		{/if}
	</div>
	{#if note}
		<p class="stored">The lanes read it in <code>{where}/notes.json</code>.</p>
	{/if}
</section>

<style>
	.notes {
		border-top: 1px solid #2c302e;
		margin-top: 18px;
		padding-top: 14px;
	}
	h2 {
		margin: 0 0 8px;
		font-size: 10px;
		letter-spacing: 0.09em;
		text-transform: uppercase;
		font-weight: 600;
		color: #8d968f;
	}
	.where {
		text-transform: none;
		letter-spacing: 0;
		font-weight: 400;
		color: #6f7973;
	}
	textarea {
		width: 100%;
		box-sizing: border-box;
		resize: vertical;
		padding: 7px 8px;
		border: 1px solid #39403c;
		border-radius: 3px;
		background: #222725;
		color: #e4e6e2;
		font-family: inherit;
		font-size: 12px;
		line-height: 18px;
	}
	textarea:focus-visible {
		outline: 2px solid #4d6f92;
		outline-offset: 1px;
	}
	.row {
		display: flex;
		align-items: center;
		gap: 8px;
		margin-top: 6px;
	}
	button {
		padding: 4px 9px;
		border: 1px solid #39403c;
		border-radius: 3px;
		background: #202523;
		color: #cfd5d0;
		font: inherit;
		cursor: pointer;
	}
	button:hover:not(:disabled) {
		border-color: #5b6b63;
		color: #fff;
	}
	button:disabled {
		opacity: 0.45;
		cursor: default;
	}
	.ok {
		color: #7f9c86;
	}
	.fail {
		color: #d8796b;
	}
	.muted {
		color: #7b857f;
	}
	.stored {
		margin: 6px 0 0;
		color: #6f7973;
		font-size: 11px;
	}
	code {
		font-family: ui-monospace, 'SFMono-Regular', monospace;
		color: #96a09a;
	}
</style>
