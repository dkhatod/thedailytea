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
	import { noteLink } from '../studies/notebook/noteLinks';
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
		onCreate: (title?: string) => void;
		onDelete: (key: string) => void;
		onChange: (key: string, patch: { title?: string; body?: string }) => void;
		onKeepMark?: (highlightId: string) => Promise<boolean>;
		onReleaseMark?: (highlightId: string) => Promise<boolean>;
		onReleaseSource?: (itemId: string) => void;
		onKeepSource?: (itemId: string) => Promise<boolean>;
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
		onReleaseSource,
		onKeepSource
	}: Props = $props();

	let query = $state('');
	let remembered = $state(deviceLayout(defaultView()));
	let searchInput = $state<HTMLInputElement>();
	let searchFocused = $state(false);
	let searchArea = $state<HTMLDivElement>();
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
	let dragging = $state<string | null>(null);
	let dragOriginal: string[] = [];
	let dragCommitted = false;
	let tabAnnouncement = $state('');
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
		wiki ? rankForLink(studyNotes.filter((note) => note.id !== activeKey && note.linkId), wiki.query, 4) : []
	);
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
		if (!searchArea?.contains(document.activeElement)) searchFocused = false;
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

	function moveTab(key: string, target: number): void {
		const from = tabs.indexOf(key);
		if (from < 0 || target < 0 || target >= tabs.length || from === target) return;
		const next = [...tabs];
		next.splice(from, 1);
		next.splice(target, 0, key);
		openKeys = next;
	}

	function startTabDrag(event: DragEvent, key: string): void {
		if (!(event.target instanceof Element) || event.target.closest('.tab-close') || !event.dataTransfer) {
			event.preventDefault();
			return;
		}
		dragging = key;
		dragOriginal = [...tabs];
		dragCommitted = false;
		event.dataTransfer.effectAllowed = 'move';
		event.dataTransfer.setData('text/plain', key);
	}

	function hoverTab(event: DragEvent, key: string): void {
		if (!dragging || !event.dataTransfer || !tabs.includes(dragging)) return;
		event.preventDefault();
		event.dataTransfer.dropEffect = 'move';
		moveTab(dragging, tabs.indexOf(key));
	}

	function finishTabDrag(): void {
		if (dragging && !dragCommitted) {
			const current = tabs;
			openKeys = [...dragOriginal.filter((key) => current.includes(key)), ...current.filter((key) => !dragOriginal.includes(key))];
		}
		dragging = null;
	}

	function tabKeys(event: KeyboardEvent, key: string): void {
		if (event.altKey && event.shiftKey && !event.ctrlKey && !event.metaKey && (event.key === 'ArrowLeft' || event.key === 'ArrowRight')) {
			event.preventDefault();
			const target = tabs.indexOf(key) + (event.key === 'ArrowLeft' ? -1 : 1);
			if (target >= 0 && target < tabs.length) {
				const tab = event.currentTarget as HTMLElement;
				moveTab(key, target);
				tabAnnouncement = `${notes.find((note) => note.key === key)?.title || 'Untitled note'} moved to position ${target + 1} of ${tabs.length}.`;
				void tick().then(() => tab.focus());
			}
			return;
		}
		if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
		const index = tabs.indexOf(key);
		const next = event.key === 'Home' ? 0 : event.key === 'End' ? tabs.length - 1
			: event.key === 'ArrowLeft' ? Math.max(0, index - 1)
				: event.key === 'ArrowRight' ? Math.min(tabs.length - 1, index + 1) : null;
		if (next === null) return;
		event.preventDefault();
		open(tabs[next]);
		void focusActiveTab();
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
		wiki = open > closed ? { query: before.slice(open + 2), start: open, caret } : null;
	}

	async function insertLink(key: string): Promise<void> {
		const target = notes.find((note) => note.key === key);
		if (!wiki || !active || !target?.id) return;
		const body = active.body;
		const link = noteLink(target.id, target.title);
		const next = `${body.slice(0, wiki.start)}${link}${body.slice(wiki.caret)}`;
		const caret = wiki.start + link.length;
		wiki = null;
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
			void tick().then(() => searchInput?.focus());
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

	function flushPendingTitle(): void {
		if (!pendingTitle) return;
		const { key, title } = pendingTitle;
		pendingTitle = null;
		onChange(key, { title });
	}

	function commitTitle(key: string, field: HTMLTextAreaElement): void {
		if (titleDraft?.key !== key) return;
		const note = notes.find((candidate) => candidate.key === key);
		const title = titleDraft.value.trim().replace(/\s+/g, ' ');
		titleDraft = null;
		if (!note) return;
		field.value = title || note.title;
		if (title && title !== note.title) {
			if (pointerSelecting) {
				flushPendingTitle();
				pendingTitle = { key, title };
			} else onChange(key, { title });
		}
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
			field.value = notes.find((note) => note.key === key)?.title ?? '';
			field.blur();
		}
	}
</script>

