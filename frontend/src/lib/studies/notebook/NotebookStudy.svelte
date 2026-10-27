<script lang="ts">
	import { onMount, tick } from 'svelte';
	import ArticleReader from '../../reader/ArticleReader.svelte';
	import { type Mark } from '../../reader/marks';
	import { initialMarks, studySources, type StudyMark } from './fixtures';
	import PropertiesEditor from './PropertiesEditor.svelte';
	import NoteEditor from './NoteEditor.svelte';
	import type { NoteEditorHandle } from './editorTypes';
	import CaptureCard from './CaptureCard.svelte';
	import MarksList from './MarksList.svelte';
	import SourceReader from './SourceReader.svelte';
	import { findMerge, forget, markCounts, mergeMark, park, parkedIds, pin, validParking } from './annotations';
	import { initialNotes, sameTitle, searchNotes, matchesQuery, queryError, rankForLink, sourceNoteId, type StudyNote } from './model';
	import NoteText from './NoteText.svelte';
	import CommandPalette from './CommandPalette.svelte';
	import './study.css';

	const storageKey = 'tdt-study-notebook-v1';
	let notes = $state(initialNotes());
	let marks = $state(initialMarks());
	let activeId = $state(sourceNoteId);
	/** Open notes as rail workspaces. The last one stays open. */
	let openIds = $state<string[]>([sourceNoteId]);
	let reading = $state(true);
	let readerSourceId = $state('source-article');
	let readerFromNotebook = $state(false);
	let sourceMode = $state(false);
	let marginWidth = $state(380);
	let lastEdited = $state<Record<string, string>>({});
	let focusEditorOnReady = false;
	const readerScroll: Record<string, number> = {};
	let readerCursor: { noteId: string; start: number; end: number; scroll: number } | undefined;
	let readerFocusTarget: 'writing' | 'library' = 'writing';
	let hydrated = $state(false);
	let libraryOpen = $state(true);
	let marginOpen = $state(true);
	/** One margin, three kinds of context. It is not a route. */
	let marginTab = $state<'marks' | 'sources' | 'links'>('marks');
	let splitSourceId = $state('source-article');
	let referenceId = $state<string | null>(null);
	let query = $state('');
	let sortBy = $state<'edited' | 'title' | 'created'>('edited');
	let searchFocused = $state(false);
	let searchInput = $state<HTMLInputElement>();
	const propertyNames = $derived([...new Set(notes.flatMap((n) => (n.properties ?? []).map((p) => p.name)))].sort());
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
	let markFilter = $state<'all' | 'commented' | 'plain'>('all');
	let notice = $state('');
	let storageBlocked = $state(false);
	const savingOptions: [boolean, string][] = [[true, 'On save'], [false, 'Manual']];
	let noteError = $state('');
	let vaultStatus = $state('');
	let contextMenu = $state<{ x: number; y: number; id: string } | null>(null);
	let vaultChanges = $state<{ id: string; title: string; path: string; content: string }[]>([]);
	let writeOnSave = $state(true);
	let vaultTimer: ReturnType<typeof setTimeout> | undefined;
	let rendered = $state(false);
	let editor = $state<NoteEditorHandle>();
	let wiki = $state<{ start: number; end: number; query: string; index: number } | null>(null);
	let wikiAt = $state<{ left: number; top: number } | null>(null);
	let theme = $state<'light' | 'sepia' | 'night'>('light');
	let font = $state<'serif' | 'sans'>('serif');
	let size = $state(19);
	let intensity = $state<'quiet' | 'balanced' | 'visible'>('quiet');
	let density = $state<'comfortable' | 'compact'>('comfortable');
	let returnToId = $state<string | null>(null);
	let viewMenu = $state<HTMLDetailsElement>();
	let paletteOpen = $state(false);
	let paletteMode = $state<'all' | 'notes'>('all');
	let dragId = $state<string | null>(null);
	let dragKeep = $state<string | null>(null);
	let historyIds = $state<string[]>([sourceNoteId]);
	let historyAt = $state(0);
	const canGoBack = $derived(historyAt > 0);
	const canGoForward = $derived(historyAt < historyIds.length - 1);
	/** Settings stay open while you compare options; a click outside dismisses them. */
	function chooseInView(pick: () => void) {
		pick();
	}
	function closeViewMenu(event: PointerEvent) {
		if (!viewMenu?.open) return;
		if (event.target instanceof Node && viewMenu.contains(event.target)) return;
		viewMenu.open = false;
	}
	// Command-only caret cache: intentionally not reactive or rendered.
	const cursors = new Map<string, { start: number; end: number; scroll: number }>();
	let deletedKeeps: { markId: string; noteIds: string[] } | undefined;
	const active = $derived(notes.find((n) => n.id === activeId)!);
	/** A note counts as started once it is saved; opening one must not gate the margin. */
	/**
	 * Only the untouched article placeholder waits for a source. A new note is a
	 * draft you can write in before it is saved — which matters most when browser
	 * storage is denied and nothing can be saved at all.
	 */
	const awaitingSource = $derived(!active.saved && active.id === sourceNoteId && !active.body.trim());
	let titleDraft = $derived(active.title);
	const matchingNotes = $derived(
		searchNotes(notes, query).sort((a, b) => {
			if (sortBy === 'title') return a.title.localeCompare(b.title);
			if (sortBy === 'created') return (Date.parse(b.createdAt ?? '') || 0) - (Date.parse(a.createdAt ?? '') || 0);
			return (Date.parse(b.updatedAt ?? '') || 0) - (Date.parse(a.updatedAt ?? '') || 0);
		})
	);
	const visibleNotes = $derived(matchingNotes.slice(0, 50));
	const tagHint = $derived(/#([^\s#]*)$/.exec(query));
	const tagSuggestions = $derived(
		tagHint
			? [...new Set(notes.filter((n) => n.saved).flatMap((n) => n.tags))].filter((tag) => tag.toLocaleLowerCase().startsWith(tagHint[1].toLocaleLowerCase())).sort().slice(0, 6)
			: []
	);
	const suggestions = $derived.by(() => {
		if (!wiki) return [];
		const search = wiki.query;
		const candidates = notes.filter((n) => n.id !== activeId && (n.saved || n.id !== sourceNoteId || n.body.trim()));
		return rankForLink(candidates, search, 3);
	});
	const referenceNote = $derived(notes.find((n) => n.id === referenceId));
	const attachedSources = $derived(studySources.filter((s) => active.sources.includes(s.item.title!)));
	const related = $derived(notes.filter((n) => n.saved && n.id !== activeId && active.sources.some((s) => n.sources.includes(s))));
	const backlinks = $derived(
		notes.filter(
			(n) =>
				n.saved &&
				n.id !== activeId &&
				[...n.body.matchAll(/\[\[([^\]\n]+)\]\]/g)].some((match) => sameTitle(match[1].split('|')[0], active.title))
		)
	);
	const splitSource = $derived(studySources.find((s) => s.id === splitSourceId) ?? studySources[0]);
	const splitMarks = $derived(marks.filter((m) => m.sourceId === splitSourceId));
	const readerSource = $derived(studySources.find((s) => s.id === readerSourceId)!);
	const readerMarks = $derived(marks.filter((m) => m.sourceId === readerSourceId));
	const attached = $derived(attachedSources.map((s) => ({ id: s.id, title: s.item.title!, publication: s.item.source })));
	/**
	 * Comments are about the reading, so they are shown even when the note has no
	 * source of its own: the margin falls back to the article you are reading
	 * beside. A note with nothing to show is the exception, not the default.
	 */
	const commentSources = $derived(
		attached.length ? attached : [{ id: splitSource.id, title: splitSource.item.title!, publication: splitSource.item.source ?? '' }]
	);
	const allTags = $derived([...new Set(notes.filter((n) => n.saved).flatMap((n) => n.tags))]);
	const parkedMarkIds = $derived(parkedIds(active));
	/** The badge counts what the list shows, not what the note happens to attach. */
	const shownMarks = $derived(marks.filter((mark) => commentSources.some((source) => source.id === mark.sourceId)));
	const counts = $derived(markCounts(shownMarks));
	/** A total and a subset, never two numbers to add. */
	const countsText = $derived(
		`${counts.total} ${counts.total === 1 ? 'mark' : 'marks'}${counts.commented ? ` · ${counts.commented} with comments` : ''}`
	);

	onMount(() => {
		if (window.innerWidth < 1100) libraryOpen = false;
		if (window.innerWidth < 760) marginOpen = false;
		try {
			sourceMode = localStorage.getItem('tdt-study-writing-style') === 'source';
			const savedDensity = localStorage.getItem('tdt-study-density');
			if (savedDensity === 'compact' || savedDensity === 'comfortable') density = savedDensity;
			const savedIntensity = localStorage.getItem('tdt-study-intensity');
			if (savedIntensity === 'quiet' || savedIntensity === 'balanced' || savedIntensity === 'visible') intensity = savedIntensity;
			const raw = localStorage.getItem(storageKey);
			if (raw) {
				const data = JSON.parse(raw);
				const strings = (a: unknown): a is string[] => Array.isArray(a) && a.every((v) => typeof v === 'string');
				const validNotes = Array.isArray(data.notes) && data.notes.every((n: StudyNote) => {
					return n && typeof n.id === 'string' && typeof n.title === 'string' && typeof n.body === 'string' && typeof n.saved === 'boolean' && strings(n.tags) && strings(n.sources) && strings(n.kept) && validParking(n) && (n.properties === undefined || (Array.isArray(n.properties) && n.properties.every((p) => p && typeof p.id === 'string' && typeof p.name === 'string' && typeof p.value === 'string' && ['text', 'list', 'number', 'checkbox', 'date', 'datetime'].includes(p.type)))) && (n.createdAt === undefined || typeof n.createdAt === 'string') && (n.updatedAt === undefined || typeof n.updatedAt === 'string');
				});
				const legacy = data.version === undefined || data.version === 1;
				const validMarks = Array.isArray(data.marks) && data.marks.every((m: StudyMark) => m && typeof m.id === 'string' && typeof m.quote === 'string' && typeof m.colour === 'string' && (m.note === null || typeof m.note === 'string') && Number.isInteger(m.blockIndex) && Number.isInteger(m.startOffset) && Number.isInteger(m.endOffset) && ((legacy && m.sourceId === undefined) || studySources.some((s) => s.id === m.sourceId)));
				if ((!legacy && ![2, 3, 4, 5, 6].includes(data.version)) || !validNotes || !validMarks || !data.notes.some((n: StudyNote) => n.id === sourceNoteId) || new Set(data.notes.map((n: StudyNote) => n.id)).size !== data.notes.length || new Set(data.marks.map((m: Mark) => m.id)).size !== data.marks.length) throw new Error('Invalid study data');
				const knownArticle = (id: unknown): id is string => typeof id === 'string' && studySources.some((source) => source.id === id);
			notes = data.notes.map((n: StudyNote) => {
				const restored = { ...n, saved: n.saved || n.id !== sourceNoteId || !!n.body.trim() };
				if (knownArticle(n.articleId)) return restored;
				// Earlier payloads called this a 'source' note; the binding is the real fact.
				const legacySource = (n.properties ?? []).find((p) => p.name.toLowerCase() === 'type')?.value === 'source' ? n.sources[0] : undefined;
				const article = studySources.find((source) => source.item.title === legacySource);
				if (article) restored.articleId = article.id;
				return restored;
			});
			const known = new Set(notes.map((note) => note.id));
			const restoredOpen = Array.isArray(data.openIds) ? [...new Set((data.openIds as unknown[]).filter((id): id is string => typeof id === 'string' && known.has(id)))] : [];
			openIds = restoredOpen.length ? restoredOpen : [sourceNoteId];
			if (typeof data.activeId === 'string' && openIds.includes(data.activeId)) activeId = data.activeId;
			else activeId = openIds[0];
			historyIds = [activeId];
			historyAt = 0;
				if (data.lastEdited && typeof data.lastEdited === 'object') {
					lastEdited = Object.fromEntries(Object.entries(data.lastEdited).filter((entry): entry is [string, string] => studySources.some((s) => s.id === entry[0]) && typeof entry[1] === 'string' && notes.some((n) => n.id === entry[1] && n.saved)));
				}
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
		try {
			localStorage.setItem(storageKey, JSON.stringify({ version: 6, notes: next, marks, lastEdited, openIds, activeId }));
			return true;
		} catch {
			notice = 'Browser storage is unavailable. Your work stays in this tab; download it before leaving.';
			return false;
		}
	}
	async function closeReader() {
		readerScroll[readerSourceId] = document.querySelector<HTMLElement>('.article-surface')?.scrollTop ?? 0;
		if (!readerFromNotebook) {
			const previous = notes.find((n) => n.id === lastEdited[readerSourceId] && n.saved && n.sources.includes(readerSource.item.title!))
				?? notes.find((n) => n.id === sourceNoteId && (n.saved || n.body.trim()) && n.sources.includes(readerSource.item.title!));
			if (previous) activeId = previous.id;
		}
		reading = false;
		focusEditorOnReady = !awaitingSource && !rendered;
		await tick();
		if (readerFocusTarget === 'library') document.querySelector<HTMLInputElement>('.library-panel input[type="search"]')?.focus({ preventScroll: true });
		else if (editor && !rendered && !awaitingSource) {
			editor.focus({ preventScroll: true });
			if (readerCursor?.noteId === activeId) {
				editor.setSelectionRange(readerCursor.start, readerCursor.end);
				editor.scrollTop = readerCursor.scroll;
			}
		} else (document.getElementById('create-source-note') ?? document.getElementById('writing-title'))?.focus({ preventScroll: true });
	}
	/** The full route reader. The margin keeps the article in place instead. */
	async function readArticle(sourceId = readerSourceId, blockIndex?: number) {
		readerFocusTarget = 'writing';
		readerCursor = editor ? { noteId: activeId, start: editor.selectionStart, end: editor.selectionEnd, scroll: editor.scrollTop } : undefined;
		persist();
		readerFromNotebook = true;
		readerSourceId = sourceId;
		reading = true;
		await tick();
		const surface = document.querySelector<HTMLElement>('.article-surface');
		if (surface) surface.scrollTop = readerScroll[sourceId] ?? 0;
		if (blockIndex !== undefined) document.querySelector(`.article-surface [data-block-index="${blockIndex}"]`)?.scrollIntoView({ block: 'center' });
	}
	/**
	 * Reading beside the writing, without leaving the route. The margin keeps the
	 * width you chose: a panel that jumps when you open a source moves the text
	 * you were reading. The split reader stacks instead, putting its comments
	 * below the source when the column is narrow.
	 */
	function openSources() {
		marginTab = 'sources';
		marginOpen = true;
	}
	async function openInMargin(sourceId: string, blockIndex?: number) {
		splitSourceId = sourceId;
		openSources();
		if (window.innerWidth < 1100) libraryOpen = false;
		await tick();
		if (blockIndex !== undefined) document.querySelector(`.split-body [data-block-index="${blockIndex}"]`)?.scrollIntoView({ block: 'center' });
	}
	function changeSources(sources: string[]) {
		active.sources = sources;
		for (const [sourceId, id] of Object.entries(lastEdited)) {
			if (id === activeId && !attachedSources.some((s) => s.id === sourceId)) delete lastEdited[sourceId];
		}
		persist();
	}
	function changed(scope: 'note' | 'full' = 'note') {
		if (writeOnSave) {
			clearTimeout(vaultTimer);
			// A rename retargets links in other notes, so the whole vault is rewritten.
			vaultTimer = setTimeout(() => void writeToVault(scope === 'full' ? undefined : [activeId]), 350);
		}
		active.saved = true;
		active.updatedAt = new Date().toISOString();
		for (const source of attachedSources) lastEdited[source.id] = activeId;
		if (persist()) notice = 'Saved in this browser — not to an account.';
	}
	function changeProperties(patch: Partial<StudyNote>) {
		const { sources, ...properties } = patch;
		Object.assign(active, properties);
		if (sources) changeSources(sources);
		changed();
	}
	function setWritingStyle(value: boolean) {
		sourceMode = value;
		try {
			localStorage.setItem('tdt-study-writing-style', value ? 'source' : 'live');
		} catch {
			/* The preference is optional; content failures are reported by persist. */
		}
	}
	function setDensity(value: 'comfortable' | 'compact') {
		density = value;
		try {
			localStorage.setItem('tdt-study-density', value);
		} catch {
			/* Optional preference. */
		}
	}
	function setIntensity(value: 'quiet' | 'balanced' | 'visible') {
		intensity = value;
		try {
			localStorage.setItem('tdt-study-intensity', value);
		} catch {
			/* Optional preference. */
		}
	}
	function tabKeys(event: KeyboardEvent, id: string) {
		const index = openIds.indexOf(id);
		const move = { ArrowRight: 1, ArrowLeft: -1, Home: -index, End: openIds.length - 1 - index }[event.key];
		if (move === undefined) return;
		event.preventDefault();
		const next = openIds[Math.max(0, Math.min(openIds.length - 1, index + move))];
		void writeIn(next);
		void tick().then(() => document.querySelector<HTMLButtonElement>('.note-tab [aria-selected="true"]')?.focus());
	}
	function shortcuts(event: KeyboardEvent) {
		if (reading) return;
		if (!(event.metaKey || event.ctrlKey)) return;
		const key = event.key.toLowerCase();
		if (key === 'e' && !event.shiftKey && !awaitingSource) {
			event.preventDefault();
			rendered = !rendered;
			wiki = null;
			return;
		}
		if (key === 'p' && event.shiftKey) {
			event.preventDefault();
			paletteMode = 'all';
			paletteOpen = true;
			return;
		}
		if (key === 'k' && !event.shiftKey) {
			event.preventDefault();
			libraryOpen = true;
			void tick().then(() => document.querySelector<HTMLInputElement>('.library-panel input[type="search"]')?.focus());
			return;
		}
		if (key === 'o' && !event.shiftKey) {
			event.preventDefault();
			paletteMode = 'notes';
			paletteOpen = true;
		}
	}
	/** Keeps a title link resolvable before a duplicate title can appear. */
	function stabiliseLinks() {
		for (const note of notes)
			note.body = note.body.replace(/\[\[([^\]\n]+)\]\]/g, (link, inner: string) => {
				const [target, label] = inner.split('|');
				const wanted = target.trim();
				// Older notes carry [[id:abc|Title]]; links now name the title itself.
				const byId = wanted.startsWith('id:') ? notes.find((n) => n.id === wanted.slice(3)) : undefined;
				const matches = byId ? [byId] : notes.filter((n) => sameTitle(n.title, wanted));
				if (matches.length !== 1) return link;
				const shown = (label ?? '').trim();
				const keepLabel = shown !== '' && !sameTitle(shown, matches[0].title);
				return keepLabel ? `[[${matches[0].title}|${shown}]]` : `[[${matches[0].title}]]`;
			});
	}
	function rename() {
		const title = titleDraft.trim() || 'Untitled';
		if (/[\[\]\n]/.test(title)) {
			noteError = 'Use a title without brackets or new lines.';
			titleDraft = active.title;
			return;
		}
		if (title === active.title) return;
		stabiliseLinks();
		const oldTitle = active.title;
		for (const note of notes) {
			note.body = note.body.replace(/\[\[([^\]|\n]+)(\|[^\]\n]*)?\]\]/g, (link, target: string, alias: string | undefined) =>
				sameTitle(target.trim(), oldTitle) ? `[[${title}${alias ?? ''}]]` : link
			);
		}
		active.title = title;
		titleDraft = title;
		noteError = '';
		changed('full');
	}
	/** Show a note in the margin without leaving the current writing target. */
	/** ⌘-click opens a link beside the current note instead of replacing it. */
	function openLinkedNote(id: string, event?: MouseEvent) {
		if (event && (event.metaKey || event.ctrlKey)) {
			if (!openIds.includes(id)) openIds = [...openIds, id];
			persist();
			notice = 'Opened in a new tab — your writing here is untouched.';
			return;
		}
		void writeIn(id);
	}
	function openContextMenu(event: MouseEvent, id: string) {
		event.preventDefault();
		contextMenu = { x: Math.min(event.clientX, window.innerWidth - 210), y: Math.min(event.clientY, window.innerHeight - 200), id };
	}
	function deleteNote(id: string) {
		const remaining = notes.filter((note) => note.id !== id);
		notes = remaining;
		openIds = openIds.filter((openId) => openId !== id);
		contextMenu = null;
		if (!remaining.length) createNote();
		else if (activeId === id) void writeIn(remaining[0].id);
		persist();
		// Deleting is deliberate, so the file goes even in manual mode.
		void writeToVault();
	}
	async function copyLink(id: string) {
		const note = notes.find((candidate) => candidate.id === id);
		contextMenu = null;
		if (!note) return;
		await navigator.clipboard?.writeText(`[[${note.title}]]`);
	}
	function openAsReference(id: string) {
		referenceId = id;
		marginTab = 'marks';
		marginOpen = true;
		wiki = null;
		if (window.innerWidth < 1100) libraryOpen = false;
	}
	/** Library and link rows open for writing; ⌘-click stays available for a peek. */
	function openNote(id: string, event?: MouseEvent) {
		if (event && (event.metaKey || event.ctrlKey)) openAsReference(id);
		else void writeIn(id);
	}
	function closeSlot(id: string) {
		const index = openIds.indexOf(id);
		openIds = openIds.filter((open) => open !== id);
		if (!openIds.length) openIds = [sourceNoteId];
		if (activeId === id) void writeIn(openIds[Math.max(0, index - 1)] ?? openIds[0]);
		else persist();
	}
	function keep(id: string) {
		notes = notes.map((note) => (note.id === activeId ? { ...note, ...pin(note, id) } : note));
		persist();
	}
	function setAside(id: string) {
		notes = notes.map((note) => (note.id === activeId ? { ...note, ...park(note, id) } : note));
		persist();
	}
	/** Switch the writing target without touching history. */
	async function activate(id: string) {
		if (editor) cursors.set(activeId, { start: editor.selectionStart, end: editor.selectionEnd, scroll: editor.scrollTop });
		activeId = id;
		if (!openIds.includes(id)) openIds = [...openIds, id];
		persist();
		wiki = null;
		rendered = false;
		referenceId = null;
		focusEditorOnReady = true;
		if (window.innerWidth < 1100) libraryOpen = false;
		await tick();
		const cursor = cursors.get(id);
		editor?.focus();
		if (cursor && editor) {
			editor.setSelectionRange(cursor.start, cursor.end);
			editor.scrollTop = cursor.scroll;
		}
	}
	async function writeIn(id: string) {
		historyIds = [...historyIds.slice(0, historyAt + 1), id];
		historyAt = historyIds.length - 1;
		// Opening a note starts a fresh context: the reading beside it, not the tab
		// you last left open.
		marginTab = 'marks';
		await activate(id);
	}
	async function goBack() {
		if (!canGoBack) return;
		historyAt -= 1;
		await activate(historyIds[historyAt]);
	}
	async function goForward() {
		if (!canGoForward) return;
		historyAt += 1;
		await activate(historyIds[historyAt]);
	}
	/** Live reorder while dragging: the tabs follow the pointer. */
	function reorderTab(overId: string) {
		if (!dragId || dragId === overId) return;
		const from = openIds.indexOf(dragId);
		const to = openIds.indexOf(overId);
		if (from < 0 || to < 0) return;
		const next = [...openIds];
		next.splice(from, 1);
		next.splice(to, 0, dragId);
		openIds = next;
		persist();
	}
	/** Pinned references are yours to order. */
	function reorderKept(overId: string) {
		if (!dragKeep || dragKeep === overId) return;
		const kept = [...active.kept];
		const from = kept.indexOf(dragKeep);
		const to = kept.indexOf(overId);
		if (from < 0 || to < 0) return;
		kept.splice(from, 1);
		kept.splice(to, 0, dragKeep);
		notes = notes.map((note) => (note.id === activeId ? { ...note, kept } : note));
		persist();
	}
	function createNoteFromTitle(title: string) {
		stabiliseLinks();
		const now = new Date().toISOString();
		const note: StudyNote = { id: crypto.randomUUID(), title, body: '', tags: [], sources: [], saved: true, kept: [], createdAt: now, updatedAt: now };
		notes.push(note);
		persist();
		void writeIn(note.id);
	}
	function input(value: string, caret: number) {
		const bodyChanged = active.body !== value;
		active.body = value;
		const before = value.slice(0, caret);
		const match = /\[\[([^\]\n[]*)$/.exec(before);
		wiki = match ? { start: before.length - match[0].length, end: before.length, query: match[1], index: 0 } : null;
		if (match) {
			void tick().then(() => {
				const rect = editor?.caretRect?.();
				if (rect) wikiAt = { left: Math.max(8, Math.min(rect.left, window.innerWidth - 300)), top: rect.bottom + 6 };
			});
		} else wikiAt = null;
		if (bodyChanged) changed();
	}
	async function insertLink(note: StudyNote) {
		if (!wiki) return;
		// The caret may sit inside an existing [[link]]; replace the whole token or
		// the tail of the old one survives and the text doubles up.
		const rest = active.body.slice(wiki.end);
		const close = rest.indexOf(']]');
		const insideLink = close >= 0 && !/[[\n]/.test(rest.slice(0, close));
		const end = insideLink ? wiki.end + close + 2 : wiki.end + (rest.startsWith(']]') ? 2 : 0);
		const text = `[[${note.title}]]`;
		const caret = wiki.start + text.length;
		active.body = active.body.slice(0, wiki.start) + text + active.body.slice(end);
		wiki = null;
		changed();
		await tick();
		editor?.focus();
		editor?.setSelectionRange(caret, caret);
	}
	function editorKey(event: KeyboardEvent) {
		if (!wiki) return;
		if (event.key === 'Escape') {
			wiki = null;
			event.preventDefault();
		} else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
			event.preventDefault();
			wiki.index = Math.max(0, Math.min(suggestions.length - 1, wiki.index + (event.key === 'ArrowDown' ? 1 : -1)));
		} else if (event.key === 'Enter' && suggestions[wiki.index]) {
			event.preventDefault();
			void insertLink(suggestions[wiki.index]);
		}
	}
	/** Notes someone edited in another app, so the choice is yours, not ours. */
	async function checkVault() {
		try {
			const response = await fetch('/api/vault');
			if (response.ok) vaultChanges = (await response.json()).changes ?? [];
		} catch {
			// Offline is not worth an error message.
		}
	}
	/** A short, plain quote of a note, so a choice is not a guess. */
	function preview(text: string): string {
		const flat = text.replace(/^---[\s\S]*?---\s*/, '').replace(/\s+/g, ' ').trim();
		return flat ? (flat.length > 70 ? `${flat.slice(0, 70)}…` : flat) : 'Empty';
	}
	async function keepMine(id: string) {
		vaultChanges = vaultChanges.filter((change) => change.id !== id);
		await writeToVault([id], [id]);
	}
	function takeTheirs(id: string, content: string) {
		const note = notes.find((candidate) => candidate.id === id);
		if (!note) return;
		note.body = content.replace(/^---[\s\S]*?---\s*/, '').trim();
		persist();
		vaultChanges = vaultChanges.filter((change) => change.id !== id);
		void writeToVault([id], [id]);
	}
	/** Saved notes go to the vault as files named after their titles. */
	async function writeToVault(onlyIds?: string[], forceIds?: string[]) {
		const started = performance.now();
		vaultStatus = 'Writing…';
		// A save writes the note you touched; the button writes the notebook.
		const payload = notes
			.filter((note) => note.saved && (!onlyIds || onlyIds.includes(note.id)))
			.map((note) => {
				const properties = note.properties ?? [];
				return { id: note.id, title: note.title, body: note.body, properties: Object.fromEntries(properties.map((property) => [property.name, property.value])) };
			});
		try {
			const response = await fetch('/api/vault', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ notes: payload, prune: !onlyIds, force: forceIds }) });
			if (!response.ok) throw new Error(String(response.status));
			const result = await response.json();
			void checkVault();
			vaultStatus = `${result.conflicts.length ? `${result.conflicts.length} conflict${result.conflicts.length === 1 ? '' : 's'} · ` : ''}${result.created.length} new · ${result.written.length} updated · ${result.removed.length} removed · ${result.skipped.length} unchanged · ${Math.round(performance.now() - started)} ms`;
		} catch {
			vaultStatus = 'Vault write failed — is TDT_VAULT_PATH set?';
		}
	}
	function createNote(source = false) {
		stabiliseLinks();
		const now = new Date().toISOString();
		const id = source && readerSourceId === 'source-article' && !notes.find((n) => n.id === sourceNoteId)!.saved ? sourceNoteId : crypto.randomUUID();
		const note: StudyNote = {
			id,
			title: 'Untitled',
			body: '',
			sources: source ? [readerSource.item.title!] : [],
			tags: [],
			saved: true,
			kept: [],
			createdAt: now,
			updatedAt: now,
			...(source ? { articleId: readerSourceId } : {})
		};
		const index = notes.findIndex((n) => n.id === id);
		if (index >= 0) notes[index] = note;
		else notes.push(note);
		if (source) lastEdited[readerSourceId] = id;
		if (persist()) notice = 'Created and saved in this browser — not to an account.';
		if (window.innerWidth < 1100) libraryOpen = false;
		void writeIn(id);
	}
	function download() {
		const metadata = { id: active.id, title: active.title, sources: active.sources, tags: active.tags, properties: active.properties ?? [], createdAt: active.createdAt, updatedAt: active.updatedAt };
		const frontmatter = Object.entries(metadata)
			.filter(([, value]) => value !== undefined)
			.map(([key, value]) => `${key}: ${JSON.stringify(value)}`)
			.join('\n');
		const md = `---\n${frontmatter}\n---\n\n${active.body}\n`;
		const url = URL.createObjectURL(new Blob([md], { type: 'text/markdown' }));
		const link = document.createElement('a');
		link.href = url;
		link.download = `${active.title.replace(/[\\/:*?"<>|]/g, '-')}.md`;
		link.click();
		URL.revokeObjectURL(url);
	}
	/**
	 * One funnel for both readers. Touching ranges fuse into one mark, so a
	 * sentence marked twice does not become two overlapping highlights.
	 */
	async function createMark(mark: Omit<Mark, 'id'>, sourceId = readerSourceId): Promise<StudyMark> {
		const block = (studySources.find((s) => s.id === sourceId)?.item.body ?? [])[mark.blockIndex];
		const text = block && 'text' in block ? block.text : undefined;
		const existing = findMerge(marks, mark, sourceId);
		const saved: StudyMark = existing
			? mergeMark(existing, mark, text)
			: { ...mark, id: crypto.randomUUID(), sourceId };
		marks = existing ? marks.map((m) => (m.id === saved.id ? saved : m)) : [...marks, saved];
		persist();
		return saved;
	}
	async function changeMarkNote(id: string, note: string) {
		marks = marks.map((m) => (m.id === id ? { ...m, note: note.trim() || null } : m));
		persist();
	}
	async function deleteMark(id: string) {
		deletedKeeps = { markId: id, noteIds: notes.filter((n) => n.kept.includes(id)).map((n) => n.id) };
		if (referenceId === `passage-${id}`) referenceId = null;
		marks = marks.filter((m) => m.id !== id);
		notes = notes.map((note) => ({ ...note, ...forget(note, id) }));
		persist();
	}
	async function restoreMark(mark: Mark): Promise<StudyMark> {
		const saved = { ...mark, sourceId: readerSourceId };
		marks = [...marks.filter((m) => m.id !== mark.id), saved];
		if (deletedKeeps?.markId === mark.id) {
			const affected = deletedKeeps.noteIds;
			notes = notes.map((n) => (affected.includes(n.id) ? { ...n, kept: [...new Set([...n.kept, mark.id])] } : n));
			deletedKeeps = undefined;
		}
		persist();
		return saved;
	}
	const paletteCommands = $derived([
		{ label: 'New note', hint: 'Command', run: () => createNote() },
		{ label: 'New note about this article', hint: 'Command', run: () => createNote(true) },
		{ label: rendered ? 'Write this note' : 'Read this note', hint: '⌘E', run: () => { rendered = !rendered; wiki = null; } },
		{ label: sourceMode ? 'Use Live Preview' : 'Show Markdown source', hint: 'Writing style', run: () => setWritingStyle(!sourceMode) },
		{ label: libraryOpen ? 'Hide notes library' : 'Show notes library', hint: 'Panel', run: () => (libraryOpen = !libraryOpen) },
		{ label: marginOpen ? 'Hide reference margin' : 'Show reference margin', hint: 'Panel', run: () => (marginOpen = !marginOpen) },
		{ label: active.articleId ? 'Read this article beside my writing' : 'Read an article beside my writing', hint: 'Reference', run: () => openInMargin(active.articleId ?? splitSourceId) },
		{ label: 'Theme: Paper', hint: 'Appearance', run: () => (theme = 'light') },
		{ label: 'Theme: Sepia', hint: 'Appearance', run: () => (theme = 'sepia') },
		{ label: 'Theme: Slate', hint: 'Appearance', run: () => (theme = 'night') },
		{ label: 'Export this note as Markdown', hint: 'Download', run: () => download() }
	]);
	async function inspectMark(mark: StudyMark) {
		await openInMargin(mark.sourceId, mark.blockIndex);
	}
