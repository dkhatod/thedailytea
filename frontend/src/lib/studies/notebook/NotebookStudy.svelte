<script lang="ts">
	import { onMount, tick } from 'svelte';
	import ArticleReader from '../../reader/ArticleReader.svelte';
	import { segmentBlock, type Mark } from '../../reader/marks';
	import { article, initialMarks, studySources, type StudyMark } from './fixtures';
	import SourcesProperty from './SourcesProperty.svelte';
	import CaptureCard from './CaptureCard.svelte';
	import { initialNotes, searchNotes, matchesQuery, sameTitle, sourceNoteId, type StudyNote } from './model';
	import NoteText from './NoteText.svelte';
	import './study.css';

	const storageKey = 'tdt-study-notebook-v1';
	let notes = $state(initialNotes());
	let marks = $state(initialMarks());
	let activeId = $state(sourceNoteId);
	let reading = $state(true);
	let readerSourceId = $state('source-article');
	const readerScroll: Record<string, number> = {};
	let readerCursor: { noteId: string; start: number; end: number; scroll: number } | undefined;
	let readerFocusTarget: 'writing' | 'library' = 'writing';
	let hydrated = $state(false);
	let libraryOpen = $state(true);
	let referenceOpen = $state(true);
	let referenceId = $state<string | null>(null);
	let query = $state('');
	let tag = $state('');
	let filter = $state<'both' | 'highlights' | 'comments'>('both');
	let sourceFilter = $state('');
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
	const attachedSources = $derived(studySources.filter((s) => active.sources.includes(s.item.title!)));
	const visibleSources = $derived(attachedSources.filter((s) => !sourceFilter || s.id === sourceFilter));
	const related = $derived(notes.filter((n) => n.saved && n.id !== activeId && active.sources.some((s) => n.sources.includes(s))));
	const passage = $derived(marks.find((m) => referenceId === `passage-${m.id}`));
	const sourceEntry = $derived(studySources.find((s) => s.id === (passage?.sourceId ?? referenceId)) ?? studySources[0]);
	const source = $derived(sourceEntry.item);
	const readerSource = $derived(studySources.find((s) => s.id === readerSourceId)!);
	const readerMarks = $derived(marks.filter((m) => m.sourceId === readerSourceId));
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
				const legacy = data.version === undefined || data.version === 1;
				const validMarks = Array.isArray(data.marks) && data.marks.every((m: StudyMark) => m && typeof m.id === 'string' && typeof m.quote === 'string' && typeof m.colour === 'string' && (m.note === null || typeof m.note === 'string') && Number.isInteger(m.blockIndex) && Number.isInteger(m.startOffset) && Number.isInteger(m.endOffset) && ((legacy && m.sourceId === undefined) || studySources.some((s) => s.id === m.sourceId)));
				if ((!legacy && data.version !== 2) || !validNotes || !validMarks || !data.notes.some((n: StudyNote) => n.id === sourceNoteId) || new Set(data.notes.map((n: StudyNote) => n.id)).size !== data.notes.length || new Set(data.marks.map((m: Mark) => m.id)).size !== data.marks.length) throw new Error('Invalid study data');
				notes = data.notes;
				marks = data.marks.map((m: StudyMark) => ({ ...m, sourceId: m.sourceId ?? 'source-article' }));
				if (legacy && !marks.some((m) => m.sourceId === 'source-walk')) marks.push(...initialMarks().filter((m) => m.sourceId === 'source-walk'));
			}
		} catch {
			storageBlocked = true;
			notice = 'Stored study data could not be loaded. It has not been overwritten. Your work stays in this tab; download it before leaving.';
		}
		hydrated = true;
	});

	function persist(next = notes): boolean {
		if (storageBlocked) return false;
		try { localStorage.setItem(storageKey, JSON.stringify({ version: 2, notes: next, marks })); return true; }
		catch { notice = 'Browser storage is unavailable. Your work stays in this tab; download it before leaving.'; return false; }
	}
	async function closeReader() {
		readerScroll[readerSourceId] = document.querySelector<HTMLElement>('.article-surface')?.scrollTop ?? 0;
		reading = false; await tick();
		if (readerFocusTarget === 'library') document.querySelector<HTMLInputElement>('.library-panel input[type="search"]')?.focus({ preventScroll: true });
		else if (editor) {
			editor.focus({ preventScroll: true });
			if (readerCursor?.noteId === activeId) {
				editor.setSelectionRange(readerCursor.start, readerCursor.end);
				editor.scrollTop = readerCursor.scroll;
			}
		} else document.getElementById('writing-title')?.focus({ preventScroll: true });
	}
	async function readArticle(sourceId = readerSourceId, blockIndex?: number) {
		readerFocusTarget = 'writing';
		readerCursor = editor ? { noteId: activeId, start: editor.selectionStart, end: editor.selectionEnd, scroll: editor.scrollTop } : undefined;
		persist(); readerSourceId = sourceId; reading = true; await tick();
		const surface = document.querySelector<HTMLElement>('.article-surface');
		if (surface) surface.scrollTop = readerScroll[sourceId] ?? 0;
		if (blockIndex !== undefined) document.querySelector(`.article-surface [data-block-index="${blockIndex}"]`)?.scrollIntoView({ block: 'center' });
	}
	function changeSources(sources: string[]) {
		active.sources = sources;
		if (!attachedSources.some((s) => s.id === sourceFilter)) sourceFilter = '';
		persist();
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
		activeId = id; wiki = null; rendered = false; referenceId = null; sourceFilter = ''; filter = 'both';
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
	async function inspectMark(mark: StudyMark) {
		openReference(`passage-${mark.id}`); await tick();
		document.getElementById(`source-block-${mark.blockIndex}`)?.scrollIntoView({ block: 'center' });
	}
</script>

<svelte:head><title>Reader → notebook · Svelte study</title><meta name="robots" content="noindex, nofollow" /></svelte:head>

{#snippet readerTools(close: () => void)}
	<button class="reader-study-button" disabled={!hydrated} onclick={() => { readerFocusTarget = 'library'; libraryOpen = true; close(); }}>Library</button>
	<button class="reader-study-button primary" disabled={!hydrated} onclick={close}>Write</button>
{/snippet}

<div class="notebook-study" data-theme={theme} inert={reading} aria-hidden={reading}>
	<div class="study-ribbon"><span>INTERACTION STUDY</span><span>Fictional material · browser-local drafts · no account changes</span></div>
	<header class="notebook-bar">
		<button class="quiet" onclick={() => readArticle()}>← Read article</button>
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
				<h1 id="writing-title" tabindex="-1">{active.title}</h1>
				<div class="source-line">{#each active.sources as title (title)}{@const s = studySources.find((s) => s.item.title === title)}{#if s}<button aria-label="Read source beside note" onclick={() => openReference(s.id)}>↗ {title}</button>{:else}<span>{title}</span>{/if}{/each}</div>
				<details class="properties"><summary>Properties <span>{active.tags.map((t) => `#${t}`).join(' ')}</span></summary><p>Sources make their highlights and comments available beside your writing.</p><dl><dt>Sources</dt><dd><SourcesProperty sources={active.sources} onChange={changeSources} onOpen={openReference} /></dd><dt>Tags</dt><dd>{active.tags.join(', ') || 'None'}</dd></dl></details>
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
				{#if active.kept.length}
					<section class="kept-material" aria-label="Kept for this note"><p class="eyebrow">KEPT FOR THIS NOTE</p>
						{#each active.kept as id (id)}
							{@const mark = marks.find((m) => m.id === id)}
							{@const note = notes.find((n) => n.id === id)}
							{@const keptSource = studySources.find((s) => s.id === id)}
							{#if mark}<CaptureCard {mark} kept pinned onKeep={() => keep(id)} onInspect={() => inspectMark(mark)} onRead={() => readArticle(mark.sourceId, mark.blockIndex)} />
							{:else}<div><button onclick={() => openReference(id)}>{note?.title || keptSource?.item.title || 'Unavailable reference'}</button><button aria-label="Remove from references" onclick={() => keep(id)}>×</button></div>{/if}
						{/each}
					</section>
				{/if}
				{#if referenceNote}
					<div class="reference-actions"><button class="quiet" onclick={() => (referenceId = null)}>← Highlights & comments</button></div><div class="reference-document"><p class="eyebrow">{referenceNote.tags.includes('map') ? 'MAP OF THOUGHTS' : 'NOTE'} · OPEN</p><h3>{referenceNote.title}</h3><NoteText body={referenceNote.body || 'This source note has no writing yet.'} {notes} onOpen={openReference} /><div class="reference-bottom"><button class="quiet" onclick={() => keep(referenceNote.id)}>{active.kept.includes(referenceNote.id) ? 'Remove from references' : 'Keep for reference'}</button><button class="save-button" onclick={() => writeIn(referenceNote.id)}>Write in this note</button></div></div>
				{:else if studySources.some((s) => s.id === referenceId) || passage}
					<div class="reference-actions"><button class="quiet" onclick={() => (referenceId = null)}>← Highlights & comments</button><button class="quiet" onclick={() => readArticle(sourceEntry.id, passage?.blockIndex)}>Open in reader</button><button class="quiet" onclick={() => keep(sourceEntry.id)}>{active.kept.includes(sourceEntry.id) ? 'Unkeep source' : 'Keep source'}</button></div><article class="reference-document source-document"><p class="eyebrow">SOURCE · FICTIONAL SAMPLE</p><h3>{source.title}</h3><p class="source-meta">{source.source} · {source.byline}</p>{#each source.body ?? [] as block, i (i)}{#if 'text' in block}<p id="source-block-{i}">{#each segmentBlock(block.text, marks.filter((m) => m.sourceId === sourceEntry.id && m.blockIndex === i)) as segment, j (j)}{#if segment.markId}<mark>{segment.text}</mark>{:else}{segment.text}{/if}{/each}</p>{/if}{/each}</article>
				{:else}
					{#if attachedSources.length}
						<label class="reference-source-filter">Source<select aria-label="Filter references by source" bind:value={sourceFilter}><option value="">All sources ({attachedSources.length})</option>{#each attachedSources as s (s.id)}<option value={s.id}>{s.item.title}</option>{/each}</select></label>
						<div class="capture-filter" role="group" aria-label="Show highlights and comments">{#each ['both', 'highlights', 'comments'] as f (f)}<button aria-pressed={filter === f} onclick={() => (filter = f as typeof filter)}>{f === 'both' ? 'Both' : f === 'highlights' ? 'Highlights' : 'Comments'}</button>{/each}</div>
						<div class="capture-groups">
							{#each visibleSources as s (s.id)}
								{@const captures = marks.filter((m) => m.sourceId === s.id && (filter !== 'comments' || !!m.note))}
								<section class="capture-group" aria-label="References from {s.item.title}">
									<div class="capture-source"><p class="eyebrow">{s.item.source} · {captures.length} {filter === 'comments' ? 'COMMENT' : 'HIGHLIGHT'}{captures.length === 1 ? '' : 'S'}</p><h3>{s.item.title}</h3><button class="quiet" aria-label="Open {s.item.title} in reader" onclick={() => readArticle(s.id)}>Open in reader ↗</button></div>
									{#each captures as mark (mark.id)}<CaptureCard {mark} kept={active.kept.includes(mark.id)} showComment={filter !== 'highlights'} onKeep={() => keep(mark.id)} onInspect={() => inspectMark(mark)} onRead={() => readArticle(s.id, mark.blockIndex)} />{:else}<p class="empty-copy">No {filter === 'comments' ? 'comments' : 'highlights'} in this source yet. Add one in the reader.</p>{/each}
								</section>
							{/each}
						</div>
					{:else}<p class="empty-copy">Add a source in Properties to see its highlights and comments. Anything you explicitly kept stays here.</p>{/if}
				{/if}
			</aside>
		{/if}
	</div>
</div>

{#if reading}
	<ArticleReader item={readerSource.item} marks={readerMarks} textSize={size} {theme} {font} timezone="UTC" backLabel="Notebook" headerTools={readerTools} onClose={closeReader} onTextSize={(d) => (size = Math.max(15, Math.min(25, size + d)))} onTheme={(t) => (theme = t)} onFont={(f) => (font = f)} onCreate={async (mark) => { const saved = { ...mark, id: crypto.randomUUID(), sourceId: readerSourceId }; marks = [...marks, saved]; persist(); return saved; }} onNote={async (id, note) => { marks = marks.map((m) => m.id === id ? { ...m, note } : m); persist(); }} onDelete={async (id) => { if (referenceId === `passage-${id}`) referenceId = null; marks = marks.filter((m) => m.id !== id); notes = notes.map((n) => ({ ...n, kept: n.kept.filter((kept) => kept !== id) })); persist(); }} />
{/if}