<svelte:window bind:innerWidth={viewportWidth} onkeydowncapture={onWindowShortcut} onkeydown={onWindowKeydown} onpointerdown={(event) => { pointerSelecting = true; closeViewMenu(event); }} onpointerup={() => { pointerSelecting = false; setTimeout(flushPendingTitle, 0); }} onpointercancel={() => { settleSearchFocus(); flushPendingTitle(); }} onclick={() => { settleSearchFocus(); flushPendingTitle(); }} />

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
					<h2>All notes <span>{notes.length}</span></h2>
				</div>
				<button class="icon-button" aria-label="Close library" onclick={() => closePane('library')}>×</button>
			</div>
			<div class="search-area" bind:this={searchArea} onfocusin={() => (searchFocused = true)} onfocusout={(event) => { if (!pointerSelecting && !searchArea?.contains(event.relatedTarget as Node)) searchFocused = false; }}>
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
			<button class="new-note" aria-label="New note" onclick={() => createNote()}>＋ New note</button>
			<div class="library-list">
				{#each visible as note (note.key)}
					<div class="library-row" class:selected={note.key === activeKey} role="presentation" oncontextmenu={(event) => openContextMenu(event, note.key)}>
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
						<button class="reference-jump note-actions" aria-label="Actions for {note.title || 'Untitled note'}" aria-haspopup="menu" aria-expanded={contextMenu?.key === note.key} onclick={(event) => void openContextMenu(event, note.key)}>⋯</button>
						<button class="reference-jump" aria-label="Read {note.title || 'Untitled note'} in the margin" title="Read in the margin" onclick={() => readReference(note.key)}>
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
					<div class="note-tabs" role="tablist" aria-label="Open notes" aria-describedby="tab-move-help">
						<span id="tab-move-help" class="sr-only">Drag tabs to rearrange. On a focused tab, press Alt Shift and left or right arrow to move it.</span>
						<span class="sr-only" role="status" aria-live="polite">{tabAnnouncement}</span>
						{#each tabs as key (key)}
							{@const tab = notes.find((note) => note.key === key)}
							{#if tab}
								<div class="note-tab" class:active={key === activeKey} class:dragging={key === dragging} role="presentation" oncontextmenu={(event) => openContextMenu(event, key)}
									draggable="true" ondragstart={(event) => startTabDrag(event, key)} ondragover={(event) => hoverTab(event, key)}
									ondrop={(event) => { if (dragging && event.dataTransfer?.getData('text/plain') === dragging) { event.preventDefault(); dragCommitted = true; } }} ondragend={finishTabDrag}>
									<button
										role="tab"
										aria-selected={key === activeKey}
										title="Drag to rearrange; Alt Shift + arrow moves this tab"
										tabindex={key === activeKey ? 0 : -1}
										onkeydown={(event) => tabKeys(event, key)}
										onclick={() => open(key)}
									>
										<span>{tab.title || 'Untitled note'}</span>
									</button>
									<button
										class="tab-close"
										aria-label="Close {tab.title || 'Untitled note'} tab"
										title={tabs.length <= 1 ? 'Keep one note open' : 'Close tab'}
										disabled={tabs.length <= 1}
										onclick={() => closeTab(key)}>×</button
									>
								</div>
							{/if}
						{/each}
						<button class="note-tab-add" aria-label="New note" title="New note" onclick={() => createNote()}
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
								oninput={(event) => (titleDraft = { key: titleKey, value: event.currentTarget.value })}
								onblur={(event) => commitTitle(titleKey, event.currentTarget)}
								onkeydown={(event) => keyTitle(event, titleKey)}
							></textarea>
						{/key}
					{/if}

					{#if active.error}
						<p class="save-notice" role="alert">{active.error}</p>
					{/if}

					{#if activeStudy}
						<details class="writing-sources">
							<summary>Sources</summary>
							{#if kept?.sources.length}<p>{kept.sources.length} attached {kept.sources.length === 1 ? 'source' : 'sources'}</p>{/if}
							<button class="quiet" onclick={(event) => discoverSources(event.currentTarget)}>Add source</button>
						</details>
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
				<div class="start-writing">
					<h1 id="writing-title" tabindex="-1">Nothing open</h1>
					<!-- One "New note" control, in the library: two of them made the same
					     action ambiguous to a reader and to a test. -->
					<p>Pick a note from the library, or start a new one with ＋ New note.</p>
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
				<NotebookMargin bind:this={margin} noteKey={activeKey} {notes} {referenceKey} onReadNote={readReference} onBackReference={backReference} onEditReference={editReference} {kept} loading={keptLoading} problem={keptProblem} onRetry={onRetryKept} onChanged={onKeptChange} onClose={() => closePane('margin')} {onKeepMark} {onReleaseMark} {onReleaseSource} {onKeepSource} userId={preferences.userId} onPopOut={(identity) => (popOut = identity)} />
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
	.writing-sources { margin: 8px 0 16px; color: var(--n-muted); font: 13px/1.5 system-ui, sans-serif; }
	.writing-sources summary { cursor: pointer; font-weight: 500; }
	.writing-sources p { margin: 8px 0; }
	.writing-sources button { margin-top: 6px; }
	@media (hover: none), (pointer: coarse) { .writing-sources button { min-height: 44px; } }
	.writing-document { width: 100%; max-width: var(--notebook-page-width); margin-inline: auto; }
	.writing-document > h1 { margin: 0 0 24px; font: 600 clamp(27px, 2.6vw, 42px)/1.14 var(--notebook-writing-font); letter-spacing: -.025em; overflow-wrap: anywhere; }
	.note-tab.dragging { opacity: 0.55; }
	.writing-document .editable-title { font-family: var(--notebook-writing-font); }
	.notebook-study .library-row .library-note { padding-inline-end: 80px; }
	.reference-jump.note-actions { right: 39px; font: 18px/1 system-ui, sans-serif; }
	.property-hints { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 8px; }
	.property-hints button { padding: 4px 8px; border: 1px solid var(--n-line); border-radius: 6px; background: var(--n-note); color: var(--n-fg); font: 11px/1.4 system-ui, sans-serif; }
	@media (hover: none), (pointer: coarse) {
		.reference-jump { width: 44px; height: 44px; top: 5px; }
		.notebook-study .library-row .library-note { padding-inline-end: 106px; }
		.reference-jump.note-actions { right: 53px; }
		.search-area button, .search-field input, .library-sort select, .context-menu button, .new-note { min-width: 44px; min-height: 44px; }
		.library-sort select { height: 44px; }
	}
</style>
