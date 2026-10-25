<script lang="ts">
	import { onMount, tick } from 'svelte';
	import ArticleReader from '../../reader/ArticleReader.svelte';
	import { segmentBlock, type Mark } from '../../reader/marks';
	import { article, walkingArticle, initialMarks } from './fixtures';
	import { initialNotes, searchNotes, matchesQuery, sameTitle, sourceNoteId, type StudyNote } from './model';
	import NoteText from './NoteText.svelte';
	import './study.css';

	const storageKey = 'tdt-study-notebook-v1';
	let notes = $state(initialNotes());
	let marks = $state(initialMarks());
	let activeId = $state(sourceNoteId);
	let reading = $state(true);
	let readerScroll = 0;
	let hydrated = $state(false);
	let libraryOpen = $state(true);
	let referenceOpen = $state(true);
	let referenceId = $state<string | null>(null);
	let query = $state('');
	let tag = $state('');
	let filter = $state<'both' | 'highlights' | 'comments'>('both');
	let notice = $state('');
	let storageBlocked = $state(false);
	let newNoteOpen = $state(false);
	let newTitle = $state('');
	let noteError = $state('');
	let rendered = $state(false);
	let editor = $state<HTMLTextAreaElement>();
	let wiki = $state<{ start: number; end: number; query: string; index: number } | null>(null);
	let theme = $state<'light' | 'sepia' | 'night'>('light');
	let font = $state<'serif' | 'sans'>('serif');
	let size = $state(19);
	let returnToId = $state<string | null>(null);
	// Command-only caret cache: intentionally not reactive or rendered.
	const cursors = new Map<string, { start: number; end: number; scroll: number }>();
	const active = $derived(notes.find((n) => n.id === activeId)!);
	const visibleNotes = $derived(searchNotes(notes, query).filter((n) => !tag || n.tags.includes(tag)));
	const suggestions = $derived.by(() => {
		if (!wiki) return [];
		const search = wiki.query;
		return notes.filter((n) => n.id !== activeId && (n.saved || n.id !== sourceNoteId || n.body.trim()) && matchesQuery(n, search)).slice(0, 6);
	});
	const referenceNote = $derived(notes.find((n) => n.id === referenceId));
	const drafts = $derived(notes.filter((n) => !n.saved && (n.id !== sourceNoteId || n.body.trim()) && matchesQuery(n, query) && (!tag || n.tags.includes(tag))));
	const existingTitle = $derived(notes.find((n) => sameTitle(n.title, newTitle)));
	const captures = $derived(marks.filter((m) => filter !== 'comments' || !!m.note));
	const related = $derived(notes.filter((n) => n.saved && n.id !== activeId && active.sources.some((s) => n.sources.includes(s))));
	const source = $derived(referenceId === 'source-walk' ? walkingArticle : article);
	const tags = $derived([...new Set(notes.filter((n) => n.saved).flatMap((n) => n.tags))]);

	onMount(() => {
		if (window.innerWidth < 1100) libraryOpen = false;
		if (window.innerWidth < 700) referenceOpen = false;
		try {
			const raw = localStorage.getItem(storageKey);
			if (raw) {
				const data = JSON.parse(raw);
				const strings = (a: unknown): a is string[] => Array.isArray(a) && a.every((v) => typeof v === 'string');
				const validNotes = Array.isArray(data.notes) && data.notes.every((n: StudyNote) => n && typeof n.id === 'string' && typeof n.title === 'string' && typeof n.body === 'string' && typeof n.saved === 'boolean' && strings(n.tags) && strings(n.sources) && strings(n.kept));
				const validMarks = Array.isArray(data.marks) && data.marks.every((m: Mark) => m && typeof m.id === 'string' && typeof m.quote === 'string' && typeof m.colour === 'string' && (m.note === null || typeof m.note === 'string') && Number.isInteger(m.blockIndex) && Number.isInteger(m.startOffset) && Number.isInteger(m.endOffset));
				if (!validNotes || !validMarks || !data.notes.some((n: StudyNote) => n.id === sourceNoteId) || new Set(data.notes.map((n: StudyNote) => n.id)).size !== data.notes.length) throw new Error('Invalid study data');
				notes = data.notes;
				marks = data.marks;
			}
		} catch {
			storageBlocked = true;
			notice = 'Stored study data could not be loaded. It has not been overwritten. Your work stays in this tab; download it before leaving.';
		}
		hydrated = true;
	});

	function persist(next = notes): boolean {
		if (storageBlocked) return false;
		try { localStorage.setItem(storageKey, JSON.stringify({ notes: next, marks })); return true; }
		catch { notice = 'Browser storage is unavailable. Your work stays in this tab; download it before leaving.'; return false; }
	}
	function closeReader() {
		readerScroll = document.querySelector<HTMLElement>('.article-surface')?.scrollTop ?? 0;
		reading = false;
	}
	async function readArticle() {
		persist(); reading = true; await tick();
		const surface = document.querySelector<HTMLElement>('.article-surface');
		if (surface) surface.scrollTop = readerScroll;
	}
	function save() {
		const next = notes.map((n) => n.id === activeId ? { ...n, saved: true } : n);
		if (activeId !== sourceNoteId && active.sources.includes(article.title!)) next.find((n) => n.id === sourceNoteId)!.saved = true;
		if (persist(next)) { notes = next; notice = 'Saved in this browser only — not to an account.'; }
	}
	function openReference(id: string) {
		referenceId = id; referenceOpen = true; wiki = null;
		if (window.innerWidth < 1100) libraryOpen = false;
	}
	function keep(id: string) {
		active.kept = active.kept.includes(id) ? active.kept.filter((v) => v !== id) : [...active.kept, id];
		persist();
	}
	async function writeIn(id: string) {
		if (editor) cursors.set(activeId, { start: editor.selectionStart, end: editor.selectionEnd, scroll: editor.scrollTop });
		returnToId = activeId;
		activeId = id; wiki = null; rendered = false; referenceId = null;
		if (window.innerWidth < 1100) referenceOpen = false;
		await tick();
		const cursor = cursors.get(id);
		editor?.focus();
		if (cursor && editor) { editor.setSelectionRange(cursor.start, cursor.end); editor.scrollTop = cursor.scroll; }
	}
	function input(event: Event) {
		const field = event.currentTarget as HTMLTextAreaElement;
		active.body = field.value;
		const before = field.value.slice(0, field.selectionStart);
		const match = /\[\[([^\]\n[]*)$/.exec(before);
		wiki = match ? { start: before.length - match[0].length, end: before.length, query: match[1], index: 0 } : null;
		persist();
	}
	async function insertLink(note: StudyNote) {
		if (!wiki) return;
		const end = wiki.end + (active.body.slice(wiki.end).startsWith(']]') ? 2 : 0);
		const text = `[[${note.title}]]`;
		const caret = wiki.start + text.length;
		active.body = active.body.slice(0, wiki.start) + text + active.body.slice(end);
		wiki = null; persist(); await tick(); editor?.focus(); editor?.setSelectionRange(caret, caret);
	}
	function editorKey(event: KeyboardEvent) {
		if (!wiki) return;
		if (event.key === 'Escape') { wiki = null; event.preventDefault(); }
		else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') { event.preventDefault(); wiki.index = Math.max(0, Math.min(suggestions.length - 1, wiki.index + (event.key === 'ArrowDown' ? 1 : -1))); }
		else if (event.key === 'Enter' && suggestions[wiki.index]) { event.preventDefault(); void insertLink(suggestions[wiki.index]); }
	}
	function createNote(event: SubmitEvent) {
		event.preventDefault();
		const title = newTitle.trim();
		if (!title || /[\]\n[]/.test(title)) { noteError = 'Use a title without brackets or new lines.'; return; }
		if (existingTitle) { noteError = 'A note with this title already exists. Choose another name or resume the existing note.'; return; }
		const id = crypto.randomUUID();
		notes.push({ id, title, body: '', sources: [...active.sources], tags: [], saved: false, kept: [] });
		newNoteOpen = false; newTitle = ''; noteError = ''; persist(); void writeIn(id);
	}
	function download() {
		const quote = (v: string) => JSON.stringify(v);
		const md = `---\ntitle: ${quote(active.title)}\nsources: ${JSON.stringify(active.sources)}\ntags: ${JSON.stringify(active.tags)}\n---\n\n${active.body}\n`;
		const url = URL.createObjectURL(new Blob([md], { type: 'text/markdown' }));
		const link = document.createElement('a'); link.href = url; link.download = `${active.title.replace(/[\\/:*?"<>|]/g, '-')}.md`; link.click(); URL.revokeObjectURL(url);
	}
	async function inspectMark(mark: Mark) {
		openReference(`passage-${mark.id}`); await tick();
		document.getElementById(`source-block-${mark.blockIndex}`)?.scrollIntoView({ block: 'center' });
	}
</script>

<svelte:head><title>Reader → notebook · Svelte study</title><meta name="robots" content="noindex, nofollow" /></svelte:head>

{#snippet readerTools(close: () => void)}
	<button class="reader-study-button" disabled={!hydrated} onclick={() => { libraryOpen = true; close(); }}>Library</button>
	<button class="reader-study-button primary" disabled={!hydrated} onclick={close}>Write</button>
{/snippet}

<div class="notebook-study" data-theme={theme} inert={reading} aria-hidden={reading}>
	<div class="study-ribbon"><span>INTERACTION STUDY</span><span>Fictional material · browser-local drafts · no account changes</span></div>
	<header class="notebook-bar">
		<button class="quiet" onclick={readArticle}>← Read article</button>
		<div class="bar-context"><span class="brand">The Daily Tea</span><span class="bar-divider">/</span><span>Notebook</span></div>
		<div class="bar-actions"><button class="quiet" aria-expanded={libraryOpen} onclick={() => (libraryOpen = !libraryOpen)}>Library</button><button class="quiet" aria-expanded={referenceOpen} onclick={() => (referenceOpen = !referenceOpen)}>References <span class="count">{active.kept.length}</span></button></div>
	</header>

	<div class={['notebook-workspace', { 'library-open': libraryOpen, 'references-open': referenceOpen }]}>
		{#if libraryOpen}
			<nav class="library-panel" aria-label="Note library">
				<div class="panel-heading"><div><p class="eyebrow">YOUR LIBRARY</p><h2>All notes <span>{searchNotes(notes, '').length}</span></h2></div><button class="icon-button" aria-label="Close library" onclick={() => (libraryOpen = false)}>×</button></div>
				<label class="search-field"><span class="sr-only">Search all notes</span><input type="search" bind:value={query} placeholder="Search thoughts, tags, sources…" autocomplete="off" /></label>
				<label class="tag-filter"><span>Subject</span><select bind:value={tag} aria-label="Filter notes by tag"><option value="">All subjects</option>{#each tags as t (t)}<option value={t}>{t}</option>{/each}</select></label>
				<button class="new-note" aria-label="New note" onclick={() => { newNoteOpen = !newNoteOpen; noteError = ''; }}>＋ New note</button>
				{#if newNoteOpen}<form class="create-note" onsubmit={createNote}><label>Note title<input bind:value={newTitle} maxlength="160" autocomplete="off" /></label><button type="submit">Create note</button>{#if noteError}<p role="alert">{noteError}</p>{#if existingTitle}<button type="button" onclick={() => { if (existingTitle) { newNoteOpen = false; void writeIn(existingTitle.id); } }}>Resume existing note</button>{/if}{/if}</form>{/if}
				{#if drafts.length}<div class="study-drafts"><p class="eyebrow">CONTINUE A DRAFT</p>{#each drafts as draft (draft.id)}<button onclick={() => writeIn(draft.id)} aria-label="Resume draft {draft.title}">{draft.title}</button>{/each}</div>{/if}
				<div class="library-list">
					{#each visibleNotes as note (note.id)}
						<button class={['library-note', { selected: referenceId === note.id }]} aria-label="Open {note.title}" onclick={() => openReference(note.id)}><span class="note-type">{note.id === sourceNoteId ? 'SOURCE NOTE' : note.tags.includes('map') ? 'MAP OF THOUGHTS' : 'NOTE'}</span><strong>{note.title}</strong><span class="note-excerpt">{note.body.replace(/[#>[\]]/g, '').slice(0, 85) || 'Your writing and connected thoughts.'}</span><span class="note-tags">{note.tags.map((t) => `#${t}`).join('  ')}</span></button>
					{:else}<p class="empty-copy">No notes match. Try another phrase or subject.</p>{/each}
				</div>
				<p class="library-foot">Across all articles. Opening a note leaves your writing in place.</p>
			</nav>
		{/if}

		<main class="writing-panel" id="writing-panel">
			<div class="writing-toolbar"><div><span class="status-dot"></span><span>{active.saved ? 'Saved sample · editable draft' : 'Draft · not in library'}</span></div><button class="save-button" onclick={save} disabled={!active.body.trim()}>Save note</button></div>
			<div class="writing-scroll">
				{#if returnToId && returnToId !== activeId}<button class="return-note" onclick={() => { if (returnToId) void writeIn(returnToId); }}>← Return to previous writing</button>{/if}
				<p class="eyebrow">{activeId === sourceNoteId ? 'SOURCE NOTE' : active.tags.includes('map') ? 'MAP OF THOUGHTS' : 'YOUR NOTE'}</p>
				<h1>{active.title}</h1>
				<div class="source-line">{#each active.sources as s (s)}<button aria-label="Read source beside note" onclick={() => openReference(s === walkingArticle.title ? 'source-walk' : 'source-article')}>↗ {s === article.title ? `${article.source} · Source article` : s}</button>{/each}</div>
				<details class="properties"><summary>Properties <span>{active.tags.map((t) => `#${t}`).join(' ')}</span></summary><p>Portable defaults for this study; custom templates come later.</p><dl><dt>Sources</dt><dd>{active.sources.join(', ') || 'None'}</dd><dt>Tags</dt><dd>{active.tags.join(', ') || 'None'}</dd></dl></details>
				<div class="editor-mode"><span>{rendered ? 'Read note' : 'Markdown source · editor not selected'}</span><button class="quiet" onclick={() => { rendered = !rendered; wiki = null; }}>{rendered ? 'Edit Markdown' : 'Read note'}</button></div>
				<div class="editor-frame">
					{#if rendered}<NoteText body={active.body || 'Your thoughts will appear here.'} {notes} onOpen={openReference} />
					{:else}<textarea bind:this={editor} aria-label="Markdown note" value={active.body} oninput={input} onkeydown={editorKey} spellcheck="true" placeholder={'What are you thinking?\n\nKeep a comment beside you, follow a connection, or simply begin. Type [[ to find another note.'}></textarea>{/if}
					{#if wiki}<div class="wiki-picker" aria-label="Link a note"><p class="eyebrow">LINK A NOTE <span>↑ ↓ to choose · Enter to link · Esc to close</span></p>{#each suggestions as note, i (note.id)}<button class={{ chosen: i === wiki.index }} aria-label="Link {note.title}" onclick={() => insertLink(note)}>{note.title}<span>{note.saved ? note.tags.map((t) => `#${t}`).join(' ') : 'Draft — not yet in library'}</span></button>{:else}<p>No matching notes. Create one from the library.</p>{/each}</div>{/if}
				</div>
				{#if related.length}<section class="connected"><p class="eyebrow">THOUGHTS FROM THIS SOURCE <span>Matched by source property</span></p>{#each related as note (note.id)}<button onclick={() => openReference(note.id)}>{note.title}<span>↗</span></button>{/each}</section>{/if}
			</div>
			<footer class="writing-footer"><span>{notice || 'Draft kept in this browser as you type.'}</span><button class="quiet" onclick={download}>Download .md</button></footer>
		</main>

		{#if referenceOpen}
			<aside class="reference-panel" role="region" aria-label="Reference material">
				<div class="panel-heading"><div><p class="eyebrow">BESIDE YOUR WRITING</p><h2>References <span>{active.kept.length || ''}</span></h2></div><button class="icon-button" aria-label="Close references" onclick={() => (referenceOpen = false)}>×</button></div>
				{#if active.kept.length}<div class="kept-material"><p class="eyebrow">KEPT FOR THIS NOTE</p>{#each active.kept as id (id)}{@const mark = marks.find((m) => m.id === id)}{@const note = notes.find((n) => n.id === id)}<div><button onclick={() => mark ? inspectMark(mark) : openReference(id)}>{mark ? mark.note || mark.quote : note?.title || 'Source article'}</button><button aria-label="Remove from references" onclick={() => keep(id)}>×</button></div>{/each}</div>{/if}
				{#if referenceNote}
					<div class="reference-actions"><button class="quiet" onclick={() => (referenceId = null)}>← Highlights & comments</button></div><div class="reference-document"><p class="eyebrow">{referenceNote.tags.includes('map') ? 'MAP OF THOUGHTS' : 'NOTE'} · OPEN</p><h3>{referenceNote.title}</h3><NoteText body={referenceNote.body || 'This source note has no writing yet.'} {notes} onOpen={openReference} /><div class="reference-bottom"><button class="quiet" onclick={() => keep(referenceNote.id)}>{active.kept.includes(referenceNote.id) ? 'Remove from references' : 'Keep for reference'}</button><button class="save-button" onclick={() => writeIn(referenceNote.id)}>Write in this note</button></div></div>
				{:else if referenceId?.startsWith('source-') || referenceId?.startsWith('passage-')}
					<div class="reference-actions"><button class="quiet" onclick={() => (referenceId = null)}>← Highlights & comments</button><button class="quiet" onclick={() => keep(referenceId!.startsWith('source-') ? referenceId! : 'source-article')}>Keep source</button></div><article class="reference-document source-document"><p class="eyebrow">SOURCE · FICTIONAL SAMPLE</p><h3>{source.title}</h3><p class="source-meta">{source.source} · {source.byline}</p>{#each source.body ?? [] as block, i (i)}{#if 'text' in block}<p id="source-block-{i}">{#each segmentBlock(block.text, source === article ? marks.filter((m) => m.blockIndex === i) : []) as segment, j (j)}{#if segment.markId}<mark>{segment.text}</mark>{:else}{segment.text}{/if}{/each}</p>{/if}{/each}</article>
				{:else}
					<div class="capture-source"><p class="eyebrow">CURRENT ARTICLE</p><h3>{article.title}</h3><button class="quiet" onclick={() => openReference('source-article')}>Read source beside note</button></div>
					<div class="capture-filter" role="group" aria-label="Show highlights and comments">{#each ['both', 'highlights', 'comments'] as f (f)}<button aria-pressed={filter === f} onclick={() => (filter = f as typeof filter)}>{f === 'both' ? 'Both' : f === 'highlights' ? 'Highlights' : 'Comments'}</button>{/each}</div>
					<div class="capture-list">{#each captures as mark (mark.id)}<article class="capture" data-testid="capture">{#if filter !== 'comments'}<button class="capture-quote" onclick={() => inspectMark(mark)}>“{mark.quote}”</button>{/if}{#if mark.note && filter !== 'highlights'}<p>{mark.note}</p>{/if}<div class="capture-actions"><button class={{ kept: active.kept.includes(mark.id) }} onclick={() => keep(mark.id)}>{active.kept.includes(mark.id) ? 'Kept for reference ✓' : 'Keep for reference'}</button><button onclick={() => inspectMark(mark)}>Source ↗</button></div></article>{:else}<p class="empty-copy">No comments yet. Add one while reading.</p>{/each}</div>
				{/if}
			</aside>
		{/if}
	</div>
</div>

{#if reading}
	<ArticleReader item={article} {marks} textSize={size} {theme} {font} timezone="UTC" backLabel="Notebook" headerTools={readerTools} onClose={closeReader} onTextSize={(d) => (size = Math.max(15, Math.min(25, size + d)))} onTheme={(t) => (theme = t)} onFont={(f) => (font = f)} onCreate={async (mark) => { const saved = { ...mark, id: crypto.randomUUID() }; marks = [...marks, saved]; persist(); return saved; }} onNote={async (id, note) => { marks = marks.map((m) => m.id === id ? { ...m, note } : m); persist(); }} onDelete={async (id) => { marks = marks.filter((m) => m.id !== id); notes = notes.map((n) => ({ ...n, kept: n.kept.filter((kept) => kept !== id) })); persist(); }} />
{/if}
