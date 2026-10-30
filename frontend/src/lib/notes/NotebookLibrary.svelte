<script lang="ts">
	import { tick } from 'svelte';
	import { queryError, searchNotes, type StudyNote } from '../studies/notebook/model';
	import type { NoteDraft } from './syncQueue';

	interface Props {
		notes: NoteDraft[];
		studyNotes: StudyNote[];
		activeKey: string | null;
		allTags: string[];
		open: boolean;
		inert: boolean;
		loading: boolean;
		actionProblem: string;
		menuKey: string | null;
		sortBy: 'edited' | 'created' | 'title';
		onClose: () => void;
		onCreate: () => void;
		onOpen: (key: string) => void;
		onReadReference: (key: string) => void;
		onContextMenu: (event: MouseEvent, key: string) => void;
		isPointerSelecting: () => boolean;
		/** Warm a note's kept material before the reader opens it. */
		onPrefetch?: (id: string | null) => void;
	}

	let { notes, studyNotes, activeKey, allTags, open, inert, loading, actionProblem, menuKey,
		sortBy = $bindable(), onClose, onCreate, onOpen, onReadReference, onContextMenu,
		isPointerSelecting, onPrefetch }: Props = $props();

	let query = $state('');
	let searchInput = $state<HTMLInputElement>();
	let searchFocused = $state(false);
	let searchArea = $state<HTMLDivElement>();

	// Prefetch on intent, not on every pointer move: a short rest over a row warms
	// it, and leaving cancels. Keyboard focus prefetches at once.
	let prefetchTimer: ReturnType<typeof setTimeout> | undefined;
	function prefetchSoon(id: string | null): void {
		if (!id) return;
		clearTimeout(prefetchTimer);
		prefetchTimer = setTimeout(() => onPrefetch?.(id), 150);
	}
	function cancelPrefetch(): void {
		clearTimeout(prefetchTimer);
	}
	$effect(() => () => clearTimeout(prefetchTimer));

	const searchProblem = $derived(query.trim() ? queryError(query) : '');

	/**
	 * The library list: the study's own query language (`title:`, `tag:`,
	 * `[property:value]`), run over the study's shape and mapped back to product notes
	 * by key. One matcher, so the library and the palette cannot disagree.
	 * Sort server timestamps and optimistic edits alike, so order stays live.
	 */
	const matched = $derived.by(() => {
		let list = notes;
		if (query.trim()) {
			const hit = new Set(searchNotes(studyNotes, query).map((note) => note.id));
			list = list.filter((note) => hit.has(note.key));
		}
		if (sortBy === 'title') return [...list].sort((a, b) => a.title.localeCompare(b.title));
		if (sortBy === 'created') return [...list].sort((a, b) => (Date.parse(b.createdAt ?? '') || 0) - (Date.parse(a.createdAt ?? '') || 0));
		return [...list].sort((a, b) => (Date.parse(b.updatedAt ?? '') || 0) - (Date.parse(a.updatedAt ?? '') || 0));
	});
	let visibleLimit = $state(50);
	const visible = $derived(matched.slice(0, visibleLimit));
	const propertyNames = $derived(
		[...new Set(notes.flatMap((note) => note.properties.map((property) => (typeof property.name === 'string' ? property.name : '')).filter((name) => name)))].sort()
	);
	const tagHint = $derived(/#([^\s#]*)$/.exec(query));
	const tagSuggestions = $derived(tagHint ? allTags.filter((tag) => tag.toLocaleLowerCase().startsWith(tagHint[1].toLocaleLowerCase())).slice(0, 6) : []);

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

	function insertBracketPair(): void {
		const start = searchInput?.selectionStart ?? query.length;
		const end = searchInput?.selectionEnd ?? start;
		query = `${query.slice(0, start)}[]${query.slice(end)}`;
		void tick().then(() => { searchInput?.focus(); searchInput?.setSelectionRange(start + 1, start + 1); });
	}
	function completeProperty(name: string): void {
		query = query.replace(/\[[^\]:]*\]?$/, `[${name}:]`);
		const caret = query.length - 1;
		void tick().then(() => { searchInput?.focus(); searchInput?.setSelectionRange(caret, caret); });
	}
	export function focusSearch(): void {
		searchInput?.focus();
	}

	/** Insert a system query (e.g. `kept:<mark>`) and focus it, so the magnifier on a
	 *  comment shows the notes that pinned the same passage. */
	export function searchFor(markId: string): void {
		query = `kept:${markId}`;
		visibleLimit = 50;
		void tick().then(() => searchInput?.focus());
	}

	export function settleSearchFocus(): void {
		if (!searchArea?.contains(document.activeElement)) searchFocused = false;
	}
</script>

