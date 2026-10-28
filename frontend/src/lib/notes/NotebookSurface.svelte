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
	import CommandPalette from '../studies/notebook/CommandPalette.svelte';
	import NoteText from '../studies/notebook/NoteText.svelte';
	import PropertiesEditor from '../studies/notebook/PropertiesEditor.svelte';
	import { queryError, rankForLink, searchNotes } from '../studies/notebook/model';
	import type { KeptMaterial } from '../api/notes';
	import { asStudyNote, patchFromStudy, tagsOf } from './adapter';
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
	let density = $state<'comfortable' | 'compact'>('comfortable');
	let paletteOpen = $state(false);
	let editor = $state<NoteEditorHandle>();

	// Which notes are open as tabs, and how the reader walked between them. The study
	// keeps both; a notebook that forgets where you were reads as a viewer, not a desk.
	let openKeys = $state<string[]>([]);
	let past = $state<string[]>([]);
	let future = $state<string[]>([]);
	/** An open `[[` and the words typed after it, or null. */
	let wiki = $state<{ query: string; start: number; caret: number } | null>(null);
	/** The margin's width, dragged from its edge (the study's `--margin-width`). */
	let marginWidth = $state(380);

	const active = $derived(notes.find((note) => note.key === activeKey) ?? null);
	const unsaved = $derived(notes.filter((note) => note.pending || note.error).length);

	const studyNotes = $derived(notes.map((note) => asStudyNote(note, kept)));
	const activeStudy = $derived(active ? asStudyNote(active, kept) : null);
	const allTags = $derived([...new Set(notes.flatMap((note) => tagsOf(note.properties)))].sort());
	const linkSuggestions = $derived(
		wiki ? rankForLink(studyNotes, wiki.query, 4).filter((note) => note.id !== activeKey) : []
	);
	const searchProblem = $derived(query.trim() ? queryError(query) : '');

	/**
	 * The library list: the study's own query language (`title:`, `tag:`,
	 * `[property:value]`), run over the study's shape and mapped back to product notes
	 * by key. One matcher, so the library and the palette cannot disagree.
	 */
	const visible = $derived.by(() => {
		if (!query.trim()) return notes;
		const matched = new Set(searchNotes(studyNotes, query).map((note) => note.id));
		return notes.filter((note) => matched.has(note.key));
	});

	const canGoBack = $derived(past.length > 1);
	const canGoForward = $derived(future.length > 0);

	/** Open tabs, with the active note always among them. */
	const tabs = $derived.by(() => {
		const keys = activeKey ? [activeKey, ...openKeys.filter((key) => key !== activeKey)] : [...openKeys];
		return keys;
	});

	// The page opens the newest note on load, so history starts from it rather than
	// from an empty stack that would disable Back on the first note a reader sees.
	$effect(() => {
		const key = activeKey;
		if (!key) return;
		if (past[past.length - 1] !== key) past = [...past, key];
		if (!openKeys.includes(key)) openKeys = [...openKeys, key];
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

	/** Open a note, recording the walk so back and forward mean something. */
	function open(key: string, record = true): void {
		if (record && key !== activeKey) {
			past = [...past, key];
			future = [];
		}
		if (!openKeys.includes(key)) openKeys = [...openKeys, key];
		onSelect(key);
	}

	function closeTab(key: string): void {
		openKeys = openKeys.filter((open) => open !== key);
		if (key === activeKey) {
			const next = openKeys[openKeys.length - 1];
			if (next) open(next, false);
		}
	}

	function back(): void {
		if (!canGoBack) return;
		const next = past[past.length - 2];
		future = [activeKey ?? '', ...future].filter(Boolean);
		past = past.slice(0, -1);
		open(next, false);
	}

	function forward(): void {
		if (!canGoForward) return;
		const [next, ...rest] = future;
		future = rest;
		past = [...past, next];
		open(next, false);
	}

	/**
	 * Typing `[[` starts a link. The picker offers notes by title; choosing one
	 * replaces the typed fragment with `[[Title]]`, which the editor already renders
	 * as a link. Offsets come from the editor's own caret, never from a guess.
	 */
	function onChangeBody(key: string, value: string): void {
		onChange(key, { body: value });
		const caret = editor?.selectionStart ?? value.length;
		const before = value.slice(0, caret);
		const open = before.lastIndexOf('[[');
		const closed = before.lastIndexOf(']]');
		wiki = open > closed ? { query: before.slice(open + 2), start: open, caret } : null;
	}

	function insertLink(title: string): void {
		if (!wiki || !active) return;
		const body = active.body;
		const next = `${body.slice(0, wiki.start)}[[${title}]]${body.slice(wiki.caret)}`;
		const caret = wiki.start + title.length + 4;
		wiki = null;
		onChange(active.key, { body: next });
		// Let the editor take the new value before moving the caret inside it.
		queueMicrotask(() => editor?.setSelectionRange(caret, caret));
	}

	/** Drag the margin's edge. The page is never resized under the drag. */
	function startDrag(event: PointerEvent): void {
		const target = event.currentTarget as HTMLElement;
		target.setPointerCapture(event.pointerId);
		const origin = { x: event.clientX, width: marginWidth };
		const move = (moveEvent: PointerEvent) => {
			const next = origin.width - (moveEvent.clientX - origin.x);
			marginWidth = Math.min(560, Math.max(240, next));
		};
		const end = () => {
			target.removeEventListener('pointermove', move);
			target.removeEventListener('pointerup', end);
		};
		target.addEventListener('pointermove', move);
		target.addEventListener('pointerup', end);
	}

	/** ⌘K, or Ctrl-K, opens the palette: one field for notes and commands. */
	function onWindowKeydown(event: KeyboardEvent): void {
		if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
			event.preventDefault();
			paletteOpen = true;
		}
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

<svelte:window onkeydown={onWindowKeydown} />

<div
	class="notebook-study"
	data-theme={theme}
	data-density={density}
	style:--margin-width="{marginWidth}px"
>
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
			<label class="quiet">
				<span class="sr-only">Density</span>
				<select bind:value={density}>
					<option value="comfortable">Comfortable</option>
					<option value="compact">Compact</option>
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
			{#if searchProblem}
				<p class="search-error" role="alert">{searchProblem}</p>
			{/if}
			<button class="new-note" aria-label="New note" onclick={onCreate}>＋ New note</button>
			<div class="library-list">
				{#each visible as note (note.key)}
					<div class="library-row" class:selected={note.key === activeKey}>
						<button
							class="library-note"
							aria-label="Open {note.title || 'Untitled note'}"
							onclick={() => open(note.key)}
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
					<div class="tab-history" role="group" aria-label="Note history">
						<button aria-label="Back" title="Back" disabled={!canGoBack} onclick={back}>
							<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 5l-7 7 7 7" /></svg>
						</button>
						<button aria-label="Forward" title="Forward" disabled={!canGoForward} onclick={forward}>
							<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7" /></svg>
						</button>
					</div>
					<div class="note-tabs" role="tablist" aria-label="Open notes">
						{#each tabs as key (key)}
							{@const tab = notes.find((note) => note.key === key)}
							{#if tab}
								<div class="note-tab" class:active={key === activeKey} role="presentation">
									<button
										role="tab"
										aria-selected={key === activeKey}
										tabindex={key === activeKey ? 0 : -1}
										onclick={() => open(key)}
									>
										<span>{tab.title || 'Untitled note'}</span>
									</button>
									<button
										class="tab-close"
										aria-label="Close {tab.title || 'Untitled note'} tab"
										title="Close tab"
										onclick={() => closeTab(key)}>×</button
									>
								</div>
							{/if}
						{/each}
						<button class="note-tab-add" aria-label="New note" title="New note" onclick={onCreate}
							>＋</button
						>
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
							<!-- The study's reader: inline marks, and `[[links]]` that open the
							     note they name, with a preview on hover. -->
							<NoteText
								body={active.body || 'Your thoughts will appear here.'}
								notes={studyNotes}
								onOpen={(id) => open(id)}
							/>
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

					{#if activeStudy}
						<div class="properties-host">
							<PropertiesEditor
								note={activeStudy}
								suggestions={allTags}
								showSources={false}
								onChange={(patch) =>
									onChange(active.key, patchFromStudy(patch, active.properties))}
								onOpen={() => {}}
							/>
						</div>
					{/if}

					<div class="editor-frame">
						<div hidden={rendered}>
							<NoteEditor
								noteId={active.key}
								value={active.body}
								sourceMode={false}
								onChange={(value) => onChangeBody(active.key, value)}
								onReady={(handle) => (editor = handle)}
							/>
						</div>
						{#if wiki && linkSuggestions.length}
							<div class="wiki-picker" aria-label="Link a note">
								{#each linkSuggestions as note (note.id)}
									<button aria-label="Link {note.title}" onclick={() => insertLink(note.title)}>
										{note.title}
									</button>
								{:else}
									<p>No notes match yet. Keep typing to name a new one.</p>
								{/each}
							</div>
						{/if}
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
			<div
				class="margin-divider"
				role="separator"
				aria-orientation="vertical"
				aria-label="Resize the margin"
				onpointerdown={startDrag}
			></div>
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

	<CommandPalette
		open={paletteOpen}
		notes={studyNotes}
		commands={[
			{ label: 'New note', hint: 'Command', run: onCreate },
			{ label: rendered ? 'Edit the note' : 'Read the note', hint: 'Command', run: () => (rendered = !rendered) }
		]}
		onClose={() => (paletteOpen = false)}
		onOpenNote={open}
	/>
</div>
