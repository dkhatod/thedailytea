<script lang="ts">
	import { tick } from 'svelte';
	import type { StudyNote } from './model';
	import { queryError, searchNotes } from './model';

	interface Props {
		notes: StudyNote[];
		activeId: string;
		matchingNotes: StudyNote[];
		query: string;
		sortBy: 'edited' | 'title' | 'created';
		inert?: boolean;
		onOpen: (id: string, event?: MouseEvent) => void;
		onContext: (event: MouseEvent, id: string) => void;
		onOpenReference: (id: string) => void;
		onNew: () => void;
		onClose: () => void;
	}

	let { notes, activeId, matchingNotes, query = $bindable(), sortBy = $bindable(), inert, onOpen, onContext, onOpenReference, onNew, onClose }: Props = $props();

	let searchFocused = $state(false);
	let searchInput = $state<HTMLInputElement>();
	const propertyNames = $derived([...new Set(notes.flatMap((n) => (n.properties ?? []).map((p) => p.name)))].sort());
	const visibleNotes = $derived(matchingNotes.slice(0, 50));
	const totalNotes = $derived(searchNotes(notes, '').length);
	const tagHint = $derived(/#([^\s#]*)$/.exec(query));
	const tagSuggestions = $derived(
		tagHint
			? [...new Set(notes.filter((n) => n.saved).flatMap((n) => n.tags))].filter((tag) => tag.toLocaleLowerCase().startsWith(tagHint[1].toLocaleLowerCase())).sort().slice(0, 6)
			: []
	);
	function insertBracketPair() {
		const start = searchInput?.selectionStart ?? query.length;
		const end = searchInput?.selectionEnd ?? start;
		query = `${query.slice(0, start)}[]${query.slice(end)}`;
		void tick().then(() => { searchInput?.focus(); searchInput?.setSelectionRange(start + 1, start + 1); });
	}
	function completeProperty(name: string) {
		query = query.replace(/\[[^\]:]*\]$/, `[${name}:]`);
		void tick().then(() => searchInput?.focus());
	}
</script>

<nav class="library-panel" aria-label="Note library" {inert}>
	<div class="panel-heading">
		<div><h2>All notes <span>{totalNotes}</span></h2></div>
		<button class="icon-button" aria-label="Close library" onclick={onClose}>×</button>
	</div>
	<div class="search-area" onfocusin={() => (searchFocused = true)} onfocusout={(event) => { if (!(event.currentTarget as HTMLElement).contains(event.relatedTarget as Node)) searchFocused = false; }}>
		<div class="search-row">
			<label class="search-field"><span class="sr-only">Search all notes</span><input type="search" bind:this={searchInput} bind:value={query} placeholder="Search notes…" autocomplete="off" onkeydown={(event) => { if (event.key === '[') { event.preventDefault(); insertBracketPair(); } }} /><kbd>⌘K</kbd></label>
		</div>
		{#if searchFocused && !query.trim()}
			<div class="search-hints" aria-label="Search syntax">
				<p class="search-hints-title">Search by field</p>
				<button type="button" onclick={() => (query = `${query}title:`)}><strong>title:</strong><span>Match the note name</span></button>
				<button type="button" onclick={() => (query = `${query}tag:`)}><strong>tag:</strong><span>Match an exact tag</span></button>
				<button type="button" onclick={insertBracketPair}><strong>[property]</strong><span>Match a property name</span></button>
				<button type="button" onclick={insertBracketPair}><strong>[property:value]</strong><span>Match a property value</span></button>
				{#if /\[[^\]:]*$/.test(query) && propertyNames.length}
					<div class="property-hints" role="group" aria-label="Property names">{#each propertyNames.slice(0, 6) as name (name)}<button type="button" onclick={() => completeProperty(name)}>{name}</button>{/each}</div>
				{/if}
				<p class="search-hints-note">Type # to see your tags.</p>
			</div>
		{/if}
	</div>
	{#if tagHint && tagSuggestions.length}
		<div class="tag-hints" role="group" aria-label="Matching tags">{#each tagSuggestions as tag (tag)}<button onclick={() => (query = query.replace(/#[^\s#]*$/, `tag:${tag} `))}>#{tag}</button>{/each}</div>
	{/if}
	{#if queryError(query)}<p class="search-error" role="alert">{queryError(query)}</p>{/if}
	<div class="library-meta">
		<span role="status">{visibleNotes.length} of {matchingNotes.length}</span>
		<label class="library-sort"><span class="sr-only">Sort notes</span>
			<select bind:value={sortBy}>
				<option value="edited">Last edited</option>
				<option value="created">Newest</option>
				<option value="title">Title</option>
			</select>
		</label>
	</div>
	<button class="new-note" aria-label="New note" onclick={onNew}>＋ New note</button>
	<div class="library-list">
		{#each visibleNotes as note (note.id)}
			<div class={['library-row', { selected: activeId === note.id }]} role="presentation" oncontextmenu={(event) => onContext(event, note.id)}>
				<button data-note-id={note.id} class="library-note" aria-label="Open {note.title}" onclick={(event) => onOpen(note.id, event)}>
{#if note.articleId}<span class="note-kind">Article note</span>{:else if note.tags.includes('map')}<span class="note-kind">Map</span>{/if}
<strong>{note.title}</strong>
<span class="note-excerpt">{note.body.replace(/[#>[\]]/g, '').slice(0, 85) || 'Your writing and connected thoughts.'}</span>
{#if note.tags.length}<span class="note-tags">{note.tags.map((t) => `#${t}`).join('  ')}</span>{/if}
				</button>
				<button class="reference-jump" aria-label="Read {note.title} in the margin" title="Open as a reference" onclick={() => onOpenReference(note.id)}>
					<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16v14H4zM15 5v14" /></svg>
				</button>
			</div>
		{:else}<p class="empty-copy">No notes match. Try another phrase or tag.</p>{/each}
	</div>
	{#if matchingNotes.length > 50}<p class="empty-copy">Showing 50 of {matchingNotes.length}. Narrow your search to find another note.</p>{/if}
</nav>
