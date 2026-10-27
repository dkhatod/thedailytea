<script lang="ts">
	/**
	 * Choosing where a kept passage goes (ADR-0025).
	 *
	 * Presentational: it lists the reader's notes, offers a new one by title, and
	 * hands the choice back. It does not fetch and does not know what is being kept.
	 *
	 * The list is short on purpose. A note is a place to put a thought, so the picker
	 * shows enough to recognise the right place and nothing else.
	 */
	import type { NoteRecord } from '../api/notes';

	interface Props {
		notes: NoteRecord[];
		loading?: boolean;
		onPick: (noteId: string) => void;
		onCreate: (title: string) => void;
		onClose: () => void;
		/** Shown when the keep itself failed, in place of the list's quiet default. */
		error?: string;
	}

	let { notes, loading = false, onPick, onCreate, onClose, error = '' }: Props = $props();

	let title = $state('');
	const canCreate = $derived(title.trim().length > 0);

	function create(event: SubmitEvent): void {
		event.preventDefault();
		if (canCreate) onCreate(title.trim());
	}
</script>

<div class="keep-picker" role="dialog" aria-label="Keep in a note">
	<header>
		<h2>Keep in…</h2>
		<button type="button" class="close" aria-label="Close" title="Close" onclick={onClose}>×</button>
	</header>

	{#if error}
		<p class="error" role="status">{error}</p>
	{/if}

	<ul>
		{#each notes as note (note.id)}
			<li>
				<button type="button" class="note" onclick={() => onPick(note.id)}>
					{note.title || 'Untitled note'}
				</button>
			</li>
		{:else}
			<li class="empty">{loading ? 'Loading…' : 'No notes yet.'}</li>
		{/each}
	</ul>

	<form onsubmit={create}>
		<input
			aria-label="New note title"
			placeholder="New note"
			bind:value={title}
			onkeydown={(event) => {
				if (event.key === 'Escape') onClose();
			}}
		/>
		<button type="submit" disabled={!canCreate}>Create and keep</button>
	</form>
</div>

<style>
	.keep-picker {
		display: grid;
		gap: 0.5rem;
		padding: 0.75rem;
		border: 1px solid var(--card-line, #ded7c8);
		border-radius: 10px;
		background: var(--card-bg, #fffdf8);
		color: var(--card-fg, #211e19);
		font: 13px/1.4 'Source Serif 4', Georgia, serif;
		box-shadow: 0 12px 30px rgb(20 16 10 / 0.18);
		min-width: 14rem;
	}

	header {
		display: flex;
		align-items: baseline;
		gap: 0.5rem;
	}

	h2 {
		margin: 0;
		font: 10px/1 system-ui, sans-serif;
		letter-spacing: 0.09em;
		text-transform: uppercase;
		color: var(--card-muted, #6f6353);
	}

	.close {
		margin-left: auto;
		border: 0;
		background: none;
		color: inherit;
		font-size: 1rem;
		cursor: pointer;
	}

	ul {
		list-style: none;
		margin: 0;
		padding: 0;
		max-height: 14rem;
		overflow: auto;
		display: grid;
		gap: 0.125rem;
	}

	.note {
		width: 100%;
		text-align: left;
		border: 0;
		border-radius: 6px;
		background: none;
		color: inherit;
		font: inherit;
		padding: 0.35rem 0.4rem;
		cursor: pointer;
	}

	.note:hover,
	.note:focus-visible {
		background: rgb(0 0 0 / 0.06);
	}

	.empty,
	.error {
		margin: 0;
		padding: 0.25rem 0.4rem;
		color: var(--card-muted, #6f6353);
		font-style: italic;
	}

	.error {
		color: #8a2d18;
		font-style: normal;
	}

	form {
		display: flex;
		gap: 0.35rem;
	}

	input {
		flex: 1;
		min-width: 0;
		border: 1px solid var(--card-line, #ded7c8);
		border-radius: 6px;
		background: #fff;
		padding: 0.3rem 0.4rem;
		font: inherit;
	}

	button[type='submit'] {
		border: 1px solid var(--card-line, #ded7c8);
		border-radius: 6px;
		background: none;
		color: inherit;
		font: 12px/1 system-ui, sans-serif;
		padding: 0.3rem 0.5rem;
		cursor: pointer;
	}

	button:disabled {
		opacity: 0.5;
		cursor: default;
	}
</style>