</script>

<svelte:head><title>Reader → notebook · Svelte study</title><meta name="robots" content="noindex, nofollow" /></svelte:head>

<svelte:window onkeydown={shortcuts} onpointerdown={(event) => {
		closeViewMenu(event);
		// A click inside the menu must reach its button, so only outside clicks close it.
		if (contextMenu && !(event.target instanceof Element && event.target.closest('.context-menu'))) contextMenu = null;
	}} />



<div class="notebook-study" data-theme={theme} data-density={density} style:--margin-width="{marginWidth}px" inert={reading} aria-hidden={reading}>
{#if contextMenu}
		{@const menu = contextMenu}
		<div class="context-menu" role="menu" aria-label="Note actions" style:left="{menu.x}px" style:top="{menu.y}px">
				<button role="menuitem" onclick={() => { void writeIn(menu.id); contextMenu = null; }}>Open</button>
				<button role="menuitem" onclick={() => { openIds = [...new Set([...openIds, menu.id])]; activeId = menu.id; contextMenu = null; }}>Open in a tab</button>
				<button role="menuitem" onclick={() => { openAsReference(menu.id); contextMenu = null; }}>Read in the margin</button>
				<button role="menuitem" onclick={() => void copyLink(menu.id)}>Copy link</button>
				<button role="menuitem" class="danger" onclick={() => deleteNote(menu.id)}>Delete note</button>
		</div>
{/if}
	<div class="study-ribbon"><span>INTERACTION STUDY</span><span>Fictional material · browser-local drafts · no account changes</span></div>
	<header class="notebook-bar">
		<button class="quiet" onclick={() => readArticle()}>← Read article</button>
		{#if vaultStatus}<p class="vault-status" role="status">{vaultStatus}</p>{/if}
		<div class="bar-context"><span class="brand">The Daily Tea</span><span class="bar-divider">/</span><span>Notebook</span></div>
		<div class="bar-tools">
			<button class="bar-icon" aria-pressed={libraryOpen} aria-label="Notes library" title="Notes library" onclick={() => { libraryOpen = !libraryOpen; if (libraryOpen && window.innerWidth < 900) marginOpen = false; }}>
				<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h7v15H4zM13 5h7v15h-7z" /></svg>
			</button>
			<button class="bar-icon" aria-pressed={marginOpen} aria-label="Reference margin" title="Reference margin" onclick={() => { marginOpen = !marginOpen; if (marginOpen && window.innerWidth < 900) libraryOpen = false; }}>
				<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16v14H4zM15 5v14" /></svg>
			</button>
			{#if !writeOnSave}<button class="quiet" aria-label="Save to vault" onclick={() => void writeToVault()}>Save to vault</button>{/if}
			<button class="bar-icon" aria-label="Write vault" title="Write vault" onclick={() => void writeToVault()}>
				<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 4h9l5 5v11H5zM14 4v5h5" /></svg>
			</button>
		</div>
		<details class="view-menu" bind:this={viewMenu}>
			<summary aria-label="Settings" title="Settings">
				<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-2.9 1.2V21a2 2 0 1 1-4 0v-.1A1.7 1.7 0 0 0 7 19.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1A1.7 1.7 0 0 0 3 13.6H3a2 2 0 1 1 0-4h.1A1.7 1.7 0 0 0 4.7 7l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1A1.7 1.7 0 0 0 10 3V3a2 2 0 1 1 4 0v.1A1.7 1.7 0 0 0 16.9 4.7l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0 1.2 2.9H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z" /></svg>
			</summary>
			<div>
				<p class="eyebrow">THEME</p>
				<div class="view-row">{#each [['light', 'Paper'], ['sepia', 'Sepia'], ['night', 'Slate']] as [value, label] (value)}<button aria-pressed={theme === value} onclick={() => chooseInView(() => (theme = value as typeof theme))}>{label}</button>{/each}</div>
				<p class="eyebrow">MARKS IN THE ARTICLE</p>
				<div class="view-row">{#each [['quiet', 'Quiet'], ['balanced', 'Balanced'], ['visible', 'Visible']] as [value, label] (value)}<button aria-pressed={intensity === value} onclick={() => chooseInView(() => setIntensity(value as typeof intensity))}>{label}</button>{/each}</div>
				<p class="eyebrow">SAVING</p>
				<div class="view-row">{#each savingOptions as [value, label] (label)}<button aria-pressed={writeOnSave === value} onclick={() => chooseInView(() => (writeOnSave = value))}>{label}</button>{/each}</div>
				<p class="eyebrow">NOTE LIST</p>
				<div class="view-row">{#each [['comfortable', 'Comfortable'], ['compact', 'Compact']] as [value, label] (value)}<button aria-pressed={density === value} onclick={() => chooseInView(() => setDensity(value as typeof density))}>{label}</button>{/each}</div>
			</div>
		</details>
	</header>

	{#if vaultChanges.length}
		<div class="vault-review" role="region" aria-label="Changed in another app">
			<p><strong>{vaultChanges.length}</strong> {vaultChanges.length === 1 ? 'note was' : 'notes were'} changed in another app. Pick the version to keep.</p>
			{#each vaultChanges as change (change.id)}
				<div class="vault-change">
					<strong>{change.title}</strong>
					<span class="vault-version">In this app: {preview(notes.find((note) => note.id === change.id)?.body ?? '')}</span>
					<span class="vault-version">In the file: {preview(change.content)}</span>
					<button onclick={() => void keepMine(change.id)}>Keep my version</button>
					<button onclick={() => takeTheirs(change.id, change.content)}>Use the file’s version</button>
				</div>
			{/each}
		</div>
	{/if}
	<div class={['notebook-workspace', { 'library-open': libraryOpen, 'margin-open': marginOpen }]}>

		{#if libraryOpen}
			<nav class="library-panel" aria-label="Note library">
				<div class="panel-heading">
					<div><h2>All notes <span>{searchNotes(notes, '').length}</span></h2></div>
					<button class="icon-button" aria-label="Close library" onclick={() => (libraryOpen = false)}>×</button>
				</div>
				<div class="search-area" onfocusin={() => (searchFocused = true)} onfocusout={(event) => { if (!(event.currentTarget as HTMLElement).contains(event.relatedTarget as Node)) searchFocused = false; }}>
					<div class="search-row">
						<label class="search-field"><span class="sr-only">Search all notes</span><input type="search" bind:this={searchInput} bind:value={query} placeholder="Search notes…" autocomplete="off" onkeydown={(event) => { if (event.key === '[') { event.preventDefault(); insertBracketPair(); } }} /><kbd>⌘K</kbd></label>
					</div>
					{#if searchFocused && !query.trim()}
						<div class="search-hints" aria-label="Search syntax">
							<p class="search-hints-title">Search by field</p>
							<button type="button" onclick={() => (query = `${query}title:`)}><strong>title:</strong><span>Match the note name</span></button>
							<button type="button" onclick={() => (query = `${query}tag:`)}><strong>tag:</strong><span>Match an exact subject</span></button>
							<button type="button" onclick={insertBracketPair}><strong>[property]</strong><span>Match a property name</span></button>
							<button type="button" onclick={insertBracketPair}><strong>[property:value]</strong><span>Match a property value</span></button>
							{#if /\[[^\]:]*$/.test(query) && propertyNames.length}
								<div class="property-hints" role="group" aria-label="Property names">{#each propertyNames.slice(0, 6) as name (name)}<button type="button" onclick={() => completeProperty(name)}>{name}</button>{/each}</div>
							{/if}
							<p class="search-hints-note">Type # to see your subjects.</p>
						</div>
					{/if}
				</div>
				{#if tagHint && tagSuggestions.length}
					<div class="tag-hints" role="group" aria-label="Matching subjects">{#each tagSuggestions as tag (tag)}<button onclick={() => (query = query.replace(/#[^\s#]*$/, `tag:${tag} `))}>#{tag}</button>{/each}</div>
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
				<button class="new-note" aria-label="New note" onclick={() => createNote()}>＋ New note</button>
				<div class="library-list">
					{#each visibleNotes as note (note.id)}
						<div class={['library-row', { selected: activeId === note.id }]} role="presentation" oncontextmenu={(event) => openContextMenu(event, note.id)}>
							<button data-note-id={note.id} class="library-note" aria-label="Open {note.title}" onclick={(event) => openNote(note.id, event)}>
	{#if note.articleId}<span class="note-kind">ARTICLE NOTE</span>{:else if note.tags.includes('map')}<span class="note-kind">MAP</span>{/if}
	<strong>{note.title}</strong>
	<span class="note-excerpt">{note.body.replace(/[#>[\]]/g, '').slice(0, 85) || 'Your writing and connected thoughts.'}</span>
	{#if note.tags.length}<span class="note-tags">{note.tags.map((t) => `#${t}`).join('  ')}</span>{/if}
							</button>
							<button class="reference-jump" aria-label="Read {note.title} in the margin" title="Open as a reference" onclick={() => openAsReference(note.id)}>
								<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16v14H4zM15 5v14" /></svg>
							</button>
						</div>
					{:else}<p class="empty-copy">No notes match. Try another phrase or subject.</p>{/each}
				</div>
				{#if matchingNotes.length > 50}<p class="empty-copy">Showing 50 of {matchingNotes.length}. Narrow your search to find another note.</p>{/if}
			</nav>
		{/if}

		<main class="writing-panel" id="writing-panel">
			<div class="note-bar">
				<div class="tab-history" role="group" aria-label="Note history">
					<button aria-label="Back" title="Back" disabled={!canGoBack} onclick={goBack}>
						<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 5l-7 7 7 7" /></svg>
					</button>
					<button aria-label="Forward" title="Forward" disabled={!canGoForward} onclick={goForward}>
						<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7" /></svg>
					</button>
				</div>
				<div class="note-tabs" role="tablist" aria-label="Open notes">
					{#each openIds as id (id)}
						<div class="note-tab" class:active={id === activeId} role="presentation" oncontextmenu={(event) => openContextMenu(event, id)}
							draggable="true"
							ondragstart={(event) => { dragId = id; event.dataTransfer?.setData('text/plain', id); }}
							ondragover={(event) => { event.preventDefault(); reorderTab(id); }}
							ondragend={() => (dragId = null)}
						>
							<button role="tab" aria-selected={id === activeId} tabindex={id === activeId ? 0 : -1}
								onclick={() => void writeIn(id)}
								onkeydown={(event) => tabKeys(event, id)}
								title={notes.find((n) => n.id === id)?.title ?? 'Untitled'}
							><span>{notes.find((n) => n.id === id)?.title ?? 'Untitled'}</span></button>
							<button class="tab-close" aria-label="Close {notes.find((n) => n.id === id)?.title ?? 'Untitled'} tab" title="Close tab" onclick={() => closeSlot(id)}>×</button>
						</div>
					{/each}
					<button class="note-tab-add" aria-label="New note" title="New note" onclick={() => createNote()}>＋</button>
				</div>
				{#if !awaitingSource}
					<div class="writing-tools">
						{#if !rendered}
							<button class="mode-toggle" aria-pressed={sourceMode} aria-label="Markdown source" title={sourceMode ? 'Back to Live Preview' : 'Show Markdown source'} onclick={() => setWritingStyle(!sourceMode)}>
								<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m9 8-4 4 4 4M15 8l4 4-4 4" /></svg>
							</button>
						{/if}
						<button class="mode-toggle" aria-label={rendered ? 'Edit note' : 'Read note'} title={rendered ? 'Edit note' : 'Read note'} onclick={() => { rendered = !rendered; wiki = null; }}>
							{#if rendered}
								<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m4 20 4-1L20 7l-3-3L5 16zM14 7l3 3" /></svg>
							{:else}
								<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5C8 3 4 4 3 5v15c3-2 6-2 9 0 3-2 6-2 9 0V5c-3-2-6-2-9 0zM12 5v15" /></svg>
							{/if}
						</button>
					</div>
				{/if}
			</div>
			<div class="writing-scroll">
				{#if awaitingSource}
					<div class="start-writing"><p class="eyebrow">FROM READING TO YOUR OWN WORDS</p><h1>No writing about this article yet.</h1><p>Keep reading, open an existing note from the library, or start a source note when you are ready.</p><button id="create-source-note" class="quiet" onclick={() => createNote(true)}>Start a source note</button><p class="empty-copy">Opening or attaching an article never creates an empty note.</p></div>
				{:else}
					{#if rendered}<h1 id="writing-title" tabindex="-1">{active.title}</h1>{:else}<label class="sr-only" for="writing-title">Note title</label><input class="editable-title" id="writing-title" bind:value={titleDraft} autocomplete="off" onblur={rename} onkeydown={(event) => { if (event.key === 'Enter') { event.preventDefault(); event.currentTarget.blur(); if (!noteError) editor?.focus(); } if (event.key === 'Escape') { titleDraft = active.title; event.currentTarget.blur(); } }} />{/if}
					{#if noteError}<p role="alert">{noteError}</p>{/if}
					<div class="source-line">{#each active.sources as title (title)}{@const attachedSource = studySources.find((s) => s.item.title === title)}{#if attachedSource}<button aria-label="Read {title} beside your note" onclick={() => openInMargin(attachedSource.id)}>{title}</button>{:else}<span>{title}</span>{/if}{/each}</div>
					<PropertiesEditor note={active} articleTitle={studySources.find((source) => source.id === active.articleId)?.item.title ?? ''} suggestions={allTags} onChange={changeProperties} onOpen={(sourceId) => openInMargin(sourceId)} />
					<div class="editor-frame">
						<div hidden={rendered}><NoteEditor noteId={active.id} value={active.body} {sourceMode} onChange={input} onKeyDown={editorKey} onReady={(handle) => { editor = handle; if (handle && focusEditorOnReady && !reading && !rendered) { handle.focus(); focusEditorOnReady = false; } }} /></div>
						{#if rendered}<NoteText body={active.body || 'Your thoughts will appear here.'} {notes} onOpen={openLinkedNote} />{/if}
						{#if wiki && !rendered}
							<div class="wiki-picker" aria-label="Link a note" style:left="{wikiAt?.left ?? 0}px" style:top="{wikiAt?.top ?? 0}px" style:visibility={wikiAt ? 'visible' : 'hidden'}>
							{#each suggestions as note, i (note.id)}<button class={{ chosen: i === wiki.index }} aria-label="Link {note.title}" onclick={() => insertLink(note)}>{note.title}</button>{:else}<p>No notes match. Keep typing to create one.</p>{/each}
						</div>
						{/if}
					</div>
				{/if}
			</div>
			<footer class="writing-footer"><span role="status" aria-live="polite">{awaitingSource ? 'No note created yet.' : countsText}</span>{#if notice}<span class="save-notice">{notice}</span>{/if}<button class="quiet" onclick={download}>Download .md</button></footer>
		</main>

		{#if marginOpen}
			<aside class="margin-pane" role="region" aria-label="Reference margin">
				<div tabindex="0" class="margin-divider" role="slider" aria-label="Margin width" aria-orientation="horizontal" aria-valuemin="300" aria-valuemax="560" aria-valuenow={marginWidth} onkeydown={(event) => { if (['ArrowLeft', 'ArrowRight'].includes(event.key)) { event.preventDefault(); marginWidth = Math.max(300, Math.min(560, marginWidth + (event.key === 'ArrowLeft' ? 20 : -20))); } }} onpointerdown={(event) => event.currentTarget.setPointerCapture(event.pointerId)} onpointermove={(event) => { if (event.currentTarget.hasPointerCapture(event.pointerId)) marginWidth = Math.max(300, Math.min(560, window.innerWidth - event.clientX)); }} onpointerup={(event) => { if (event.currentTarget.hasPointerCapture(event.pointerId)) event.currentTarget.releasePointerCapture(event.pointerId); }}></div>
				<div class="margin-tabs" role="tablist" aria-label="Margin content">
					<button role="tab" aria-selected={marginTab === 'marks'} tabindex={marginTab === 'marks' ? 0 : -1} onclick={() => (marginTab = 'marks')}>Comments {#if !awaitingSource}<span>{counts.commented}</span>{/if}</button>
					<button role="tab" aria-selected={marginTab === 'sources'} tabindex={marginTab === 'sources' ? 0 : -1} onclick={openSources}>Sources</button>
					<button role="tab" aria-selected={marginTab === 'links'} tabindex={marginTab === 'links' ? 0 : -1} onclick={() => (marginTab = 'links')}>Links {#if !awaitingSource}<span>{backlinks.length + related.length}</span>{/if}</button>
					<button class="icon-button margin-close" aria-label="Close margin" onclick={() => (marginOpen = false)}>×</button>
				</div>

				<div class="margin-body">
					{#if marginTab === 'sources'}
						{#if attached.length > 1}
							<div class="source-picker" role="group" aria-label="Sources beside your writing">
								{#each attached as entry (entry.id)}
									<button aria-pressed={splitSourceId === entry.id} onclick={() => (splitSourceId = entry.id)}>{entry.title}</button>
								{/each}
							</div>
						{/if}
						<SourceReader
							source={splitSource}
							marks={splitMarks}
							{intensity}
							onCreate={(mark) => createMark(mark, splitSourceId)}
							onChangeNote={changeMarkNote}
							onDelete={deleteMark}
							onPopOut={() => readArticle(splitSourceId)}
							onClose={() => (marginTab = 'marks')}
						/>
					{:else if marginTab === 'links'}
						<section class="links-pane">
							<p class="link-heading"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M10 13a5 5 0 0 0 7 0l2-2a5 5 0 0 0-7-7l-1 1M14 11a5 5 0 0 0-7 0l-2 2a5 5 0 0 0 7 7l1-1" /></svg>Linked from other notes</p>
							{#each backlinks as note (note.id)}<button class="link-row" onclick={(event) => openNote(note.id, event)}>{note.title}<span>↗</span></button>{:else}<p class="empty-copy">Nothing links here yet. Type [[ in the editor to connect notes.</p>{/each}
							<p class="link-heading"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h16v12H4zM4 10h16" /></svg>Built from the same reading</p>
							<p class="link-note">Notes that share these sources.</p>
							{#each related as note (note.id)}<button class="link-row" onclick={(event) => openNote(note.id, event)}>{note.title}<span>↗</span></button>{:else}<p class="empty-copy">No other note uses these sources yet.</p>{/each}
						</section>
					{:else if referenceNote}
						<div class="note-preview">
							<button class="quiet" onclick={() => (referenceId = null)}>← All marks</button>
							<h3>{referenceNote.title}</h3>
							<NoteText body={referenceNote.body || 'This note has no writing yet.'} {notes} onOpen={openLinkedNote} />
							<div class="note-preview-actions"><button class="quiet" disabled={awaitingSource} onclick={() => keep(referenceNote.id)}>{active.kept.includes(referenceNote.id) ? 'Remove from references' : 'Keep for this note'}</button><button class="quiet" onclick={() => writeIn(referenceNote.id)}>Edit this note</button></div>
						</div>
					{:else}
						{#if active.kept.length}
							<section class="kept-material" role="list" aria-label="Kept for this note">
								<p class="eyebrow">KEPT FOR THIS NOTE</p>
								{#each active.kept as id (id)}
									{@const mark = marks.find((m) => m.id === id)}
									{@const note = notes.find((n) => n.id === id)}
									{@const keptSource = studySources.find((s) => s.id === id)}
									<div class="kept-row" role="listitem" draggable="true"
										ondragstart={(event) => { dragKeep = id; event.dataTransfer?.setData('text/plain', id); }}
										ondragover={(event) => { event.preventDefault(); reorderKept(id); }}
										ondragend={() => (dragKeep = null)}
									>
										{#if mark}<CaptureCard {mark} kept pinned onKeep={() => keep(id)} onSetAside={() => setAside(id)} onInspect={() => inspectMark(mark)} />
										{:else}<div class="kept-other"><button onclick={() => openNote(id)}>{note?.title || keptSource?.item.title || 'Unavailable reference'}</button><button aria-label="Remove from references" onclick={() => keep(id)}>×</button></div>{/if}
									</div>
								{/each}
							</section>
						{/if}
						{#if commentSources.length}
							<MarksList
								sources={commentSources}
								{marks}
								kept={active.kept}
								setAside={parkedMarkIds}
								filter={markFilter}
								onFilter={(value) => (markFilter = value)}
								onOpenArticle={(sourceId, blockIndex) => openInMargin(sourceId, blockIndex)}
								onInspect={inspectMark}
								onKeep={keep}
								onSetAside={setAside}
							/>
						{:else if awaitingSource}
							<p class="empty-copy">Open the article you are reading, or add a source in Properties, to see its comments here.</p>
						{:else}
							<p class="empty-copy">Add a source in Properties to see its marks. Anything you keep stays here.</p>
						{/if}
					{/if}
				</div>
			</aside>
		{/if}
	</div>
</div>

{#if paletteOpen}
	<CommandPalette
		open={paletteOpen}
		mode={paletteMode}
		notes={matchingNotes}
		commands={paletteMode === 'all' ? paletteCommands : []}
		onCreate={(title) => { paletteOpen = false; createNoteFromTitle(title); }}
		onClose={() => (paletteOpen = false)}
		onOpenNote={(id) => { paletteOpen = false; void writeIn(id); }}
	/>
{/if}

{#if reading}
	<ArticleReader item={readerSource.item} marks={readerMarks} textSize={size} {theme} {font} timezone="UTC" annotationStudy navigationReady={hydrated} backLabel={readerFromNotebook ? 'Back to notebook' : 'Notebook'} onClose={closeReader} onTextSize={(d) => (size = Math.max(15, Math.min(25, size + d)))} onTheme={(t) => (theme = t)} onFont={(f) => (font = f)} {intensity} onCreate={(mark) => createMark(mark, readerSourceId)} onNote={changeMarkNote} onDelete={deleteMark} onRestore={restoreMark} />
{/if}
