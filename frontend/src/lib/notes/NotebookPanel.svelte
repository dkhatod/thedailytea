<script lang="ts">
	/**
	 * The notebook, as a surface (ADR-0025).
	 *
	 * Presentational on purpose: it takes notes, what one note keeps, and
	 * callbacks. The store owns the requests; this owns the reading and the typing.
	 *
	 * The status line is the honest part. An optimistic write means the screen can
	 * be ahead of the server, so "Unsaved" and a failure message are first-class
	 * states, not console warnings.
	 */
	import type { KeptMaterial } from '../api/notes';
	import type { NoteDraft } from './syncQueue';

	interface Props {
		notes: NoteDraft[];
		activeKey: string | null;
		kept?: KeptMaterial | null;
		loading?: boolean;
		unreachable?: boolean;
		onSelect: (key: string) => void;
		onCreate: () => void;
		onDelete: (key: string) => void;
		onChange: (key: string, patch: { title?: string; body?: string }) => void;
		onReleaseMark?: (highlightId: string) => void;
		onReleaseSource?: (itemId: string) => void;
		/** Where to go back to. Absent in hosts that are not reached from the paper. */
		backHref?: string | null;
	}

	let {
		notes,
		activeKey,
		kept = null,
		loading = false,
		unreachable = false,
		onSelect,
		onCreate,
		onDelete,
		onChange,
		onReleaseMark,
		onReleaseSource,
		backHref = null
	}: Props = $props();

	const active = $derived(notes.find((note) => note.key === activeKey) ?? null);
	const unsaved = $derived(notes.filter((note) => note.pending || note.error).length);
</script>