{#if open}
		<nav class="library-panel" aria-label="Note library" inert={inert}>
			<div class="panel-heading">
				<div>
					<h2>All notes <span>{notes.length}</span></h2>
				</div>
				<button class="icon-button" aria-label="Close library" onclick={() => onClose()}>×</button>
			</div>
			<div class="search-area" bind:this={searchArea} onfocusin={() => (searchFocused = true)} onfocusout={(event) => { if (!isPointerSelecting() && !searchArea?.contains(event.relatedTarget as Node)) searchFocused = false; }}>
				<div class="search-row">
					<label class="search-field">
						<span class="sr-only">Search all notes</span>
						<input type="search" bind:this={searchInput} bind:value={query} placeholder="Search notes…" autocomplete="off" onkeydown={(event) => { if (event.key === '[') { event.preventDefault(); insertBracketPair(); } }} />
						<kbd>⌘K</kbd>
					</label>
				</div>
				{#if searchFocused && !query.trim()}
					<div class="search-hints" role="group" aria-label="Search syntax">
						<p class="search-hints-title">Search by field</p>
						<button type="button" onclick={() => (query = `${query}title:`)}><strong>title:</strong><span>Match the note name</span></button>
						<button type="button" onclick={() => (query = `${query}tag:`)}><strong>tag:</strong><span>Match an exact tag</span></button>
						<button type="button" onclick={insertBracketPair}><strong>[property]</strong><span>Match a property name</span></button>
						<button type="button" onclick={insertBracketPair}><strong>[property:value]</strong><span>Match a property value</span></button>
						<p class="search-hints-note">Type # to see your tags.</p>
					</div>
				{/if}
			{#if searchFocused && /\[[^\]:]*\]?$/.test(query) && propertyNames.length}
				<div class="property-hints" role="group" aria-label="Property names">{#each propertyNames.slice(0, 6) as name (name)}<button type="button" onclick={() => completeProperty(name)}>{name}</button>{/each}</div>
			{/if}
			{#if tagHint && tagSuggestions.length}
				<div class="tag-hints" role="group" aria-label="Matching tags">{#each tagSuggestions as tag (tag)}<button onclick={() => (query = query.replace(/#[^\s#]*$/, `tag:${/[\s\[\]]/.test(tag) ? `"${tag}"` : tag} `))}>#{tag}</button>{/each}</div>
			{/if}
			</div>
			{#if searchProblem}
				<p class="search-error" role="alert">{searchProblem}</p>
			{/if}
			<div class="library-meta">
				<span role="status">{visible.length} of {matched.length}</span>
				<label class="library-sort"><span class="sr-only">Sort notes</span>
					<select bind:value={sortBy}>
						<option value="edited">Last edited</option>
						<option value="created">Newest</option>
						<option value="title">Title</option>
					</select>
				</label>
			</div>
			{#if actionProblem}<p class="search-error" role="alert">{actionProblem}</p>{/if}
			<button class="new-note" aria-label="New note" onclick={() => onCreate()}>＋ New note</button>
			<div class="library-list">
				{#each visible as note (note.key)}
					<div class="library-row" class:selected={note.key === activeKey} role="presentation" oncontextmenu={(event) => onContextMenu(event, note.key)}>
						<button
							class="library-note"
							aria-label="Open {note.title || 'Untitled note'}"
							onpointerenter={() => prefetchSoon(note.id)}
							onpointerleave={cancelPrefetch}
							onfocus={() => onPrefetch?.(note.id)}
							onclick={() => onOpen(note.key)}
						>
							<strong>{note.title || 'Untitled note'}</strong>
							<span class="note-excerpt">{excerpt(note.body)}</span>
							{#if chips(note).length}
								<span class="note-tags">{chips(note).join('  ')}</span>
							{/if}
						</button>
						<button class="reference-jump note-actions" aria-label="Actions for {note.title || 'Untitled note'}" aria-haspopup="menu" aria-expanded={menuKey === note.key} onclick={(event) => void onContextMenu(event, note.key)}>⋯</button>
						<button class="reference-jump" aria-label="Read {note.title || 'Untitled note'} in the margin" title="Read in the margin" onclick={() => onReadReference(note.key)}>
							<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16v14H4zM15 5v14" /></svg>
						</button>
					</div>
				{:else}
					<p class="empty-copy">
						{loading ? 'Loading…' : query ? 'No notes match. Try another phrase or tag.' : 'No notes yet.'}
					</p>
				{/each}
			</div>
			{#if matched.length > visibleLimit}
				<button class="new-note" aria-label="Show more notes" onclick={() => (visibleLimit += 50)}>Show more · {matched.length - visibleLimit} remaining</button>
			{/if}
		</nav>
{/if}

<style>
	:global(.notebook-study) .library-row .library-note { padding-inline-end: 80px; }
	.reference-jump.note-actions { right: 39px; font: 18px/1 system-ui, sans-serif; }
	.property-hints { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 8px; }
	.property-hints button { padding: 4px 8px; border: 1px solid var(--n-line); border-radius: 6px; background: var(--n-note); color: var(--n-fg); font: 11px/1.4 system-ui, sans-serif; }
	@media (hover: none), (pointer: coarse) {
		.reference-jump { width: 44px; height: 44px; top: 5px; }
		:global(.notebook-study) .library-row .library-note { padding-inline-end: 106px; }
		.reference-jump.note-actions { right: 53px; }
		.search-area button, .search-field input, .library-sort select, .new-note { min-width: 44px; min-height: 44px; }
		.library-sort select { height: 44px; }
	}
</style>
