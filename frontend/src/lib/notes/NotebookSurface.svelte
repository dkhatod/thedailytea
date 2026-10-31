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
	import { warmRoute } from '../nav/preload';
	import NoteEditor from '../studies/notebook/NoteEditor.svelte';
	import type { NoteEditorHandle } from '../studies/notebook/editorTypes';
	import CommandPalette from '../studies/notebook/CommandPalette.svelte';
	import NoteText from '../studies/notebook/NoteText.svelte';
	import PropertiesEditor from '../studies/notebook/PropertiesEditor.svelte';
	import TokenField from '../studies/notebook/TokenField.svelte';
	import { rankForLink } from '../studies/notebook/model';
	import { noteLink, resolveNoteLink } from '../studies/notebook/noteLinks';
	import type { KeptMaterial } from '../api/notes';
	import { loadKept } from '../api/notes';
	import { keptByNote, once } from './readingCache';
	import { notesKeepingMark } from './keptSearch';
	import { asStudyNote, editSources, patchFromStudy, tagsOf } from './adapter';
	import type { NoteDraft } from './syncQueue';
	import NotebookAppearance from './NotebookAppearance.svelte';
	import NotebookMargin from './NotebookMargin.svelte';
	import NotebookLibrary from './NotebookLibrary.svelte';
	import NotebookTabs from './NotebookTabs.svelte';
	import WritingTools from './WritingTools.svelte';
	import ReadingSuggestion from './ReadingSuggestion.svelte';
	import type { ReadingContext } from './readingContext';
	import PopOutReader from './PopOutReader.svelte';
	import type { SourceIdentity } from '../api/itemVersions';
	import { accentColor, defaultView, deviceLayout, deviceStorageKey, legacyAppearance, readDeviceLayout, writingFonts, type AccountAppearance } from './preferences';
	import type { NotebookPreferences } from './preferencesStore.svelte';

	interface Props {
		preferences: NotebookPreferences;
		notes: NoteDraft[];
		activeKey: string | null;
		kept?: KeptMaterial | null;
		/** Pinned ids as the reader's controller folds them: server list + unconfirmed pins. */
		pinnedIds?: string[];
		keptLoading?: boolean;
		keptProblem?: string | null;
		onRetryKept?: () => void;
		onKeptChange?: () => void;
		loading?: boolean;
		unreachable?: boolean;
		/** Where the reader came from. Absent in hosts that are not the paper. */
		backHref?: string | null;
		readingContext?: ReadingContext | null;
		onSelect: (key: string) => void;
		onCreate: (title?: string) => void;
		onDelete: (key: string) => void;
		onChange: (key: string, patch: { title?: string; body?: string; properties?: Record<string, unknown>[] }) => void;
		onTitleDirtyChange?: (dirty: boolean) => void;
		/** Paint a pin, or drop it. One call: the reader's intent, not a request. */
		onTogglePin?: (highlightId: string) => void;
		/** Highlights this note has set aside, as one owner sees them. */
		asideIds?: string[];
		onToggleAside?: (highlightId: string) => void;
		/** Marks with a mutation out, for a quiet aria-busy. */
		pinnedPending?: string[];
		onReleaseSource?: (itemId: string) => void;
		onKeepSource?: (itemId: string) => Promise<boolean>;
		/** Warm a note's kept material before the reader opens it. */
		onPrefetchNote?: (id: string | null) => void;
	}

	let {
		preferences,
		notes,
		activeKey,
		kept = null,
		pinnedIds,
		keptLoading = false,
		keptProblem = null,
		onRetryKept,
		onKeptChange,
		loading = false,
		unreachable = false,
		backHref = null,
		readingContext = null,
		onSelect,
		onCreate,
		onDelete,
		onChange,
		onTitleDirtyChange,
		onTogglePin,
		asideIds = [],
		onToggleAside,
		pinnedPending = [],
		onReleaseSource,
		onKeepSource,
		onPrefetchNote
	}: Props = $props();

	let remembered = $state(deviceLayout(defaultView()));
	let library = $state<NotebookLibrary>();
	// Blur precedes click. Keep inline help stable until a pointer action lands.
	let pointerSelecting = false;
	let contextTrigger: HTMLElement | null = null;
	let contextMenuElement = $state<HTMLDivElement>();
	let actionProblem = $state('');
	let contextMenu = $state<{ x: number; y: number; key: string } | null>(null);
	let sortBy = $state<'edited' | 'created' | 'title'>('edited');
	const view = $derived({ ...preferences.appearance, ...remembered });
	let legacy = $state<AccountAppearance | null>(null);
	const theme = $derived(view.theme);
	const density = $derived(view.density);
	const sourceMode = $derived(view.sourceMode);
	let rendered = $state(false);
	let readingTarget: string | null = null;
	let paletteOpen = $state(false);
	let paletteMode = $state<'all' | 'notes'>('all');
	let paletteReturnFocus: HTMLElement | null = null;
	let editor = $state<NoteEditorHandle>();
	let margin = $state<NotebookMargin>();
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
			sortBy = remembered.sortBy ?? 'edited';
			preferencesLoaded = userId !== null;
		});
	});

	// The reader's way back is a route load of its own (the edition, its pages and
	// the reading position). Warm it while the writer is writing, so returning to
	// the paper is instant too.
	$effect(() => {
		// Only the way back to reading: a list of notes does not need `/home` fetched.
		if (readingContext && backHref) warmRoute(backHref);
	});

	$effect(() => {
		const userId = preferences.userId;
		if (!preferencesLoaded || !userId) return;
		try {
			localStorage.setItem(deviceStorageKey(userId), JSON.stringify({
				libraryOpen: libraryOverlay ? remembered.libraryOpen : libraryOpen,
				marginOpen: marginOverlay ? remembered.marginOpen : marginOpen,
				marginWidth,
				sortBy
			}));
		} catch {
			// Optional geometry cannot stop note content or account appearance saving.
		}
	});

	function toggleLibrary(): void {
		libraryOpen = !libraryOpen;
		if (libraryOpen && marginOverlay) marginOpen = false;
	}

	async function discoverSources(invoker: HTMLElement): Promise<void> {
		referenceTrail = null;
		marginOpen = true;
		if (marginOverlay) libraryOpen = false;
		await tick();
		await margin?.openDiscovery(invoker);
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

	function createNote(title?: string): void {
		referenceTrail = null;
		onCreate(title);
		if (libraryOverlay) libraryOpen = false;
		if (marginOverlay) marginOpen = false;
		void focusWriting();
	}

	async function closePalette(accepted = false): Promise<void> {
		paletteOpen = false;
		if (accepted) { paletteReturnFocus = null; return; }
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
	/** Where the open `[[` caret sits, so the picker hangs under it and not mid-flow. */
	let wikiAt = $state<{ left: number; top: number } | null>(null);
	let referenceTrail = $state<{ owner: string; keys: string[] } | null>(null);
	const referenceKey = $derived(referenceTrail?.owner === activeKey ? referenceTrail?.keys.at(-1) ?? null : null);
	/** The margin's width, dragged from its edge (the study's `--margin-width`). */
	let marginWidth = $state(380);

	const active = $derived(notes.find((note) => note.key === activeKey) ?? null);

	/** The desk greets by the hour, so an empty desk feels like a place, not a gap. */
	const partOfDay = $derived.by(() => {
		const hour = new Date().getHours();
		if (hour < 5) return 'Still up';
		if (hour < 12) return 'Good morning';
		if (hour < 18) return 'Good afternoon';
		return 'Good evening';
	});
	/** The three notes worth reopening, newest edit first. */
	const recentNotes = $derived(
		[...notes]
			.sort((a, b) => (Date.parse(b.updatedAt ?? '') || 0) - (Date.parse(a.updatedAt ?? '') || 0))
			.slice(0, 3)
	);
	/** First lines of a note, for the desk's short list. */
	const firstLine = (body: string): string =>
		body.replace(/[#>*_[\]]/g, '').split('\n').map((line) => line.trim()).find(Boolean) ?? 'No words yet.';

	const unsaved = $derived(notes.filter((note) => note.pending || note.error).length);
	// The desk's save state, folded into the notebook bar (the thin top ribbon used to
	// carry it, but it said nothing the bar below didn't already say). "Saved" — the
	// quiet default — is the only state that needs no words.
	const deskStatus = $derived(
		unreachable ? 'Not connected · your words stay here'
			: unsaved > 0 ? `Unsaved · ${unsaved}`
				: active?.error
					?? (preferences.status === 'load-error' ? 'Appearance unavailable'
						: preferences.status === 'save-error' ? 'Appearance not saved'
							: preferences.status === 'saving' ? 'Saving appearance…'
								: '')
	);

	/** Kept material warmed for other notes by a cross-note search, so `kept:` can match them. */
	let keptIndex = $state.raw<Map<string, KeptMaterial>>(new Map());
	const studyNotes = $derived(notes.map((note) => asStudyNote(note, note.key === activeKey ? kept : (note.id ? keptIndex.get(note.id) ?? null : null))));
	const activeStudy = $derived(active ? asStudyNote(active, kept) : null);
	const allTags = $derived([...new Set(notes.flatMap((note) => tagsOf(note.properties)))].sort());

	/**
	 * The magnifier on a comment: find the other notes that pinned that passage. Reads
	 * each note's kept material once (bounded, session-cached), then runs a `kept:`
	 * search in the library. A partial read still answers with what it could reach.
	 */
	async function findNotesKeeping(highlightId: string): Promise<void> {
		const next = new Map(keptIndex);
		await notesKeepingMark(
			highlightId,
			notes.map((note) => ({ key: note.key, id: note.id })),
			async (id) => {
				const material = await once(`kept:${id}`, keptByNote, () => loadKept(id));
				if (material) next.set(id, material);
				return material;
			}
		);
		keptIndex = next;
		if (!libraryOpen) libraryOpen = true;
		await tick();
		library?.searchFor(highlightId);
	}
	const linkSuggestions = $derived(
		wiki ? rankForLink(studyNotes.filter((note) => note.id !== activeKey && note.linkId), wiki.query, 4) : []
	);

	const canGoBack = $derived(past.length > 1);
	const canGoForward = $derived(future.length > 0);

	/** Selection never reorders the desk; discard tabs only when their note is gone. */
	const tabs = $derived.by(() => {
		const known = new Set(notes.map((note) => note.key));
		const keys = openKeys.filter((key) => known.has(key));
		if (activeKey && !keys.includes(activeKey)) keys.push(activeKey);
		return keys;
	});

	// Link offsets and Read mode belong to one writing target. Create/delete can
	// change that target without calling open(), so reset at the identity boundary.
	$effect(() => {
		const key = activeKey;
		untrack(() => {
			if (referenceTrail?.owner !== key) referenceTrail = null;
			wiki = null;
			wikiAt = null;
			rendered = key !== null && readingTarget === key;
			readingTarget = null;
		});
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

	async function readReference(key: string): Promise<void> {
		if (!activeKey || !notes.some(note => note.key === key)) return;
		const previous = referenceTrail?.owner === activeKey ? referenceTrail.keys : [];
		if (previous.at(-1) !== key) referenceTrail = { owner: activeKey, keys: [...previous, key] };
		marginOpen = true;
		if (libraryOverlay) libraryOpen = false;
		wiki = null;
		wikiAt = null;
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
	async function openContextMenu(event: MouseEvent, key: string): Promise<void> {
		event.preventDefault();
		event.stopPropagation();
		const target = event.currentTarget as HTMLElement;
		contextTrigger = target.matches('button') ? target : target.querySelector<HTMLElement>('button');
		const rect = target.getBoundingClientRect();
		contextMenu = {
			x: Math.max(8, Math.min(event.clientX || rect.left, window.innerWidth - 210)),
			y: Math.max(8, Math.min(event.clientY || rect.bottom, window.innerHeight - 260)),
			key
		};
		await tick();
		contextMenuElement?.querySelector<HTMLElement>('button')?.focus();
	}
	async function closeContextMenu(restore = false): Promise<void> {
		contextMenu = null;
		if (!restore) return;
		await tick();
		if (contextTrigger?.isConnected && !contextTrigger.closest('[inert]')) contextTrigger.focus();
		else void focusWriting();
	}
	function menuKeydown(event: KeyboardEvent): void {
		const buttons = [...(contextMenuElement?.querySelectorAll<HTMLButtonElement>('button') ?? [])];
		const current = buttons.indexOf(document.activeElement as HTMLButtonElement);
		const index = event.key === 'Home' ? 0 : event.key === 'End' ? buttons.length - 1
			: event.key === 'ArrowDown' ? (current + 1) % buttons.length
				: event.key === 'ArrowUp' ? (current - 1 + buttons.length) % buttons.length : null;
		if (index === null) return;
		event.preventDefault();
		buttons[index]?.focus();
	}
	function settleSearchFocus(): void {
		pointerSelecting = false;
		library?.settleSearchFocus();
	}
	/** A tab without switching: the active note stays where it is. */
	function openTab(key: string): void {
		if (!openKeys.includes(key)) openKeys = [...openKeys, key];
	}
	async function copyLink(key: string): Promise<void> {
		const note = notes.find((candidate) => candidate.key === key);
		contextMenu = null;
		if (!note?.id) return;
		try {
			if (!navigator.clipboard) throw new Error('Clipboard unavailable');
			await navigator.clipboard.writeText(noteLink(note.id, note.title));
			actionProblem = '';
		} catch {
			actionProblem = 'Could not copy the link. Clipboard access is unavailable.';
		}
		void closeContextMenu(true);
	}
	$effect(() => {
		if (!contextMenu) return;
		function dismiss(event: MouseEvent): void {
			if (!(event.target instanceof Element) || !event.target.closest('.context-menu')) contextMenu = null;
		}
		document.addEventListener('click', dismiss);
		return () => document.removeEventListener('click', dismiss);
	});

	function open(key: string, record = true, read = false): void {
		referenceTrail = null;
		wiki = null;
		wikiAt = null;
		readingTarget = read ? key : null;
		rendered = read;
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
		if (tabs.length <= 1) return; // Keep one writing target; closing is not deleting.
		const index = tabs.indexOf(key);
		const remaining = tabs.filter((open) => open !== key);
		openKeys = remaining;
		if (key === activeKey) open(remaining[Math.max(0, index - 1)], false);
		void focusActiveTab();
	}

	async function focusActiveTab(): Promise<void> {
		await tick();
		document.querySelector<HTMLButtonElement>('.note-tabs [aria-selected="true"]')?.focus();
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
	 * replaces the typed fragment with a persisted-ID link. Offsets come from the
	 * editor's own caret, never from a guess.
	 */
	function onChangeBody(key: string, value: string): void {
		onChange(key, { body: value });
		const caret = editor?.selectionStart ?? value.length;
		const before = value.slice(0, caret);
		const open = before.lastIndexOf('[[');
		const closed = before.lastIndexOf(']]');
		const next = open > closed ? { query: before.slice(open + 2), start: open, caret } : null;
		wiki = next;
		wikiAt = next ? caretSpot() : null;
	}

	/** The caret's on-screen spot. The picker is `position: fixed`, so it must be told
	 *  where to sit; otherwise it falls back to its static flow position and floats. */
	function caretSpot(): { left: number; top: number } | null {
		const rect = editor?.caretRect?.();
		if (!rect) return null;
		return {
			left: Math.max(8, Math.min(rect.left, window.innerWidth - 308)),
			top: rect.bottom + 6
		};
	}

	/** A `[[link]]` clicked in the live editor opens the note it names, in the writing
	 *  surface the reader is already in. A link that names no note is left alone. */
	function followLink(link: string): boolean {
		const note = resolveNoteLink(link, studyNotes);
		if (!note) return false;
		commitTitleBeforeFollowing();
		open(note.id, true);
		return true;
	}

	/**
	 * A click on a link the editor follows cancels its own mousedown, so the title
	 * field never blurs and a typed title would be dropped. Commit it here, before
	 * `open` swaps the writing target: the switch re-renders the surface, so a
	 * title left for the window's pointerup handler would never be flushed.
	 * A link that goes nowhere returns before this runs and keeps the normal blur.
	 */
	function commitTitleBeforeFollowing(): void {
		if (!titleDraft) return;
		const draft = titleDraft;
		const note = notes.find((candidate) => candidate.key === draft.key);
		titleDraft = null;
		const title = draft.value.trim().replace(/\s+/g, ' ');
		if (note && title && title !== note.title) {
			flushPendingTitle();
			onChange(draft.key, { title });
		}
		reportTitleDirty();
	}

	async function insertLink(key: string): Promise<void> {
		const target = notes.find((note) => note.key === key);
		if (!wiki || !active || !target?.id) return;
		const body = active.body;
		const link = noteLink(target.id, target.title, notes);
		const next = `${body.slice(0, wiki.start)}${link}${body.slice(wiki.caret)}`;
		const caret = wiki.start + link.length;
		wiki = null;
		wikiAt = null;
		onChange(active.key, { body: next });
		// Wait for the editor's value synchronization before restoring its selection.
		const owner = active.key;
		await tick();
		if (activeKey !== owner) return;
		editor?.focus();
		editor?.setSelectionRange(caret, caret);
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

	/** Capture only notebook shortcuts before editor keymaps can edit the note. */
	function onWindowShortcut(event: KeyboardEvent): void {
		if (event.defaultPrevented || event.isComposing || event.keyCode === 229 || event.altKey || event.getModifierState('AltGraph')) return;
		if (!(event.metaKey || event.ctrlKey)) return;
		const key = event.key.toLowerCase();
		if (key === 'k' && !event.shiftKey) {
			event.preventDefault();
			paletteOpen = false;
			paletteReturnFocus = null;
			libraryOpen = true;
			if (marginOverlay) marginOpen = false;
			void tick().then(() => library?.focusSearch());
		} else if ((key === 'p' && event.shiftKey) || (key === 'o' && !event.shiftKey)) {
			event.preventDefault();
			if (!paletteOpen) paletteReturnFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
			paletteMode = key === 'o' ? 'notes' : 'all';
			paletteOpen = true;
		}
	}

	function onWindowKeydown(event: KeyboardEvent): void {
		// The palette/editor owns keys it handled; Escape dismisses only one layer.
		if (event.defaultPrevented || event.isComposing || event.keyCode === 229) return;
		if (contextMenu && (event.key === 'Escape' || event.key === 'Tab')) {
			event.preventDefault();
			void closeContextMenu(true);
			return;
		}
		if (event.key === 'Escape') {
			if (viewMenu?.open) {
				viewMenu.open = false;
				viewMenu.querySelector('summary')?.focus();
			} else if (marginOpen && margin?.handleEscape(event)) { event.preventDefault(); return; }
			else if (marginOpen && marginOverlay) void closePane('margin');
			else if (libraryOpen && libraryOverlay) void closePane('library');
		}
	}

	let titleDraft = $state<{ key: string; value: string } | null>(null);
	let pendingTitle: { key: string; title: string } | null = null;

	function reportTitleDirty(): void {
		const note = notes.find((candidate) => candidate.key === titleDraft?.key);
		const pending = notes.find((candidate) => candidate.key === pendingTitle?.key);
		onTitleDirtyChange?.(Boolean((note && titleDraft && titleDraft.value !== note.title) || (pending && pendingTitle && pendingTitle.title !== pending.title)));
	}

	function flushPendingTitle(): void {
		if (!pendingTitle) return;
		const { key, title } = pendingTitle;
		pendingTitle = null;
		onChange(key, { title });
		reportTitleDirty();
	}

	function commitTitle(key: string, field: HTMLTextAreaElement): void {
		if (titleDraft?.key !== key) return;
		const note = notes.find((candidate) => candidate.key === key);
		const title = titleDraft.value.trim().replace(/\s+/g, ' ');
		titleDraft = null;
		if (!note) { reportTitleDirty(); return; }
		field.value = title || note.title;
		if (title && title !== note.title) {
			if (pointerSelecting) {
				flushPendingTitle();
				pendingTitle = { key, title };
			} else onChange(key, { title });
		}
		reportTitleDirty();
	}

	function keyTitle(event: KeyboardEvent, key: string): void {
		if (event.isComposing || event.keyCode === 229) return;
		const field = event.currentTarget as HTMLTextAreaElement;
		if (event.key === 'Enter') {
			event.preventDefault();
			commitTitle(key, field);
			field.blur();
			editor?.focus();
		} else if (event.key === 'Escape') {
			event.preventDefault();
			event.stopPropagation();
			titleDraft = null;
			reportTitleDirty();
			field.value = notes.find((note) => note.key === key)?.title ?? '';
			field.blur();
		}
	}

	/**
	 * Sources are one editable list. A title that is a real attachment is detached on
	 * the server; the rest live in the `sources` property, so the reader can type a
	 * source the catalog does not have. Attachment identity is never lost.
	 */
	function changeSources(next: string[]): void {
		if (!active || !activeStudy) return;
		const { release, properties } = editSources(
			next,
			kept?.sources ?? [],
			activeStudy.sources,
			activeStudy.properties ?? []
		);
		for (const itemId of release) onReleaseSource?.(itemId);
		onChange(active.key, patchFromStudy({ properties }, active.properties));
	}
</script>

<svelte:window bind:innerWidth={viewportWidth} onkeydowncapture={onWindowShortcut} onkeydown={onWindowKeydown} onpointerdown={(event) => { pointerSelecting = true; closeViewMenu(event); }} onpointerup={() => { pointerSelecting = false; setTimeout(flushPendingTitle, 0); }} onpointercancel={() => { settleSearchFocus(); flushPendingTitle(); }} onclick={() => { settleSearchFocus(); flushPendingTitle(); }} />

{#snippet sourcesSlot()}
	<div class="sources-row">
		<TokenField values={activeStudy?.sources ?? []} label="Sources" placeholder="Add source…" onChange={changeSources} />
		<button class="quiet sources-add" onclick={(event) => discoverSources(event.currentTarget)}>Add source…</button>
	</div>
{/snippet}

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
	<header class="notebook-bar" data-unsaved={unsaved}>
		{#if backHref}<a class="quiet" href={backHref} data-sveltekit-preload-code="eager">{readingContext?.versionId ? '← Return to article' : readingContext ? '← Return to paper' : '← Home'}</a>{/if}
		<div class="bar-context">
			<span class="brand">Notebook</span>
			<span class="bar-divider" aria-hidden="true">|</span>
			<span class="count">{notes.length} notes</span>
			{#if deskStatus}
				<span class="bar-divider" aria-hidden="true">|</span>
				<span class="bar-status" role="status">{deskStatus}</span>
			{/if}
		</div>
		<div class="bar-tools">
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
		</div>
	</header>

	<div class={['notebook-workspace', { 'library-open': libraryOpen, 'margin-open': marginOpen }]}>
		{#if !libraryOpen}
			<button class="library-spine" aria-label="Notes library" title="Open all notes" onclick={toggleLibrary}>
				<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h7v15H4zM13 5h7v15h-7z" /></svg>
				<span class="spine-copy" aria-hidden="true">All notes</span>
			</button>
		{/if}
		<NotebookLibrary bind:this={library} {notes} {studyNotes} {activeKey} {allTags}
			open={libraryOpen} inert={marginOpen && marginOverlay} {loading} {actionProblem}
			bind:sortBy onClose={() => closePane('library')}
			onCreate={createNote} onOpen={open} onReadReference={readReference} onContextMenu={openContextMenu}
			onPrefetch={onPrefetchNote}
			isPointerSelecting={() => pointerSelecting} />

		<main class="writing-panel" id="writing-panel" inert={(libraryOpen && libraryOverlay) || (marginOpen && marginOverlay)}>
			{#if active}
				<div class="note-bar">
					<NotebookTabs {notes} {activeKey} {tabs} {canGoBack} {canGoForward}
						onOpen={open} onClose={closeTab} onMove={(keys) => (openKeys = keys)}
						onBack={back} onForward={forward} onCreate={createNote} onContextMenu={openContextMenu} />
					<WritingTools {rendered} {sourceMode} ready={preferences.ready} onRead={() => (rendered = !rendered)} onSource={() => preferences.edit({ sourceMode: !sourceMode })} onDelete={() => onDelete(active.key)} />
				</div>

				<div class="writing-scroll">
					<div class="writing-document">
					{#if !rendered && readingContext?.versionId}<ReadingSuggestion context={readingContext} noteKey={active.key} ready={Boolean(active.id && kept && !keptProblem && preferences.userId)} {kept} onAttach={onKeepSource} />{/if}
					{#if rendered}
						<h1 id="writing-title" tabindex="-1">{active.title || 'Untitled note'}</h1>
						<div class="note-preview">
							<!-- The study's reader: inline marks, and `[[links]]` that open the
							     note they name, with a preview on hover. -->
							<NoteText
								body={active.body || 'Your thoughts will appear here.'}
								notes={studyNotes}
								onOpen={(id) => open(id, true, true)}
							/>
						</div>
					{:else}
						<label class="sr-only" for="writing-title">Note title</label>
						{#key active.key}
							{@const titleKey = active.key}
							<textarea
								class="editable-title"
								id="writing-title"
								rows="2"
								maxlength="200"
								aria-label="Note title"
								value={titleDraft?.key === titleKey ? titleDraft.value : active.title}
								oninput={(event) => { titleDraft = { key: titleKey, value: event.currentTarget.value }; reportTitleDirty(); }}
								onblur={(event) => commitTitle(titleKey, event.currentTarget)}
								onkeydown={(event) => keyTitle(event, titleKey)}
							></textarea>
						{/key}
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
								sourcesSlot={sourcesSlot}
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
								onLinkClick={followLink}
								onReady={(handle) => (editor = handle)}
							/>
						</div>
						{#if wiki && linkSuggestions.length}
							<div class="wiki-picker" aria-label="Link a note" style:left="{wikiAt?.left ?? 8}px" style:top="{wikiAt?.top ?? 0}px">
								{#each linkSuggestions as note (note.id)}
									<button aria-label="Link {note.title}" onclick={() => insertLink(note.id)}>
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
				<div class="start-writing desk-start">
					<p class="desk-greeting">{partOfDay}</p>
					<h1 id="writing-title" tabindex="-1">A quiet desk</h1>
					<p class="desk-copy">Somewhere to keep what you notice. Nothing here is public.</p>
					<!-- One "New note" control, in the library: two of them made the same
					     action ambiguous to a reader and to a test. -->
					<button class="desk-new" aria-label="Start a note" onclick={() => createNote()}>＋ New note</button>
					{#if recentNotes.length}
						<section class="desk-recent" aria-label="Pick up where you left off">
							<h2>Pick up where you left off</h2>
							{#each recentNotes as note (note.key)}
								<button class="desk-recent-row" onclick={() => open(note.key)}>
									<strong>{note.title || 'Untitled note'}</strong>
									<span>{firstLine(note.body)}</span>
								</button>
							{/each}
						</section>
					{:else}
						<p class="desk-keys">
							<span><kbd>⌘K</kbd> search your notes</span>
							<span><kbd>⌘N</kbd> start a new note</span>
						</p>
					{/if}
				</div>
			{/if}
		</main>

		<aside class="margin-pane" role="region" aria-label="Reference margin" hidden={!marginOpen} inert={!marginOpen}>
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
			{#key preferences.userId}
				<NotebookMargin bind:this={margin} noteKey={activeKey} {readingContext} {notes} {referenceKey} onReadNote={readReference} onBackReference={backReference} onEditReference={editReference} {kept} {pinnedIds} loading={keptLoading} problem={keptProblem} onRetry={onRetryKept} onChanged={onKeptChange} onClose={() => closePane('margin')} {onTogglePin} {asideIds} {onToggleAside} {pinnedPending} {onReleaseSource} {onKeepSource} userId={preferences.userId} onPopOut={(identity) => (popOut = identity)} onFind={findNotesKeeping} />
			{/key}
		</aside>
	</div>

	{#if contextMenu}
		{@const menu = contextMenu}
		<div class="context-menu" bind:this={contextMenuElement} role="menu" tabindex="-1" aria-label="Note actions" onkeydown={menuKeydown} onfocusout={(event) => { if (!event.currentTarget.contains(event.relatedTarget as Node)) contextMenu = null; }} style:left="{menu.x}px" style:top="{menu.y}px">
			<button role="menuitem" onclick={() => { open(menu.key); contextMenu = null; }}>Open</button>
			<button role="menuitem" onclick={() => { openTab(menu.key); contextMenu = null; }}>Open in a tab</button>
			<button role="menuitem" onclick={() => { readReference(menu.key); contextMenu = null; }}>Read in the margin</button>
			<button role="menuitem" disabled={!notes.find(note => note.key === menu.key)?.id} onclick={() => void copyLink(menu.key)}>Copy link</button>
			<button role="menuitem" class="danger" onclick={() => { onDelete(menu.key); contextMenu = null; }}>Delete note</button>
		</div>
	{/if}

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
		mode={paletteMode}
		notes={studyNotes}
		commands={[
			{ label: 'New note', hint: 'Command', run: () => createNote() },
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
		onOpenNote={(key) => { open(key); if (marginOverlay) marginOpen = false; void focusWriting(); }}
		onCreate={createNote}
	/>
</div>

<style>
	.margin-pane[hidden] { display: none; }
	.sources-row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
	.sources-add { padding: 2px 8px; }
	@media (hover: none), (pointer: coarse) { .sources-add { min-height: 44px; } }	/* An empty desk is a state, so it gets the same care as a written page:
	   centred on the writing column, one warm line, one primary action, and
	   either where you left off or the two keys that start anything. */
	.desk-start {
		flex: 1;
		display: grid;
		justify-items: center;
		align-content: center;
		gap: 0;
		min-height: 100%;
		padding: 40px 24px 72px;
		text-align: center;
	}
	.desk-greeting {
		margin: 0 0 10px;
		color: var(--n-accent);
		font: 600 11px/1 system-ui, sans-serif;
		letter-spacing: 0.14em;
		text-transform: uppercase;
	}
	.desk-start h1 {
		margin: 0 0 12px;
		font: 600 clamp(30px, 3vw, 40px)/1.15 var(--notebook-writing-font, 'Source Serif 4', Georgia, serif);
		letter-spacing: -0.02em;
	}
	.desk-copy {
		max-width: 34ch;
		margin: 0 0 26px;
		color: var(--n-muted);
		font: 400 14.5px/1.65 var(--notebook-writing-font, 'Source Serif 4', Georgia, serif);
		text-wrap: pretty;
	}
	.desk-new {
		height: 38px;
		padding: 0 20px;
		border: 1px solid var(--n-line);
		border-radius: 9px;
		background: var(--n-bg);
		color: var(--n-fg);
		font: 550 13px/1 system-ui, sans-serif;
		transition: border-color 120ms ease, background 120ms ease;
	}
	.desk-new:hover { border-color: var(--n-accent); color: var(--n-accent); background: var(--n-note); }
	.desk-recent, .desk-keys { width: min(340px, 100%); margin-top: 34px; }
	.desk-recent h2 {
		margin: 0 0 10px;
		color: var(--n-muted);
		font: 600 10px/1 system-ui, sans-serif;
		letter-spacing: 0.12em;
		text-transform: uppercase;
	}
	.desk-recent-row {
		display: grid;
		gap: 2px;
		width: 100%;
		padding: 9px 10px;
		border: 0;
		border-radius: 8px;
		background: transparent;
		color: var(--n-fg);
		text-align: left;
		transition: background 110ms ease;
	}
	.desk-recent-row:hover { background: var(--n-hover); }
	.desk-recent-row strong { font: 550 13.5px/1.4 system-ui, sans-serif; overflow-wrap: anywhere; }
	.desk-recent-row span { color: var(--n-muted); font: 400 11.5px/1.5 system-ui, sans-serif; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
	.desk-keys { display: grid; gap: 7px; color: var(--n-muted); font: 400 11.5px/1.5 system-ui, sans-serif; }
	.desk-keys span { display: flex; align-items: center; justify-content: center; gap: 7px; }
	.desk-keys kbd {
		padding: 2px 6px;
		border: 1px solid var(--n-line);
		border-radius: 5px;
		background: var(--n-bg);
		color: var(--n-fg);
		font: 550 10.5px/1.5 ui-monospace, SFMono-Regular, Menlo, monospace;
	}
	@media (hover: none), (pointer: coarse) { .desk-new { min-height: 44px; } }
	@media (prefers-reduced-motion: reduce) { .desk-new, .desk-recent-row { transition: none; } }
	.writing-document { width: 100%; max-width: var(--notebook-page-width); margin-inline: auto; }
	.writing-document > h1 { margin: 0 0 24px; font: 600 clamp(27px, 2.6vw, 42px)/1.14 var(--notebook-writing-font); letter-spacing: -.025em; overflow-wrap: anywhere; }
	.writing-document .editable-title { font-family: var(--notebook-writing-font); }
	@media (hover: none), (pointer: coarse) {
		.context-menu button { min-width: 44px; min-height: 44px; }
	}
</style>
