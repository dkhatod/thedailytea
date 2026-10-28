<script lang="ts">
	/**
	 * The notebook, as the study designed it (ADR-0025).
	 *
	 * Layout contract, inherited from `studies/notebook`: library on the left,
	 * writing in the centre, the kept reading on the right. The visual language is
	 * the study's own stylesheet — the same tokens, the same three rungs — because
	 * the study is where this surface was designed, and a second design would drift.
	 *
	 * What differs from the study is where the data comes from: notes and their kept
	 * material arrive from the API, and every edit goes through the optimistic queue
	 * in `store.svelte.ts`. So this file holds no storage of its own — it renders and
	 * it calls back.
	 */
	import NoteEditor from '../studies/notebook/NoteEditor.svelte';
	import type { NoteEditorHandle } from '../studies/notebook/editorTypes';
	import type { KeptMaterial } from '../api/notes';
	import type { NoteDraft } from './syncQueue';

	interface Props {
		notes: NoteDraft[];
		activeKey: string | null;
		kept?: KeptMaterial | null;
		loading?: boolean;
		unreachable?: boolean;
		/** Where the reader came from. Absent in hosts that are not the paper. */
		backHref?: string | null;
		onSelect: (key: string) => void;
		onCreate: () => void;
		onDelete: (key: string) => void;
		onChange: (key: string, patch: { title?: string; body?: string }) => void;
		onReleaseMark?: (highlightId: string) => void;
		onReleaseSource?: (itemId: string) => void;
	}

	let {
		notes,
		activeKey,
		kept = null,
		loading = false,
		unreachable = false,
		backHref = null,
		onSelect,
		onCreate,
		onDelete,
		onChange,
		onReleaseMark,
		onReleaseSource
	}: Props = $props();

	let query = $state('');
	let theme = $state<'light' | 'sepia' | 'night'>('light');
	let rendered = $state(false);
	let editor = $state<NoteEditorHandle>();

	const active = $derived(notes.find((note) => note.key === activeKey) ?? null);
	const unsaved = $derived(notes.filter((note) => note.pending || note.error).length);

	/** The library list: what the query matches, newest edits first as the API sent them. */
	const visible = $derived.by(() => {
		const needle = query.trim().toLowerCase();
		if (!needle) return notes;
		return notes.filter(
			(note) =>
				note.title.toLowerCase().includes(needle) ||
				note.body.toLowerCase().includes(needle) ||
				note.properties.some((value) => JSON.stringify(value).toLowerCase().includes(needle))
		);
	});

	const words = $derived(
		(active?.body ?? '').trim().split(/\s+/).filter((word) => word.length > 0).length
	);

	function excerpt(body: string): string {
		return body.replace(/[#>[\]]/g, '').slice(0, 85) || 'Your writing and connected thoughts.';
	}

	/** A note's property names, shown as the library's small chips. */
	function chips(note: NoteDraft): string[] {
		return note.properties
			.map((value) => (typeof value.name === 'string' ? value.name : ''))
			.filter((name) => name.length > 0)
			.slice(0, 3);
	}

	function keyTitle(event: KeyboardEvent, note: NoteDraft): void {
		if (event.key === 'Enter') {
			event.preventDefault();
			(event.currentTarget as HTMLTextAreaElement).blur();
			editor?.focus();
		}
		if (event.key === 'Escape') {
			(event.currentTarget as HTMLTextAreaElement).value = note.title;
			(event.currentTarget as HTMLTextAreaElement).blur();
		}
	}
</script>

<div class="notebook-study" data-theme={theme} data-density="comfortable">
	<div class="study-ribbon" data-unsaved={unsaved}>
		<span>NOTEBOOK</span>
		<span role="status">
			{#if unsaved > 0}
				Unsaved · {unsaved}
			{:else if unreachable}
				Not connected. Your words stay here.
			{:else if active?.error}
				{active.error}
			{:else}
				Saved
			{/if}
		</span>
	</div>

	<header class="notebook-bar">
		<div class="bar-context">
			{#if backHref}<a class="quiet" href={backHref}>← Paper</a>{/if}
			<span class="brand">Notebook</span>
			<span class="bar-divider" aria-hidden="true">|</span>
			<span class="count">{notes.length} notes</span>
		</div>
		<div class="bar-tools">
			<label class="quiet">
				<span class="sr-only">Reader theme</span>
				<select bind:value={theme}>
					<option value="light">Light</option>
					<option value="sepia">Sepia</option>
					<option value="night">Night</option>
				</select>
			</label>
			<button
				type="button"
				class="bar-icon"
				aria-pressed={rendered}
				aria-label={rendered ? 'Edit note' : 'Read note'}
				title={rendered ? 'Edit note' : 'Read note'}
				onclick={() => (rendered = !rendered)}
			>
				<svg viewBox="0 0 24 24" aria-hidden="true"
					><path d="m4 20 4-1L20 7l-3-3L5 16zM14 7l3 3" /></svg
				>
			</button>
		</div>
	</header>

	<div class="notebook-workspace library-open margin-open">
		<nav class="library-panel" aria-label="Note library">
			<div class="panel-heading">
				<div>
					<h2>All notes <span>{visible.length}</span></h2>
				</div>
			</div>
			<div class="search-area">
				<div class="search-row">
					<label class="search-field">
						<span class="sr-only">Search all notes</span>
						<input type="search" bind:value={query} placeholder="Search notes…" autocomplete="off" />
					</label>
				</div>
			</div>
			<button class="new-note" aria-label="New note" onclick={onCreate}>＋ New note</button>
			<div class="library-list">
				{#each visible as note (note.key)}
					<div class="library-row" class:selected={note.key === activeKey}>
						<button
							class="library-note"
							aria-label="Open {note.title || 'Untitled note'}"
							onclick={() => onSelect(note.key)}
						>
							<strong>{note.title || 'Untitled note'}</strong>
							<span class="note-excerpt">{excerpt(note.body)}</span>
							{#if chips(note).length}
								<span class="note-tags">{chips(note).join('  ')}</span>
							{/if}
						</button>
					</div>
				{:else}
					<p class="empty-copy">
						{loading ? 'Loading…' : query ? 'No notes match. Try another phrase.' : 'No notes yet.'}
					</p>
				{/each}
			</div>
		</nav>

		<main class="writing-panel" id="writing-panel">
			{#if active}
				<div class="note-bar">
					<div class="note-tabs" role="tablist" aria-label="Open notes">
						<div class="note-tab active" role="presentation">
							<button role="tab" aria-selected="true" tabindex="0">
								<span>{active.title || 'Untitled note'}</span>
							</button>
						</div>
					</div>
					<div class="writing-tools">
						<button
							type="button"
							class="quiet"
							onclick={() => onDelete(active.key)}
						>
							Delete
						</button>
					</div>
				</div>

				<div class="writing-scroll">
					{#if rendered}
						<h1 id="writing-title" tabindex="-1">{active.title || 'Untitled note'}</h1>
						<div class="note-preview">
							<h3>{active.title || 'Untitled note'}</h3>
							<p>{active.body}</p>
						</div>
					{:else}
						<label class="sr-only" for="writing-title">Note title</label>
						<textarea
							class="editable-title"
							id="writing-title"
							rows="2"
							aria-label="Note title"
							value={active.title}
							oninput={(event) => onChange(active.key, { title: event.currentTarget.value })}
							onkeydown={(event) => keyTitle(event, active)}
						></textarea>
					{/if}

					{#if active.error}
						<p class="save-notice" role="alert">{active.error}</p>
					{/if}

					<div class="editor-frame">
						<div hidden={rendered}>
							<NoteEditor
								noteId={active.key}
								value={active.body}
								sourceMode={false}
								onChange={(value) => onChange(active.key, { body: value })}
								onReady={(handle) => (editor = handle)}
							/>
						</div>
					</div>
				</div>

				<footer class="writing-footer">
					<span>{words} {words === 1 ? 'word' : 'words'}</span>
					<span role="status">
						{#if active.error}
							Not saved
						{:else if active.pending}
							Saving…
						{:else}
							Saved
						{/if}
					</span>
				</footer>
			{:else}
				<div class="start-writing">
					<h1 id="writing-title" tabindex="-1">Nothing open</h1>
					<!-- One "New note" control, in the library: two of them made the same
					     action ambiguous to a reader and to a test. -->
					<p>Pick a note from the library, or start a new one with ＋ New note.</p>
				</div>
			{/if}
		</main>

		<aside class="margin-pane" role="region" aria-label="Reference margin">
			<div class="margin-tabs" role="tablist" aria-label="Margin sections">
				<button role="tab" aria-selected="true">Comments</button>
			</div>
			<div class="margin-body">
				{#if kept && (kept.marks.length > 0 || kept.sources.length > 0)}
					<section class="kept-material" aria-label="Kept from the reading">
						{#each kept.marks as mark (mark.highlightId)}
							<article class="capture">
								<p class="capture-origin">{mark.itemTitle ?? 'A story'}</p>
								<blockquote class="capture-quote">{mark.quote}</blockquote>
								{#if onReleaseMark}
									<button class="quiet" onclick={() => onReleaseMark(mark.highlightId)}>
										Let go
									</button>
								{/if}
							</article>
						{/each}
						{#if kept.sources.length}
							<div class="links-pane">
								<p class="link-heading">Reading from</p>
								{#each kept.sources as source (source.itemId)}
									<div class="kept-other">
										<button>{source.itemTitle ?? 'A story'}</button>
										{#if onReleaseSource}
											<button onclick={() => onReleaseSource(source.itemId)}>Let go</button>
										{/if}
									</div>
								{/each}
							</div>
						{/if}
					</section>
				{:else}
					<p class="empty-copy">
						Nothing kept yet. Keep a passage from the reading and it waits here.
					</p>
				{/if}
			</div>
		</aside>
	</div>
</div>
