<script lang="ts">
	import { onMount, tick } from 'svelte';
	import ArticleReader from '../../reader/ArticleReader.svelte';
	import { type Mark } from '../../reader/marks';
	import { initialMarks, studySources, type StudyMark } from './fixtures';
	import PropertiesEditor from './PropertiesEditor.svelte';
	import NoteEditor from './NoteEditor.svelte';
	import type { NoteEditorHandle } from './editorTypes';
	import SourcesProperty from './SourcesProperty.svelte';
	import { findMerge, forget, mergeMark, park, pin, validParking } from './annotations';
	import { initialNotes, sameTitle, searchNotes, matchesQuery, queryError, rankForLink, sourceNoteId, type StudyNote } from './model';
	import { noteLink } from './noteLinks';
	import NoteText from './NoteText.svelte';
	import CommandPalette from './CommandPalette.svelte';
	import './study.css';
	import StudyNoteTabs from './StudyNoteTabs.svelte';
	import StudyViewMenu from './StudyViewMenu.svelte';
	import VaultReview from './VaultReview.svelte';
	import StudyLibrary from './StudyLibrary.svelte';
	import StudyMargin from './StudyMargin.svelte';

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
	let viewportWidth = $state(1440);
	const marginOverlay = $derived(viewportWidth <= 900);
	const libraryOverlay = $derived(viewportWidth < 1280);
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
	let referenceTrail = $state<string[]>([]);
	let addingSource = $state(false);
	let inspectingSource = $state(false);
	let query = $state('');
	let sortBy = $state<'edited' | 'title' | 'created'>('edited');
	let notice = $state('');
	let storageBlocked = $state(false);
	let noteError = $state('');
	let vaultStatus = $state('');
	let vaultPhase = $state<'idle' | 'saving' | 'saved' | 'conflict' | 'error'>('idle');
	let contextMenu = $state<{ x: number; y: number; id: string } | null>(null);
	let vaultChanges = $state<{ id: string; title: string; path: string; content: string }[]>([]);
	let writeOnSave = $state(true);
	const vaultRows = $derived(vaultChanges.map((change) => ({ id: change.id, title: change.title, content: change.content, local: preview(notes.find((note) => note.id === change.id)?.body ?? ''), file: preview(change.content) })));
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
	let paletteOpen = $state(false);
	let paletteMode = $state<'all' | 'notes'>('all');
	let dragKeep = $state<string | null>(null);
	let historyIds = $state<string[]>([sourceNoteId]);
	let historyAt = $state(0);
	const canGoBack = $derived(historyAt > 0);
	const canGoForward = $derived(historyAt < historyIds.length - 1);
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
	const suggestions = $derived.by(() => {
		if (!wiki) return [];
		const search = wiki.query;
		const candidates = notes.filter((n) => n.id !== activeId && (n.saved || n.id !== sourceNoteId || n.body.trim()));
		return rankForLink(candidates, search, 3);
	});
	const attachedSources = $derived(studySources.filter((s) => active.sources.includes(s.item.title!)));
	const splitSource = $derived(studySources.find((s) => s.id === splitSourceId) ?? studySources[0]);
	const readerSource = $derived(studySources.find((s) => s.id === readerSourceId)!);
	const readerMarks = $derived(marks.filter((m) => m.sourceId === readerSourceId));
	const attached = $derived(attachedSources.map((s) => ({ id: s.id, title: s.item.title!, publication: s.item.source })));
	/** Before creation, preview the current reading; actual notes own their sources. */
	const commentSources = $derived(awaitingSource
		? [{ id: readerSource.id, title: readerSource.item.title!, publication: readerSource.item.source ?? '' }]
		: attached
	);
	const allTags = $derived([...new Set(notes.filter((n) => n.saved).flatMap((n) => n.tags))]);
	/** The notebook gathers responses, not bare highlights; the source keeps both. */
	const commentsCount = $derived(marks.filter((mark) => !!mark.note && (commentSources.some((source) => source.id === mark.sourceId) || active.kept.includes(mark.id))).length);
	const countsText = $derived(`${commentsCount} ${commentsCount === 1 ? 'comment' : 'comments'}`);

	onMount(() => {
		if (window.innerWidth < 1280) libraryOpen = false;
		if (window.innerWidth <= 900) marginOpen = false;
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
		referenceId = null;
		referenceTrail = [];
		inspectingSource = false;
		if (awaitingSource) splitSourceId = readerSourceId;
		else if (attached.length && !attached.some((source) => source.id === splitSourceId)) splitSourceId = attached[0].id;
		marginTab = 'sources';
		marginOpen = true;
	}
	async function openInMargin(sourceId: string, blockIndex?: number) {
		openSources();
		splitSourceId = sourceId;
		inspectingSource = true;
		if (libraryOverlay) libraryOpen = false;
		await tick();
		if (blockIndex !== undefined) document.querySelector(`.split-body [data-block-index="${blockIndex}"]`)?.scrollIntoView({ block: 'center' });
	}
	function changeSources(sources: string[]) {
		active.sources = sources;
		if (!sources.includes(splitSource.item.title!)) {
			splitSourceId = studySources.find((source) => sources.includes(source.item.title!))?.id ?? readerSourceId;
			inspectingSource = false;
		}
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
	async function addSource() {
		addingSource = true;
		await tick();
		document.querySelector<HTMLInputElement>('.inline-sources input')?.focus();
	}
	function toggleLibrary() {
		libraryOpen = !libraryOpen;
		if (libraryOpen && marginOverlay) marginOpen = false;
	}
	function toggleMargin() {
		marginOpen = !marginOpen;
		if (marginOpen && marginOverlay) libraryOpen = false;
	}
	function closeMargin() {
		marginOpen = false;
		void tick().then(() => document.querySelector<HTMLButtonElement>('button[aria-label="Reference margin"]')?.focus());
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
			if (marginOverlay) marginOpen = false;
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
	function stabiliseLinks(newHolder?: string) {
		for (const note of notes)
			note.body = note.body.replace(/\[\[([^\]\n]+)\]\]/g, (link, inner: string) => {
				const [target, label] = inner.split('|');
				const wanted = target.trim();
				const shown = (label ?? '').trim();
				if (wanted.startsWith('id:')) {
					const byId = notes.find((n) => (n.linkId === undefined ? n.id : n.linkId) === wanted.slice(3));
					if (!byId) return link;
					// A shared title cannot name its target. Keep the id form rather than
					// widening the link into words that now fit two notes.
					if (notes.filter((n) => sameTitle(n.title, byId.title)).length > 1) return `[[id:${byId.id}|${shown || byId.title}]]`;
					return shown && !sameTitle(shown, byId.title) ? `[[${byId.title}|${shown}]]` : `[[${byId.title}]]`;
				}
				const matches = notes.filter((n) => sameTitle(n.title, wanted));
				if (!matches.length) return link;
				// A link written before a duplicate existed meant the older note. The note
				// that just took the shared title is never that meaning, so name the other
				// one by id and leave the words readable.
				if (matches.length > 1) {
					const intended = matches.find((n) => n.id !== newHolder) ?? matches[0];
					return `[[id:${intended.id}|${shown || intended.title}]]`;
				}
				const only = matches[0];
				return shown && !sameTitle(shown, only.title) ? `[[${only.title}|${shown}]]` : `[[${only.title}]]`;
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
		const oldTitle = active.title;
		// Links to this note follow the new title, or its id when the new title is
		// shared and the words alone would name two notes.
		const titles = [...notes.filter((n) => n.id !== active.id), { ...active, title }];
		const inner = noteLink(active.id, title, titles).slice(2, -2);
		for (const note of notes) {
			note.body = note.body.replace(/\[\[([^\]|\n]+)(\|[^\]\n]*)?\]\]/g, (link, target: string, alias: string | undefined) =>
				sameTitle(target.trim(), oldTitle) ? `[[${inner}${alias ? `|${alias.trim()}` : ''}]]` : link
			);
		}
		active.title = title;
		// Now that the duplicate exists, keep every older title link pointing where it
		// already pointed (TASK-DK0084).
		stabiliseLinks(active.id);
		titleDraft = title;
		noteError = '';
		changed('full');
	}
	/** Modified links open a background tab; reference links stay beside the writing. */
	function openLinkedNote(id: string, event?: MouseEvent, asReference = false) {
		if (event && (event.metaKey || event.ctrlKey)) {
			if (!openIds.includes(id)) openIds = [...openIds, id];
			persist();
			notice = 'Opened in a new tab — your writing here is untouched.';
			return;
		}
		if (asReference) openAsReference(id);
		else void writeIn(id);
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
		if (referenceId === id) return;
		if (referenceId) referenceTrail = [...referenceTrail, referenceId];
		else referenceTrail = [];
		referenceId = id;
		marginOpen = true;
		wiki = null;
		if (libraryOverlay) libraryOpen = false;
		void tick().then(() => document.querySelector<HTMLElement>('.note-preview > h3')?.focus({ preventScroll: true }));
	}
	function backFromReference() {
		referenceId = referenceTrail.at(-1) ?? null;
		referenceTrail = referenceTrail.slice(0, -1);
		void tick().then(() => {
			const target = referenceId ? document.querySelector<HTMLElement>('.note-preview > h3') : document.querySelector<HTMLElement>('.margin-tabs [aria-selected="true"]');
			target?.focus({ preventScroll: true });
		});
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
		referenceTrail = [];
		addingSource = false;
		inspectingSource = false;
		splitSourceId = attachedSources[0]?.id ?? readerSourceId;
		focusEditorOnReady = true;
		if (libraryOverlay) libraryOpen = false;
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
	/** The tab strip reports the new order while dragging; apply and persist it. */
	function reorderTab(keys: string[]) {
		openIds = keys;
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
		const now = new Date().toISOString();
		const note: StudyNote = { id: crypto.randomUUID(), title, body: '', tags: [], sources: [], saved: true, kept: [], createdAt: now, updatedAt: now };
		notes.push(note);
		stabiliseLinks(note.id);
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
		// The title names the note until a duplicate makes it ambiguous; then the
		// id does. `noteLink` is the one place that rule lives (TASK-DK0084).
		const text = noteLink(note.id, note.title, notes);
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
		vaultPhase = 'saving';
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
			vaultPhase = result.conflicts.length ? 'conflict' : 'saved';
			void checkVault();
			vaultStatus = `${result.conflicts.length ? `${result.conflicts.length} conflict${result.conflicts.length === 1 ? '' : 's'} · ` : ''}${result.created.length} new · ${result.written.length} updated · ${result.removed.length} removed · ${result.skipped.length} unchanged · ${Math.round(performance.now() - started)} ms`;
		} catch {
			vaultPhase = 'error';
			vaultStatus = 'Could not save to the vault. Your draft is still open here.';
		}
	}
	function createNote(source = false) {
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
		stabiliseLinks(id);
		if (source) lastEdited[readerSourceId] = id;
		if (persist()) notice = 'Created and saved in this browser — not to an account.';
		if (libraryOverlay) libraryOpen = false;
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
		{ label: libraryOpen ? 'Hide notes library' : 'Show notes library', hint: 'Panel', run: toggleLibrary },
		{ label: marginOpen ? 'Hide reference margin' : 'Show reference margin', hint: 'Panel', run: toggleMargin },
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

<svelte:window bind:innerWidth={viewportWidth} onkeydown={shortcuts} onpointerdown={(event) => {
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
		<div class="bar-context"><span class="brand">The Daily Tea</span><span class="bar-divider">/</span><span>Notebook</span></div>
		<div class="bar-tools">
			<button class="bar-icon" aria-pressed={libraryOpen} aria-label="Notes library" title="Notes library" onclick={toggleLibrary}>
				<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h7v15H4zM13 5h7v15h-7z" /></svg>
			</button>
			<button class="bar-icon" aria-pressed={marginOpen} aria-label="Reference margin" title="Reference margin" onclick={toggleMargin}>
				<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16v14H4zM15 5v14" /></svg>
			</button>
			{#if !writeOnSave}<button class="quiet" aria-label="Save to vault" onclick={() => void writeToVault()}>Save to vault</button>{/if}
			<button class="bar-icon" aria-label="Save to vault" title="Save to vault" onclick={() => void writeToVault()}>
				<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 4h9l5 5v11H5zM14 4v5h5" /></svg>
			</button>
		</div>
		<StudyViewMenu {theme} {intensity} {writeOnSave} {density} onTheme={(v) => (theme = v)} onIntensity={setIntensity} onWriteOnSave={(v) => (writeOnSave = v)} onDensity={setDensity} />
	</header>

	<VaultReview changes={vaultRows} onKeepMine={keepMine} onTakeTheirs={takeTheirs} />
	<div class={['notebook-workspace', { 'library-open': libraryOpen, 'margin-open': marginOpen }]}>

		{#if libraryOpen}
			<StudyLibrary {notes} {activeId} {matchingNotes} bind:query bind:sortBy inert={marginOpen && marginOverlay} onOpen={openNote} onContext={openContextMenu} onOpenReference={openAsReference} onNew={() => createNote()} onClose={() => (libraryOpen = false)} />
		{/if}

		<main class="writing-panel" id="writing-panel" inert={(libraryOpen && libraryOverlay) || (marginOpen && marginOverlay)}>
			<div class="note-bar">
				<StudyNoteTabs tabs={openIds} {notes} {activeId} {canGoBack} {canGoForward} onSelect={writeIn} onClose={closeSlot} onNew={() => createNote()} onContext={openContextMenu} onMove={reorderTab} onBack={goBack} onForward={goForward} />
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
					<div class="start-writing"><h1>Write about this article</h1><p>Keep its comments beside your writing.</p><p class="start-source">{readerSource.item.title}</p><button id="create-source-note" class="quiet" onclick={() => createNote(true)}>New note</button></div>
				{:else}
					{#if rendered}<h1 id="writing-title" tabindex="-1">{active.title}</h1>{:else}<label class="sr-only" for="writing-title">Note title</label><textarea class="editable-title" id="writing-title" rows="2" bind:value={titleDraft} autocomplete="off" onblur={rename} onkeydown={(event) => { if (event.key === 'Enter') { event.preventDefault(); event.currentTarget.blur(); if (!noteError) editor?.focus(); } if (event.key === 'Escape') { titleDraft = active.title; event.currentTarget.blur(); } }}></textarea>{/if}
					{#if noteError}<p role="alert">{noteError}</p>{/if}
					<div class="note-sources"><div class="source-line">{#each active.sources as title (title)}{@const attachedSource = studySources.find((s) => s.item.title === title)}{#if attachedSource}<button aria-label="Read {title} beside your note" onclick={() => openInMargin(attachedSource.id)}>{title}</button>{:else}<span>{title}</span>{/if}{/each}</div>
					<div class="source-tools"><button class="add-source" aria-expanded={addingSource} onclick={() => addingSource ? (addingSource = false) : void addSource()}>{addingSource ? 'Close source picker' : 'Add source'}</button></div></div>
					{#if addingSource}<div class="inline-sources" role="group" aria-label="Note sources"><SourcesProperty sources={active.sources} onChange={(sources) => changeProperties({ sources })} onOpen={(sourceId) => openInMargin(sourceId)} /></div>{/if}
					<PropertiesEditor note={active} articleTitle={studySources.find((source) => source.id === active.articleId)?.item.title ?? ''} showSources={!addingSource} suggestions={allTags} onChange={changeProperties} onOpen={(sourceId) => openInMargin(sourceId)} />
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
			<footer class="writing-footer">
				<span role="status" aria-live="polite">{awaitingSource ? 'No note created yet.' : countsText}</span>
				{#if notice}<span class="save-notice">{notice}</span>{/if}
				{#if vaultPhase === 'error' || vaultPhase === 'conflict'}
					<p class="vault-warning" role="alert">{vaultPhase === 'error' ? vaultStatus : 'Vault conflict needs review. Compare the versions above.'}</p>
				{:else if vaultPhase !== 'idle'}
					<details class="vault-feedback"><summary><span role="status">{vaultPhase === 'saving' ? 'Saving to vault…' : 'Last vault save succeeded'}</span></summary><p>{vaultStatus}</p></details>
				{/if}
				<button class="quiet" onclick={download}>Download .md</button>
			</footer>
		</main>

		{#if marginOpen}
			<StudyMargin {notes} {marks} {activeId} {referenceId} {awaitingSource} {inspectingSource} {commentSources} {countsText} {intensity} bind:marginTab bind:splitSourceId bind:marginWidth bind:dragKeep onOpenSources={openSources} onClose={closeMargin} onBackReference={backFromReference} onOpenLinked={openLinkedNote} onKeep={keep} onEditReference={writeIn} onCreate={createMark} onChangeNote={changeMarkNote} onDelete={deleteMark} onPopOut={readArticle} onAttachSource={changeProperties} onAddSource={() => { if (window.innerWidth <= 900) marginOpen = false; void addSource(); }} onSetAside={setAside} onInspect={inspectMark} onOpenInMargin={openInMargin} onOpenReference={openAsReference} onReorderKept={reorderKept} />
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
