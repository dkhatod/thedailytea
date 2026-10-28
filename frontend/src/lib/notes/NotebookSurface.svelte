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
	 * in `store.svelte.ts`. Appearance belongs to the account (ADR-0026); only
	 * responsive device geometry is stored here. Note content never is.
	 */
	import { tick, untrack } from 'svelte';
	import NoteEditor from '../studies/notebook/NoteEditor.svelte';
	import type { NoteEditorHandle } from '../studies/notebook/editorTypes';
	import CommandPalette from '../studies/notebook/CommandPalette.svelte';
	import NoteText from '../studies/notebook/NoteText.svelte';
	import PropertiesEditor from '../studies/notebook/PropertiesEditor.svelte';
	import { queryError, rankForLink, searchNotes } from '../studies/notebook/model';
	import type { KeptMaterial } from '../api/notes';
	import { asStudyNote, patchFromStudy, tagsOf } from './adapter';
	import type { NoteDraft } from './syncQueue';
	import NotebookAppearance from './NotebookAppearance.svelte';
	import NotebookMargin from './NotebookMargin.svelte';
	import PopOutReader from './PopOutReader.svelte';
	import type { SourceIdentity } from '../api/itemVersions';
	import { accentColor, defaultView, deviceLayout, deviceStorageKey, legacyAppearance, readDeviceLayout, writingFonts, type AccountAppearance } from './preferences';
	import type { NotebookPreferences } from './preferencesStore.svelte';

	interface Props {
		preferences: NotebookPreferences;
		notes: NoteDraft[];
		activeKey: string | null;
		kept?: KeptMaterial | null;
		keptLoading?: boolean;
		keptProblem?: string | null;
		onRetryKept?: () => void;
		onKeptChange?: () => void;
		loading?: boolean;
		unreachable?: boolean;
		/** Where the reader came from. Absent in hosts that are not the paper. */
		backHref?: string | null;
		onSelect: (key: string) => void;
		onCreate: () => void;
		onDelete: (key: string) => void;
		onChange: (key: string, patch: { title?: string; body?: string }) => void;
		onKeepMark?: (highlightId: string) => Promise<boolean>;
		onReleaseMark?: (highlightId: string) => Promise<boolean>;
		onReleaseSource?: (itemId: string) => void;
	}

	let {
		preferences,
		notes,
		activeKey,
		kept = null,
		keptLoading = false,
		keptProblem = null,
		onRetryKept,
		onKeptChange,
		loading = false,
		unreachable = false,
		backHref = null,
		onSelect,
		onCreate,
		onDelete,
		onChange,
		onKeepMark,
		onReleaseMark,
		onReleaseSource
	}: Props = $props();

	let query = $state('');
	let remembered = $state(deviceLayout(defaultView()));
	const view = $derived({ ...preferences.appearance, ...remembered });
	let legacy = $state<AccountAppearance | null>(null);
	const theme = $derived(view.theme);
	const density = $derived(view.density);
	const sourceMode = $derived(view.sourceMode);
	let rendered = $state(false);
	let paletteOpen = $state(false);
	let paletteReturnFocus: HTMLElement | null = null;
	let editor = $state<NoteEditorHandle>();
	let viewMenu = $state<HTMLDetailsElement>();
	let libraryOpen = $state(true);
	let marginOpen = $state(true);
	let popOut = $state<SourceIdentity | null>(null);
	let viewportWidth = $state(1440);
	const libraryOverlay = $derived(viewportWidth < 1280);
	const marginOverlay = $derived(viewportWidth <= 900);
	let preferencesLoaded = $state(false);

	// Storage is external state. A failed account load does not grant access to
	// whichever user's device key happened to be used last. Retry can supply the
	// authenticated id later; it gets the same one-time restore, never an API write.
	$effect(() => {
		const userId = preferences.userId;
		untrack(() => {
			remembered = deviceLayout(defaultView());
			legacy = null;
			preferencesLoaded = false;
			if (userId) {
				try {
					remembered = readDeviceLayout(localStorage.getItem(deviceStorageKey(userId)));
					legacy = legacyAppearance(localStorage.getItem('tdt-notebook-view'));
				} catch {
					// Blocked storage never blocks account saves or writing.
				}
			}
			// Never restore an overlay across the writing on a narrow screen.
			libraryOpen = window.innerWidth >= 1280 && (remembered.libraryOpen ?? true);
			marginOpen = window.innerWidth > 900 && (remembered.marginOpen ?? true);
			marginWidth = remembered.marginWidth;
			preferencesLoaded = userId !== null;
		});
	});

	$effect(() => {
		const userId = preferences.userId;
		if (!preferencesLoaded || !userId) return;
		try {
			localStorage.setItem(deviceStorageKey(userId), JSON.stringify({
				libraryOpen: libraryOverlay ? remembered.libraryOpen : libraryOpen,
				marginOpen: marginOverlay ? remembered.marginOpen : marginOpen,
				marginWidth
			}));
		} catch {
			// Optional geometry cannot stop note content or account appearance saving.
		}
	});

	function toggleLibrary(): void {
		libraryOpen = !libraryOpen;
		if (libraryOpen && marginOverlay) marginOpen = false;
	}

	function toggleMargin(): void {
		marginOpen = !marginOpen;
		if (marginOpen && marginOverlay) libraryOpen = false;
	}

	async function closePane(pane: 'library' | 'margin'): Promise<void> {
		if (pane === 'library') libraryOpen = false;
		else { marginOpen = false; referenceTrail = null; }
		await tick();
		document.querySelector<HTMLButtonElement>(`button[aria-label="${pane === 'library' ? 'Notes library' : 'Reference margin'}"]`)?.focus();
	}

	async function focusWriting(): Promise<void> {
		await tick();
		document.getElementById('writing-title')?.focus();
	}

	function createNote(): void {
		referenceTrail = null;
		onCreate();
		if (libraryOverlay) libraryOpen = false;
		void focusWriting();
	}

	async function closePalette(): Promise<void> {
		paletteOpen = false;
		await tick();
		if (paletteReturnFocus?.isConnected && !paletteReturnFocus.closest('[inert]')) paletteReturnFocus.focus();
		else void focusWriting();
		paletteReturnFocus = null;
	}

	function closeViewMenu(event: PointerEvent): void {
		if (viewMenu?.open && event.target instanceof Node && !viewMenu.contains(event.target)) viewMenu.open = false;
	}

	// Which notes are open as tabs, and how the reader walked between them. The study
	// keeps both; a notebook that forgets where you were reads as a viewer, not a desk.
	let openKeys = $state<string[]>([]);
	let past = $state<string[]>([]);
	let future = $state<string[]>([]);
	/** An open `[[` and the words typed after it, or null. */
	let wiki = $state<{ query: string; start: number; caret: number } | null>(null);
	let referenceTrail = $state<{ owner: string; keys: string[] } | null>(null);
	const referenceKey = $derived(referenceTrail?.owner === activeKey ? referenceTrail?.keys.at(-1) ?? null : null);
	/** The margin's width, dragged from its edge (the study's `--margin-width`). */
	let marginWidth = $state(380);

	const active = $derived(notes.find((note) => note.key === activeKey) ?? null);
	const unsaved = $derived(notes.filter((note) => note.pending || note.error).length);

	const studyNotes = $derived(notes.map((note) => asStudyNote(note, note.key === activeKey ? kept : null)));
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
		untrack(() => { if (referenceTrail && referenceTrail.owner !== key) referenceTrail = null; });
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

	async function readReference(key: string): Promise<void> {
		if (!activeKey || !notes.some(note => note.key === key)) return;
		const previous = referenceTrail?.owner === activeKey ? referenceTrail.keys : [];
		if (previous.at(-1) !== key) referenceTrail = { owner: activeKey, keys: [...previous, key] };
		marginOpen = true;
		if (libraryOverlay) libraryOpen = false;
		wiki = null;
		await tick();
		document.querySelector<HTMLElement>('.margin-pane .note-preview > h3')?.focus({ preventScroll: true });
	}

	async function backReference(): Promise<void> {
		if (referenceTrail) referenceTrail = { ...referenceTrail, keys: referenceTrail.keys.slice(0, -1) };
		await tick();
		document.querySelector<HTMLElement>(referenceKey ? '.margin-pane .note-preview > h3' : '.margin-tabs [aria-selected="true"]')?.focus({ preventScroll: true });
	}

	function editReference(key: string): void {
		open(key);
		if (marginOverlay) marginOpen = false;
		void focusWriting();
	}

	/** Open a note, recording the walk so back and forward mean something. */
	function open(key: string, record = true): void {
		referenceTrail = null;
		if (record && key !== activeKey) {
			past = [...past, key];
			future = [];
		}
		if (!openKeys.includes(key)) openKeys = [...openKeys, key];
		onSelect(key);
		if (libraryOverlay && libraryOpen) {
			libraryOpen = false;
			void focusWriting();
		}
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

	function resizeMargin(event: KeyboardEvent): void {
		const next = event.key === 'Home' ? 240 : event.key === 'End' ? 560
			: event.key === 'ArrowLeft' ? marginWidth - 20
				: event.key === 'ArrowRight' ? marginWidth + 20 : null;
		if (next === null) return;
		event.preventDefault();
		marginWidth = Math.min(560, Math.max(240, next));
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
			target.removeEventListener('pointercancel', end);
		};
		target.addEventListener('pointermove', move);
		target.addEventListener('pointerup', end);
		target.addEventListener('pointercancel', end);
	}

	/** ⌘K, or Ctrl-K, opens the palette: one field for notes and commands. */
	function onWindowKeydown(event: KeyboardEvent): void {
		// The palette/editor owns keys it handled; Escape dismisses only one layer.
		if (event.defaultPrevented) return;
		if (event.key === 'Escape') {
			if (viewMenu?.open) {
				viewMenu.open = false;
				viewMenu.querySelector('summary')?.focus();
			} else if (marginOpen && marginOverlay) void closePane('margin');
			else if (libraryOpen && libraryOverlay) void closePane('library');
		}
		if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
			event.preventDefault();
			if (!paletteOpen) paletteReturnFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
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

<svelte:window bind:innerWidth={viewportWidth} onkeydown={onWindowKeydown} onpointerdown={closeViewMenu} />

<div
	class="notebook-study"
	data-theme={theme}
	data-density={density}
	data-accent={view.accent}
	data-font={view.font}
	data-width={view.width}
	style:--n-accent={accentColor(view)}
	style:--notebook-writing-font={writingFonts[view.font]}
	style:--notebook-writing-size="{view.size}px"
	style:--notebook-page-width={view.width === 'focused' ? '720px' : 'none'}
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
			{:else if preferences.status === 'load-error'}
				Notes saved · Appearance unavailable. Open settings to retry.
			{:else if preferences.status === 'save-error'}
				Notes saved · Appearance not saved. Open settings to retry.
			{:else if preferences.status === 'saving'}
				Notes saved · Saving appearance…
			{:else}
				Saved
			{/if}
		</span>
	</div>

	<header class="notebook-bar">
		{#if backHref}<a class="quiet" href={backHref}>← Paper</a>{/if}
		<div class="bar-context">
			<span class="brand">Notebook</span>
			<span class="bar-divider" aria-hidden="true">|</span>
			<span class="count">{notes.length} notes</span>
		</div>
		<div class="bar-tools">
			<button class="bar-icon" aria-pressed={libraryOpen} aria-label="Notes library" title="Notes library" onclick={toggleLibrary}>
				<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h7v15H4zM13 5h7v15h-7z" /></svg>
			</button>
			<button class="bar-icon" aria-pressed={marginOpen} aria-label="Reference margin" title="Reference margin" onclick={toggleMargin}>
				<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16v14H4zM15 5v14" /></svg>
			</button>
			<details class="view-menu" bind:this={viewMenu}>
				<summary aria-label="Settings" title="Settings">
					<svg viewBox="0 0 24 24" aria-hidden="true"
						><path
							d="M12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-2.9 1.2V21a2 2 0 1 1-4 0v-.1A1.7 1.7 0 0 0 7 19.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1A1.7 1.7 0 0 0 3 13.6H3a2 2 0 1 1 0-4h.1A1.7 1.7 0 0 0 4.7 7l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1A1.7 1.7 0 0 0 10 3V3a2 2 0 1 1 4 0v.1A1.7 1.7 0 0 0 16.9 4.7l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0 1.2 2.9H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"
						/></svg
					>
				</summary>
				<NotebookAppearance {preferences} {legacy} />
			</details>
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

	<div class={['notebook-workspace', { 'library-open': libraryOpen, 'margin-open': marginOpen }]}>
		{#if libraryOpen}
		<nav class="library-panel" aria-label="Note library" inert={marginOpen && marginOverlay}>
			<div class="panel-heading">
				<div>
					<h2>All notes <span>{visible.length}</span></h2>
				</div>
				<button class="icon-button" aria-label="Close library" onclick={() => closePane('library')}>×</button>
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
			<button class="new-note" aria-label="New note" onclick={createNote}>＋ New note</button>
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
						<button class="reference-jump" aria-label="Read {note.title || 'Untitled note'} in the margin" title="Read in the margin" onclick={() => readReference(note.key)}>
							<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16v14H4zM15 5v14" /></svg>
						</button>
					</div>
				{:else}
					<p class="empty-copy">
						{loading ? 'Loading…' : query ? 'No notes match. Try another phrase.' : 'No notes yet.'}
					</p>
				{/each}
			</div>
		</nav>
		{/if}

		<main class="writing-panel" id="writing-panel" inert={(libraryOpen && libraryOverlay) || (marginOpen && marginOverlay)}>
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
						<button class="note-tab-add" aria-label="New note" title="New note" onclick={createNote}
							>＋</button
						>
					</div>
					<div class="writing-tools">
						<button class="mode-toggle" aria-pressed={sourceMode} aria-label="Markdown source" title={sourceMode ? 'Back to Live Preview' : 'Show Markdown source'} disabled={rendered || !preferences.ready} onclick={() => preferences.edit({ sourceMode: !sourceMode })}>
							<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m8 7-5 5 5 5m8-10 5 5-5 5M14 4l-4 16" /></svg>
						</button>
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
					<div class="writing-document">
					{#if rendered}
						<h1 id="writing-title" tabindex="-1">{active.title || 'Untitled note'}</h1>
						<div class="note-preview">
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
								{sourceMode}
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

		{#if marginOpen}
		<aside class="margin-pane" role="region" aria-label="Reference margin">
			<div
				class="margin-divider"
				role="slider"
				tabindex="0"
				aria-orientation="horizontal"
				aria-label="Resize the margin"
				aria-valuemin={240}
				aria-valuemax={560}
				aria-valuenow={marginWidth}
				onkeydown={resizeMargin}
				onpointerdown={startDrag}
			></div>
			<NotebookMargin noteKey={activeKey} {notes} {referenceKey} onReadNote={readReference} onBackReference={backReference} onEditReference={editReference} {kept} loading={keptLoading} problem={keptProblem} onRetry={onRetryKept} onChanged={onKeptChange} onClose={() => closePane('margin')} {onKeepMark} {onReleaseMark} {onReleaseSource} userId={preferences.userId} onPopOut={(identity) => (popOut = identity)} />
		</aside>
		{/if}
	</div>

	{#if popOut}
	<PopOutReader
		identity={popOut}
		onClose={() => (popOut = null)}
		textSize={view.size}
		theme={view.theme}
		font={view.font === 'serif' ? 'serif' : 'sans'}
		onTextSize={(direction) => { void preferences.edit({ size: Math.max(15, Math.min(25, view.size + direction)) }); }}
		onTheme={(theme) => { void preferences.edit({ theme }); }}
		onFont={(font) => { void preferences.edit({ font }); }}
	/>
	{/if}

	<CommandPalette
		open={paletteOpen}
		notes={studyNotes}
		commands={[
			{ label: 'New note', hint: 'Command', run: createNote },
			{ label: libraryOpen ? 'Hide notes library' : 'Show notes library', hint: 'Panel', run: toggleLibrary },
			{ label: marginOpen ? 'Hide reference margin' : 'Show reference margin', hint: 'Panel', run: toggleMargin },
			...(preferences.ready ? [
				{ label: sourceMode ? 'Use Live Preview' : 'Show Markdown source', hint: 'Writing style', run: () => { void preferences.edit({ sourceMode: !sourceMode }); } },
				{ label: 'Theme: Paper', hint: 'Appearance', run: () => { void preferences.edit({ theme: 'light' }); } },
				{ label: 'Theme: Sepia', hint: 'Appearance', run: () => { void preferences.edit({ theme: 'sepia' }); } },
				{ label: 'Theme: Slate', hint: 'Appearance', run: () => { void preferences.edit({ theme: 'night' }); } }
			] : []),
			{ label: rendered ? 'Edit the note' : 'Read the note', hint: 'Command', run: () => (rendered = !rendered) }
		]}
		onClose={closePalette}
		onOpenNote={open}
	/>
</div>

<style>
	.writing-document { width: 100%; max-width: var(--notebook-page-width); margin-inline: auto; }
	.writing-document > h1 { margin: 0 0 24px; font: 600 clamp(27px, 2.6vw, 42px)/1.14 var(--notebook-writing-font); letter-spacing: -.025em; overflow-wrap: anywhere; }
	.writing-document .editable-title { font-family: var(--notebook-writing-font); }
	.library-note { padding-inline-end: 46px; }
	@media (hover: none), (pointer: coarse) {
		.reference-jump { width: 44px; height: 44px; top: 5px; }
		.library-note { padding-inline-end: 58px; }
	}
</style>