<section class="notebook" aria-label="Notebook">
	<header>
		{#if backHref}
			<a class="back" href={backHref}>← Paper</a>
		{/if}
		<h1>Notebook</h1>
		{#if unsaved > 0}
			<p class="status unsaved" role="status">Unsaved · {unsaved}</p>
		{:else if unreachable}
			<p class="status" role="status">Not connected. Your words stay here.</p>
		{/if}
		<button type="button" class="new" onclick={onCreate}>New note</button>
	</header>

	<div class="body">
		<ul class="list">
			{#each notes as note (note.key)}
				<li>
					<button
						type="button"
						class="row"
						aria-current={note.key === activeKey ? 'true' : undefined}
						onclick={() => onSelect(note.key)}
					>
						<span class="title">{note.title || 'Untitled note'}</span>
						{#if note.error}
							<span class="flag error" title={note.error}>Not saved</span>
						{:else if note.pending}
							<span class="flag">Saving</span>
						{/if}
					</button>
				</li>
			{:else}
				<li class="empty">{loading ? 'Loading…' : 'No notes yet.'}</li>
			{/each}
		</ul>

		{#if active}
			<article class="editor">
				<input
					class="title-input"
					aria-label="Note title"
					value={active.title}
					oninput={(event) => onChange(active.key, { title: event.currentTarget.value })}
				/>
				<textarea
					class="body-input"
					aria-label="Note body"
					rows="6"
					value={active.body}
					oninput={(event) => onChange(active.key, { body: event.currentTarget.value })}
				></textarea>

				{#if active.error}
					<p class="status error" role="status">{active.error}</p>
				{/if}

				<div class="actions">
					<button type="button" class="delete" onclick={() => onDelete(active.key)}>
						Delete note
					</button>
				</div>

				{#if kept && (kept.marks.length > 0 || kept.sources.length > 0)}
					<section class="kept" aria-label="Kept from the reading">
						<h2>Kept</h2>
						<ul>
							{#each kept.marks as mark (mark.highlightId)}
								<li class="mark">
									<blockquote>{mark.quote}</blockquote>
									<p class="from">{mark.itemTitle ?? 'A story'}</p>
									{#if onReleaseMark}
										<button type="button" onclick={() => onReleaseMark(mark.highlightId)}>
											Let go
										</button>
									{/if}
								</li>
							{/each}
							{#each kept.sources as source (source.itemId)}
								<li class="source">
									<p class="from">{source.itemTitle ?? 'A story'}</p>
									{#if onReleaseSource}
										<button type="button" onclick={() => onReleaseSource(source.itemId)}>
											Let go
										</button>
									{/if}
								</li>
							{/each}
						</ul>
					</section>
				{/if}
			</article>
		{/if}
	</div>
</section>

<style>
	.notebook {
		display: grid;
		gap: 1.25rem;
		padding: 2rem clamp(1rem, 4vw, 3rem);
		background: var(--paper);
		color: var(--ink);
		font-family: var(--font-body);
		min-height: 100dvh;
	}

	header {
		display: flex;
		gap: 1rem;
		align-items: baseline;
		border-bottom: 1px solid var(--rule);
		padding-bottom: 0.5rem;
	}

	h1 {
		margin: 0;
		font-family: var(--font-headline);
		font-size: 1.5rem;
		font-weight: 600;
	}

	.status {
		margin: 0;
		font-family: var(--font-label);
		font-size: 0.75rem;
		color: var(--muted);
	}

	.status.unsaved {
		color: var(--accent);
	}

	.status.error {
		color: var(--accent);
	}

	.new {
		margin-left: auto;
	}

	.back {
		color: var(--muted);
		font-family: var(--font-label);
		font-size: 0.75rem;
		letter-spacing: 0.06em;
		text-decoration: none;
		text-transform: uppercase;
		white-space: nowrap;
	}

	.back:hover,
	.back:focus-visible {
		color: var(--accent);
	}

	.body {
		display: grid;
		gap: 1.5rem;
		grid-template-columns: minmax(12rem, 18rem) minmax(0, 1fr);
		align-items: start;
	}

	.list {
		list-style: none;
		margin: 0;
		padding: 0;
		display: grid;
		gap: 0.25rem;
	}

	.row {
		display: flex;
		gap: 0.5rem;
		align-items: baseline;
		width: 100%;
		text-align: left;
		background: none;
		border: 0;
		border-radius: 0.25rem;
		padding: 0.4rem 0.5rem;
		font: inherit;
		color: inherit;
		cursor: pointer;
	}

	.row:hover,
	.row[aria-current='true'] {
		background: var(--paper-2);
	}

	.title {
		flex: 1;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.flag {
		font-family: var(--font-label);
		font-size: 0.6875rem;
		color: var(--muted);
	}

	.flag.error {
		color: var(--accent);
	}

	.empty {
		color: var(--muted);
		font-style: italic;
	}

	.editor {
		display: grid;
		gap: 0.75rem;
	}

	.title-input {
		font-family: var(--font-headline);
		font-size: 1.5rem;
		background: none;
		border: 0;
		border-bottom: 1px solid var(--rule);
		padding: 0.25rem 0;
		color: var(--ink);
	}

	.body-input {
		/* Grow with the words where the engine can (`field-sizing`), and fall back to
		   six rows where it cannot. A fixed fourteen-row box left a short note
		   floating above a page of empty paper. */
		field-sizing: content;
		min-height: 7rem;
		max-height: 60vh;
		font-family: var(--font-body);
		font-size: 1rem;
		line-height: 1.6;
		background: none;
		border: 0;
		resize: vertical;
		color: var(--ink);
	}

	.title-input:focus-visible,
	.body-input:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}

	.actions {
		display: flex;
		gap: 0.5rem;
	}

	button {
		font-family: var(--font-label);
		font-size: 0.75rem;
		background: none;
		border: 1px solid var(--rule);
		border-radius: 0.25rem;
		padding: 0.3rem 0.6rem;
		color: var(--ink-soft);
		cursor: pointer;
	}

	button:hover {
		border-color: var(--rule-strong);
	}

	.kept {
		border-top: 1px solid var(--rule);
		padding-top: 0.75rem;
	}

	.kept h2 {
		margin: 0 0 0.5rem;
		font-family: var(--font-label);
		font-size: 0.75rem;
		letter-spacing: 0.08em;
		text-transform: uppercase;
		color: var(--muted);
	}

	.kept ul {
		list-style: none;
		margin: 0;
		padding: 0;
		display: grid;
		gap: 0.75rem;
	}

	.mark blockquote {
		margin: 0;
		padding-left: 0.75rem;
		border-left: 2px solid var(--accent);
		color: var(--ink-soft);
	}

	.from {
		margin: 0.25rem 0 0;
		font-family: var(--font-label);
		font-size: 0.75rem;
		color: var(--muted);
	}

	@media (max-width: 700px) {
		.body {
			grid-template-columns: minmax(0, 1fr);
		}
	}
</style>
