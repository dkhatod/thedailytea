<script lang="ts">
	/**
	 * The article reader (docs/reader-rebuild-design.md (Stories and annotations)).
	 *
	 * A distraction-free reading surface with its own palette, type and notes.
	 * It is not paper: the edition's grain and pressed ink stop at the overlay
	 * edge. Blocks are drawn here because a mark anchors to a *stored block
	 * index* (ADR-0014), so the element carrying `data-block-index` must be the
	 * block the offsets were measured against.
	 */
	import { tick, type Snippet } from 'svelte';
	import type { BodyBlock, EditionItem } from '../layout/types';
	import Media from '../renderers/Media.svelte';
	import { adBlockIndexes } from './adFilter';
	import { axisOfDelta, feedRun, TURN_TRAVEL, type GestureRun } from './gestures';
	import { createNote, keepMark, keepSource, loadNotes } from '../api/notes';
	import type { NoteRecord } from '../api/notes';
	import KeepPicker from '../notes/KeepPicker.svelte';
	import CommentCard from './CommentCard.svelte';
	import { layoutMargin } from './marginLayout';
	import { segmentBlock, type Mark, type MarkColour } from './marks';
	import { readBlockSelection, selectBlockContents } from './selection';
	import type { ArticleFont, ArticleTheme } from './settings';

	interface Props {
		item: EditionItem;
		marks: Mark[];
		textSize: number;
		theme: ArticleTheme;
		font: ArticleFont;
		timezone: string;
		onClose: () => void;
		/** Optional host actions; the default reader remains unchanged. */
		headerTools?: Snippet<[close: () => void]>;
		backLabel?: string;
		/** Study-only comment presentation; production keeps its existing notes UI. */
		/** When present, the reading bar offers the notebook. */
		notebookHref?: string | null;
		onNotebook?: () => void;
		annotationStudy?: boolean;
		/** Show existing anchored comment presentation without study mutation semantics. */
		anchoredComments?: boolean;
		/**
		 * How loud a mark is inside the article. Quiet draws an underline and shows
		 * the tint only on hover or when a comment opens; balanced washes plain
		 * highlights but underlines comments; visible washes both. A host that says
		 * nothing keeps the original wash.
		 */
		intensity?: 'quiet' | 'balanced' | 'visible';
		onIntensity?: (intensity: 'quiet' | 'balanced' | 'visible') => void;
		/** Prevent an unhydrated study navigation control from accepting lost clicks. */
		navigationReady?: boolean;
		/**
		 * The wheel run that leaves the story is the paper's own prior-page run,
		 * and its momentum tail is still in flight. The host mutes its wheel input
		 * until that tail is spent, so the same flick cannot turn a page behind
		 * the closing reader.
		 */
		onWheelBack?: () => void;
		onTextSize: (direction: -1 | 1) => void;
		onTheme: (theme: ArticleTheme) => void;
		onFont: (font: ArticleFont) => void;
		onCreate: (mark: Omit<Mark, 'id'>) => Promise<Mark | null>;
		/** Optional study undo host: restores identity and kept-reference relationships. */
		onRestore?: (mark: Mark) => Promise<Mark | null>;
		onNote: (id: string, note: string) => Promise<void>;
		onDelete: (id: string) => Promise<void>;
	}

	let {
		item,
		marks,
		textSize,
		theme,
		font,
		timezone,
		onClose,
		headerTools,
		backLabel = 'Paper',
		notebookHref = null,
		onNotebook,
		annotationStudy = false,
		anchoredComments = false,
		intensity = 'visible',
		onIntensity,
		navigationReady = true,
		onWheelBack,
		onTextSize,
		onTheme,
		onFont,
		onCreate,
		onRestore,
		onNote,
		onDelete
	}: Props = $props();

	interface Pending {
		blockIndex: number;
		startOffset: number;
		endOffset: number;
		quote: string;
	}

	let article = $state<HTMLElement | null>(null);
	let surface = $state<HTMLElement | null>(null);
	let backButton = $state<HTMLButtonElement | null>(null);
	let noteField = $state<HTMLTextAreaElement | null>(null);
	let notesOpen = $state(false);
	let flashId = $state<string | null>(null);

	// Comments sit beside the words they belong to, in a gutter of their own.
	let readingWrap = $state<HTMLElement>();
	let inlineTops = $state<Record<string, number>>({});
	let inlineHeadingTop = $state(0);
	let wide = $state(true);
	let commentsVisible = $state(true);
	let inlineField = $state<HTMLTextAreaElement>();
	/** A comment has words to point at; a bare highlight does not. */
	const notebookNavigation = $derived(annotationStudy && (backLabel === 'Notebook' || backLabel === 'Back to notebook'));
	const commented = $derived(marks.filter((mark) => mark.note));
	const anchoredPresentation = $derived(annotationStudy || anchoredComments);
	const inlineComments = $derived(anchoredPresentation && wide);
	const showInline = $derived(inlineComments && commentsVisible);
	/** No room for a gutter: the comments follow the article instead of vanishing. */
	const belowComments = $derived(anchoredPresentation && !wide && commentsVisible);
	let appearanceOpen = $state(false);
	let pending = $state<(Pending & { x: number; y: number }) | null>(null);
	let pendingNote = $state<Pending | null>(null);
	let noteText = $state('');
	let editingId = $state<string | null>(null);
	let editText = $state('');
	let deletedMark = $state<Mark | null>(null);
	let deletedComment = $state<{ id: string; text: string } | null>(null);
	let activeComment = $state<string | null>(null);
	/** Two comments can name the same words, so a reveal follows the range too. */
	const activeRange = $derived.by(() => {
		const mark = marks.find((row) => row.id === activeComment);
		return mark ? { blockIndex: mark.blockIndex, startOffset: mark.startOffset, endOffset: mark.endOffset } : null;
	});
	const onActiveRange = (mark: Mark): boolean => !!activeRange
		&& mark.blockIndex === activeRange.blockIndex
		&& mark.startOffset === activeRange.startOffset
		&& mark.endOffset === activeRange.endOffset;

	// Keeping a passage is a deliberate act on one comment, so it opens a picker
	// over the reading rather than living in the card's small tool row.
	let keepFor = $state<Mark | null>(null);
	let keepNotes = $state<NoteRecord[] | null>(null);
	let keepError = $state('');
	let keeping = $state(false);
	// Keeping the whole article names the source in the note. Only an item
	// that names itself offers it, so the study and saved-version readers
	// keep their bars unchanged.
	let attachOpen = $state(false);

	async function beginKeep(mark: Mark): Promise<void> {
		keepFor = mark;
		keepError = '';
		keepNotes = await loadNotes();
	}

	async function keepIn(noteId: string): Promise<void> {
		const mark = keepFor;
		if (!mark || keeping) return;
		keeping = true;
		const ok = await keepMark(noteId, mark.id);
		keeping = false;
		if (!ok) {
			keepError = 'Could not keep it. Try again.';
			return;
		}
		keepFor = null;
	}

	async function keepInNewNote(title: string): Promise<void> {
		if (keeping) return;
		keeping = true;
		const note = await createNote({ title });
		keeping = false;
		if (!note) {
			keepError = 'Could not create the note.';
			return;
		}
		keepNotes = [...(keepNotes ?? []), note];
		await keepIn(note.id);
	}

	async function beginAttach(): Promise<void> {
		attachOpen = true;
		keepError = '';
		keepNotes = await loadNotes();
	}

	async function attachIn(noteId: string): Promise<void> {
		const itemId = item.itemId;
		if (!itemId || keeping) return;
		keeping = true;
		const ok = await keepSource(noteId, itemId);
		keeping = false;
		if (!ok) {
			keepError = 'Could not keep the article. Try again.';
			return;
		}
		attachOpen = false;
	}

	async function attachInNewNote(title: string): Promise<void> {
		const itemId = item.itemId;
		if (!itemId || keeping) return;
		keeping = true;
		const note = await createNote({ title });
		keeping = false;
		if (!note) {
			keepError = 'Could not create the note.';
			return;
		}
		keepNotes = [...(keepNotes ?? []), note];
		await attachIn(note.id);
	}

	async function openComment(id: string) {
		if (!navigationReady || window.getSelection()?.toString()) return;
		notesOpen = true;
		activeComment = id;
		await tick();
		const card = surface?.querySelector<HTMLElement>(`[data-comment-id="${id}"]`);
		card?.scrollIntoView({ block: 'nearest' });
		card?.querySelector<HTMLElement>('.note')?.focus();
	}

	async function undoRemove() {
		if (!deletedMark) return;
		const { id, ...original } = deletedMark;
		void id;
		const restored = onRestore ? await onRestore(deletedMark) : await onCreate(original);
		if (restored) {
			deletedMark = null;
			status = 'Mark restored.';
		} else status = 'The mark could not be restored. Try Undo again.';
	}
	let status = $state('Selection tools are available on any passage.');

	const kicker = $derived(
		[item.sectionKey, item.platform].filter((part): part is string => !!part && part.length > 0).join(' · ')
	);
	const published = $derived(formatDate(item.publishedAt, timezone));
	const hasSourceLink = $derived(!!item.url && /^https?:\/\//i.test(item.url));

	function formatDate(iso: string | null, zone: string): string {
		if (!iso) return '';
		try {
			return new Intl.DateTimeFormat('en-US', {
				timeZone: zone,
				month: 'long',
				day: 'numeric',
				year: 'numeric'
			}).format(new Date(iso));
		} catch {
			return '';
		}
	}

	function isMarkable(block: BodyBlock): boolean {
		return block.kind === 'paragraph' || block.kind === 'heading' || block.kind === 'quote';
	}

	function marksFor(index: number): Mark[] {
		return marks.filter((mark) => mark.blockIndex === index);
	}

	/**
	 * Ad and CTA blocks the paper never printed (TASK-DK0042). Hidden, never
	 * removed: the stored index is what a mark anchors to (ADR-0014), so the
	 * blocks that print keep their own `data-block-index`.
	 */
	const hidden = $derived(adBlockIndexes(item.body ?? []));

	/** A mark outlives the filter: a block the reader marked always prints. */
	function isHidden(index: number): boolean {
		return hidden.has(index) && marksFor(index).length === 0;
	}

	$effect(() => {
		const before = document.body.style.overflow;
		document.body.style.overflow = 'hidden';
		backButton?.focus();
		return () => {
			document.body.style.overflow = before;
		};
	});

	$effect(() => {
		// The writer is looking at the passage they just selected, so the field
		// appears in view; focusing it must not steal their place.
		if (pendingNote && notesOpen) noteField?.focus({ preventScroll: true });
	});

	/** Read a selection as a block index and two offsets inside that block. */
	function readSelection() {
		if (!article) {
			pending = null;
			return;
		}
		pending = readBlockSelection(article, window.innerWidth);
	}

	$effect(() => {
		if (!article) return;
		const onSelectionChange = () => readSelection();
		document.addEventListener('selectionchange', onSelectionChange);
		return () => document.removeEventListener('selectionchange', onSelectionChange);
	});

	function clearSelection() {
		pending = null;
		window.getSelection()?.removeAllRanges();
	}

	/** The four colours the API keeps, in the reader's own inks. */
	const markColours = [
		{ value: 'amber', label: 'Amber' },
		{ value: 'sage', label: 'Sage' },
		{ value: 'sky', label: 'Sky' },
		{ value: 'rose', label: 'Rose' }
	] as const;

	async function highlightSelected(colour: MarkColour = 'amber') {
		const chosen = pending;
		if (!chosen) return;
		clearSelection();
		const saved = await onCreate({
			blockIndex: chosen.blockIndex,
			startOffset: chosen.startOffset,
			endOffset: chosen.endOffset,
			quote: chosen.quote,
			colour,
			note: null
		});
		status = saved ? 'Highlighted.' : 'The highlight could not be saved.';
	}

	function noteSelected() {
		const chosen = pending;
		if (!chosen) return;
		pendingNote = {
			blockIndex: chosen.blockIndex,
			startOffset: chosen.startOffset,
			endOffset: chosen.endOffset,
			quote: chosen.quote
		};
		noteText = '';
		clearSelection();
		if (anchoredPresentation) commentsVisible = true;
		notesOpen = true;
	}

	async function savePendingNote() {
		const chosen = pendingNote;
		if (!chosen) return;
		const scrollTop = surface?.scrollTop;
		const text = noteText.trim();
		if (text === '') {
			noteField?.focus();
			return;
		}
		const saved = await onCreate({
			blockIndex: chosen.blockIndex,
			startOffset: chosen.startOffset,
			endOffset: chosen.endOffset,
			quote: chosen.quote,
			// Study-only presentation sentinel. Production colour/schema remain unchanged.
			colour: annotationStudy ? 'comment' : 'amber',
			note: text
		});
		if (!saved) {
			status = annotationStudy ? 'The comment could not be saved.' : 'The note could not be saved.';
			return;
		}
		pendingNote = null;
		noteText = '';
		await tick();
		await new Promise<void>((resolve) => requestAnimationFrame(() => resolve()));
		if (surface && scrollTop !== undefined) surface.scrollTop = scrollTop;
		status = annotationStudy ? 'Comment saved.' : 'Note saved.';
	}

	function cancelPendingNote() {
		pendingNote = null;
		noteText = '';
	}

	async function beginEdit(mark: Mark) {
		editingId = mark.id;
		editText = mark.note ?? '';
		if (anchoredPresentation) {
			await tick();
			surface?.querySelector<HTMLTextAreaElement>(`[data-comment-id="${mark.id}"] textarea`)?.focus();
		}
	}

	async function saveEdit(id: string) {
		const text = editText.trim();
		if (text === '') return;
		await onNote(id, text);
		editingId = null;
		editText = '';
	}

	async function removeComment(mark: Mark) {
		if (mark.colour === 'comment') { await remove(mark.id); return; }
		if (!mark.note) return;
		const text = mark.note;
		await onNote(mark.id, '');
		deletedMark = null; deletedComment = { id: mark.id, text };
		status = 'Comment deleted; highlight retained.';
		await tick(); surface?.querySelector<HTMLButtonElement>('.undo-comment')?.focus();
	}
	async function undoComment() {
		if (!deletedComment) return;
		await onNote(deletedComment.id, deletedComment.text);
		deletedComment = null; status = 'Comment restored.';
	}
	async function remove(id: string) {
		deletedComment = null;
		const original = marks.find((mark) => mark.id === id);
		await onDelete(id);
		if (annotationStudy) deletedMark = original ?? null;
		status = 'Mark removed.';
		await tick();
		surface?.querySelector<HTMLButtonElement>(annotationStudy ? '.undo-mark' : '.notes-toggle')?.focus();
	}

	/** Keyboard access must not depend on a pointer selection (§Stories). */
	function keyOnBlock(event: KeyboardEvent) {
		if (event.metaKey || event.ctrlKey || event.altKey || event.repeat) return;
		if ((event.target as Element | null)?.closest('button, textarea, input, [role="button"]')) return;
		const key = event.key.toLowerCase();
		if (key !== 'h' && key !== 'n') return;
		const element = (event.target as Element | null)?.closest('[data-block-index]');
		if (!element) return;
		const blockIndex = Number(element.getAttribute('data-block-index'));
		const block = item.body?.[blockIndex];
		if (!block || !isMarkable(block)) return;
		event.preventDefault();
		selectBlockContents(element);
		readSelection();
		if (key === 'h') void highlightSelected();
		else noteSelected();
	}

	function focusable(): HTMLElement[] {
		if (!surface) return [];
		return [
			...surface.querySelectorAll<HTMLElement>(
				'button:not([disabled]), a[href], textarea, input:not([type="hidden"]), [tabindex]:not([tabindex="-1"])'
			)
		].filter((element) => element.offsetParent !== null);
	}

	function onKeydown(event: KeyboardEvent) {
		if (event.key === 'Tab') {
			const list = focusable();
			if (list.length === 0) return;
			const first = list[0];
			const last = list[list.length - 1];
			const active = document.activeElement as HTMLElement | null;
			if (event.shiftKey && (active === first || !surface?.contains(active))) {
				event.preventDefault();
				last.focus();
			} else if (!event.shiftKey && active === last) {
				event.preventDefault();
				first.focus();
			}
			return;
		}
		if (event.key === 'ArrowLeft') {
			// Left goes back to the prior page in the paper, so it goes back to
			// the paper here. A caret in a note keeps its own arrow keys.
			const target = event.target as HTMLElement | null;
			if (target && /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName)) return;
			event.preventDefault();
			backOut();
			return;
		}
		if (event.key !== 'Escape') return;
		event.preventDefault();
		if (appearanceOpen) appearanceOpen = false;
		else if (notesOpen) {
			notesOpen = false;
			pendingNote = null;
		} else closeAndPop();
	}

	/**
	 * Backing out of the reader uses the paper's own language for going back:
	 * the horizontal scroll that takes the newspaper to its prior page (dir -1)
	 * leaves the story, as do the left arrow, Esc, the back arrow and the
	 * browser's back button. The story itself never slides — reading view is
	 * meant to be still — so a vertical wheel scrolls the article as usual and
	 * only a horizontal run is read as a move.
	 */
	const QUIET_MS = 200;

	let wheelRun: GestureRun | null = null;
	let quietTimer: ReturnType<typeof setTimeout> | undefined;

	function backOut() {
		closeAndPop();
	}

	function onWheel(event: WheelEvent) {
		// A vertical wheel belongs to the story's own scrolling.
		if (Math.abs(event.deltaX) <= Math.abs(event.deltaY)) return;
		const delta = axisOfDelta(event.deltaX, event.deltaY);
		if (!delta) return;
		event.preventDefault();
		const result = feedRun(wheelRun, delta.axis, delta.dir, delta.amount, false, TURN_TRAVEL);
		wheelRun = result.run;
		// Every event in the run resets the quiet timer, so a momentum tail
		// stays part of the same run and cannot fire a second exit.
		clearTimeout(quietTimer);
		quietTimer = setTimeout(() => (wheelRun = null), QUIET_MS);
		// dir -1 is the prior page in the paper, so here it is the prior view.
		if (result.phase === 'turn' && delta.dir === -1) {
			onWheelBack?.();
			backOut();
		}
	}

	/**
	 * The browser's back button exits the reader like the back arrow. Opening
	 * pushes one history entry (preserving the router's own state); a pop
	 * consumes it and closes, while an in-app close (arrow, Esc, swipe) pops
	 * the entry itself, so the next back leaves the page instead of walking a
	 * no-op step.
	 */
	let closed = false;

	function close() {
		if (closed) return;
		closed = true;
		onClose();
	}

	function closeAndPop() {
		close();
		history.back();
	}

	function onPopstate() {
		close();
	}

	$effect(() => {
		history.pushState({ ...history.state, article: true }, '');
		window.addEventListener('popstate', onPopstate);
		return () => window.removeEventListener('popstate', onPopstate);
	});

	function blockTag(block: BodyBlock): string {
		if (block.kind === 'heading') return `h${Math.min(4, Math.max(2, block.level ?? 2))}`;
		if (block.kind === 'quote') return 'blockquote';
		return 'p';
	}

	/**
	 * Measurement lives here, placement lives in `layoutMargin`: each card wants
	 * its anchor's offset, and cards that would collide are pushed down.
	 */
	function placeInline(): void {
		const wrap = readingWrap;
		if (!wrap) return;
		const origin = wrap.getBoundingClientRect().top;
		const anchors = commented.map((mark) => {
			const anchor = article?.querySelector<HTMLElement>(`[data-mark-id="${mark.id}"]`);
			const card = wrap.querySelector<HTMLElement>(`[data-inline-card="${mark.id}"]`);
			return {
				id: mark.id,
				top: anchor ? Math.max(0, anchor.getBoundingClientRect().top - origin) + (wrap.scrollTop || 0) : 0,
				height: card?.offsetHeight ?? 56
			};
		});
		if (pendingNote) {
			const block = article?.querySelector<HTMLElement>(`[data-block-index="${pendingNote.blockIndex}"]`);
			const card = wrap.querySelector<HTMLElement>('[data-inline-card="__composer"]');
			anchors.push({
				id: '__composer',
				top: block ? Math.max(0, block.getBoundingClientRect().top - origin) : 0,
				height: card?.offsetHeight ?? 150
			});
		}
		const { placed } = layoutMargin(anchors, 12);
		inlineTops = Object.fromEntries(placed.map((card) => [card.id, card.top]));
		// The heading belongs above the first card, not above the page.
		inlineHeadingTop = placed.length ? Math.max(0, Math.min(...placed.map((card) => card.top)) - 24) : 0;
	}

	$effect(() => {
		wide = window.innerWidth >= 1180;
		const onResize = () => {
			wide = window.innerWidth >= 1180;
			void tick().then(placeInline);
		};
		window.addEventListener('resize', onResize);
		return () => window.removeEventListener('resize', onResize);
	});

	$effect(() => {
		// Re-place when the article, its comments or the composer change.
		void [item.title, commented.length, editingId, pendingNote?.blockIndex, wide, commentsVisible];
		void tick().then(() => {
			placeInline();
			// Images and webfonts move the text after first paint.
			requestAnimationFrame(placeInline);
		});
	});

	$effect(() => {
		void pendingNote;
		if (pendingNote) void tick().then(() => inlineField?.focus());
	});

	/**
	 * Enter saves, Shift+Enter starts a line, Escape backs out. A comment is a
	 * short thought; reaching for the mouse to finish it breaks the writing.
	 */
	function composerKeys(event: KeyboardEvent): void {
		if (event.key === 'Enter' && !event.shiftKey) {
			event.preventDefault();
			void savePendingNote();
		} else if (event.key === 'Escape') {
			event.preventDefault();
			cancelPendingNote();
		}
	}
	function editorKeys(event: KeyboardEvent, id: string): void {
		if (event.key === 'Enter' && !event.shiftKey) {
			event.preventDefault();
			void saveEdit(id);
		} else if (event.key === 'Escape') {
			event.preventDefault();
			editingId = null;
		}
	}

	/** A commented underline takes you to what you wrote about it. */
	async function scrollToComment(id: string): Promise<void> {
		if (anchoredPresentation && !commentsVisible) { commentsVisible = true; await tick(); }
		const card = surface?.querySelector<HTMLElement>(`[data-comment-id="${id}"]`);
		if (!card) {
			void openComment(id);
			return;
		}
		card.scrollIntoView({ behavior: 'smooth', block: 'center' });
		activeComment = id;
		setTimeout(() => {
			if (activeComment === id) activeComment = null;
		}, 1600);
	}

	/** Clicking a comment's quote shows you the words, not just where they are. */
	function scrollToMark(id: string) {
		const mark = article?.querySelector(`[data-mark-id="${id}"]`);
		mark?.scrollIntoView({ behavior: 'smooth', block: 'center' });
		flashId = null;
		requestAnimationFrame(() => {
			flashId = id;
		});
		setTimeout(() => {
			if (flashId === id) flashId = null;
		}, 1200);
	}
</script>

<svelte:window onkeydown={onKeydown} />

<div
	class="article-surface" data-annotation-study={annotationStudy} data-mark-intensity={intensity}
	bind:this={surface}
	data-theme={theme}
	data-font={font}
	style="--article-size: {textSize}px"
	role="dialog"
	tabindex="-1"
	aria-modal="true"
	aria-label={item.title ?? 'Full article'}
	onscroll={() => (pending = null)}
	onkeydown={keyOnBlock}
	onwheel={onWheel}
>
	<header class="article-bar">
		{#if !notebookNavigation}
			<button type="button" class="back" disabled={!navigationReady} bind:this={backButton} onclick={closeAndPop} aria-label={annotationStudy ? backLabel : backLabel === 'Paper' ? 'Return to the paper' : `Return to ${backLabel.toLowerCase()}`}>
				<svg viewBox="0 0 18 18" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.5">
					<path d="M10.8 3.6 5.4 9l5.4 5.4M5.9 9H16" />
				</svg>
				<span>{backLabel}</span>
			</button>
		{/if}
		<span class="bar-title">{item.title ?? 'Full article'}</span>
		<span class="bar-space"></span>
		{@render headerTools?.(closeAndPop)}
		{#if notebookHref}
			<a class="bar-button notebook-link" href={notebookHref} data-sveltekit-preload-code="eager" onclick={onNotebook} title="Open the notebook">Notebook</a>
		{/if}
		{#if notebookNavigation}
			<button type="button" class="bar-button notebook-toggle" disabled={!navigationReady} bind:this={backButton} onclick={closeAndPop} aria-label={backLabel} title={backLabel}>
				<svg width="16" height="16" viewBox="0 0 18 18" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.5">
					<path d="M4 2.5h10v13H4zM6.5 2.5v13M2 5h4M2 9h4M2 13h4" />
				</svg>
			</button>
		{/if}
		{#if item.itemId}
			<button
				type="button"
				class="bar-button"
				aria-label="Keep article in a note"
				title="Keep this article in a note"
				onclick={() => void beginAttach()}
			>
				<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3h12v18l-6-4-6 4z" /></svg>
			</button>
		{/if}
		{#if anchoredPresentation}
			<button
				type="button"
				class="bar-button notes-toggle comments-toggle"
				aria-pressed={commentsVisible}
				aria-label={commentsVisible ? 'Hide comments' : 'Show comments'}
				title={commentsVisible ? 'Hide comments' : 'Show comments'}
				onclick={() => (commentsVisible = !commentsVisible)}
			>
				<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16v11H9l-5 4z" /></svg>
			</button>
		{/if}
		<button
			type="button"
			class="bar-button notes-toggle"
			class:hidden={anchoredPresentation}
			aria-expanded={notesOpen}
			aria-controls="article-notes"
			onclick={() => {
				notesOpen = !notesOpen;
				if (!notesOpen) pendingNote = null;
				else setTimeout(() => noteField?.focus(), 0);
			}}
		>
			Comments
			<span class="count" aria-label="{marks.length} marks">{marks.length}</span>
		</button>
		<button
			type="button"
			class="bar-button icon-only"
			aria-expanded={appearanceOpen}
			aria-label="Reading appearance"
			title="Reading appearance"
			onclick={() => (appearanceOpen = !appearanceOpen)}
		>
			<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.5">
				<circle cx="12" cy="12" r="3.1" />
				<path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33h.09a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51h.09a1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v.09a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1Z" />
			</svg>
		</button>
	</header>

	{#if appearanceOpen}
		<button type="button" class="popover-scrim" tabindex="-1" aria-label="Close appearance settings" onclick={() => (appearanceOpen = false)}></button>
		<div class="appearance" role="dialog" aria-label="Reading appearance">
			<p class="caption">Background</p>
			<div class="swatches" role="group" aria-label="Reader background">
				{#each [{ value: 'light', label: 'Light' }, { value: 'sepia', label: 'Sepia' }, { value: 'night', label: 'Night' }] as option (option.value)}
					<button
						type="button"
						class="swatch {option.value}"
						aria-pressed={theme === option.value}
						aria-label={option.label}
						title={option.label}
						onclick={() => onTheme(option.value as ArticleTheme)}
					></button>
				{/each}
			</div>
			<p class="caption">Type</p>
			<div class="type-row">
				<div class="font-segmented" role="group" aria-label="Article font">
					<button type="button" aria-pressed={font === 'serif'} onclick={() => onFont('serif')}>Serif</button>
					<button type="button" aria-pressed={font === 'sans'} onclick={() => onFont('sans')}>Sans</button>
				</div>
				<div class="size-controls" role="group" aria-label="Article text size">
					<button type="button" aria-label="Smaller article text" onclick={() => onTextSize(-1)}>A−</button>
					<button type="button" aria-label="Larger article text" onclick={() => onTextSize(1)}>A+</button>
				</div>
			</div>
			{#if annotationStudy && onIntensity}
				<p class="caption">Your marks</p>
				<div class="font-segmented" role="group" aria-label="Mark visibility">
					{#each [['quiet', 'Quiet'], ['balanced', 'Balanced'], ['visible', 'Visible']] as [value, label] (value)}
						<button type="button" aria-pressed={intensity === value} onclick={() => onIntensity(value as 'quiet' | 'balanced' | 'visible')}>{label}</button>
					{/each}
				</div>
			{/if}
		</div>
	{/if}


{#snippet commentCard(mark: Mark, mode: 'gutter' | 'below')}
	<div
		class="card-slot"
		class:inline-note={mode === 'gutter'}
		class:active-comment={activeComment === mark.id || onActiveRange(mark)}
		data-comment-id={mark.id}
		data-inline-card={mode === 'gutter' ? mark.id : undefined}
		style:top={mode === 'gutter' ? `${inlineTops[mark.id] ?? 0}px` : undefined}
	>
		<CommentCard
			note={mark.note ?? ''}
			editing={editingId === mark.id}
			bind:editText
			onEdit={() => beginEdit(mark)}
			deleteLabel={annotationStudy ? 'Delete comment' : 'Remove highlight and comment'}
			onDelete={() => void (annotationStudy ? removeComment(mark) : remove(mark.id))}
			onKeep={() => void beginKeep(mark)}
			onSave={() => void saveEdit(mark.id)}
			onCancel={() => (editingId = null)}
		/>
	</div>
{/snippet}

{#if keepFor}
	<div class="keep-layer">
		<KeepPicker
			notes={keepNotes ?? []}
			loading={keepNotes === null}
			error={keepError}
			onPick={(id) => void keepIn(id)}
			onCreate={(title) => void keepInNewNote(title)}
			onClose={() => (keepFor = null)}
		/>
	</div>
{:else if attachOpen}
	<div class="keep-layer">
		<KeepPicker
			notes={keepNotes ?? []}
			loading={keepNotes === null}
			error={keepError}
			onPick={(id) => void attachIn(id)}
			onCreate={(title) => void attachInNewNote(title)}
			onClose={() => (attachOpen = false)}
		/>
	</div>
{/if}
<div class="article-layout" class:notes-open={notesOpen && !anchoredPresentation} class:inline-comments={inlineComments}>
		<div class="reading-wrap" bind:this={readingWrap}>
		<article class="reading" bind:this={article}>
			{#if kicker}
				<p class="kicker">{kicker}</p>
			{/if}
			<h1>{item.title ?? 'Untitled'}</h1>
			<p class="meta">
				<span>{item.source}</span>
				{#if item.byline}<span>{item.byline}</span>{/if}
				{#if published}<span>{published}</span>{/if}
				{#if hasSourceLink}
					<a href={item.url} target="_blank" rel="noreferrer noopener">Read at source ↗</a>
				{/if}
			</p>

			<div class="body">
				{#each item.body ?? [] as block, index (index)}
					{#if isHidden(index)}
						<!-- An ad or a promo tail: the paper never printed it, and neither does the reader. -->
					{:else if isMarkable(block)}
						{@const content = 'text' in block ? block.text : ''}
						<svelte:element
							this={blockTag(block)}
							class="block {block.kind}"
							data-block-index={index}
							tabindex="0"
							aria-keyshortcuts="H N"
						>
							{#each segmentBlock(content, marksFor(index)) as segment (segment.markId ?? `${index}:${segment.text}`)}
								{#if segment.markId}
									{#if annotationStudy && marks.find((mark) => mark.id === segment.markId)?.note}
										<mark data-mark-id={segment.markId} class:flash={flashId === segment.markId} data-colour={segment.colour} data-commented="true"><span
											class="comment-indicator" role="button" tabindex={navigationReady ? 0 : -1} aria-disabled={!navigationReady} aria-label="Open comment" title="Open comment"
											onclick={() => scrollToComment(segment.markId!)}
											onkeydown={(event) => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); scrollToComment(segment.markId!); } }}
										>{segment.text}</span></mark>
									{:else if anchoredComments && marks.find((mark) => mark.id === segment.markId)?.note}
										<mark data-mark-id={segment.markId} class:flash={flashId === segment.markId} data-colour={segment.colour} data-commented="true">{segment.text}</mark><button type="button" class="comment-reveal" disabled={!navigationReady} aria-label="Open comment" title="Open comment" onclick={() => void scrollToComment(segment.markId!)}><svg viewBox="0 0 20 20" aria-hidden="true"><path d="M3 4h14v10H8l-4 3v-3H3z" /></svg></button>
									{:else}
										<mark data-mark-id={segment.markId} class:flash={flashId === segment.markId} data-colour={segment.colour}>{segment.text}</mark>
									{/if}
								{:else}
									{segment.text}
								{/if}
							{/each}
						</svelte:element>
					{:else if block.kind === 'list'}
						<svelte:element this={block.ordered ? 'ol' : 'ul'} class="block list">
							{#each block.items as entry (entry)}<li>{entry}</li>{/each}
						</svelte:element>
					{:else if block.kind === 'code'}
						<pre class="block code"><code>{block.text}</code></pre>
					{:else if block.kind === 'image'}
						<figure class="block media">
							<Media image={{ url: block.url, alt: block.alt ?? '' }} ratio="" />
						</figure>
					{/if}
				{/each}
			</div>

			<p class="end" aria-hidden="true">— End of article —</p>
		</article>

		{#if belowComments}
			<section class="below-comments" aria-label="Comments">
				<p class="inline-notes-head static">Comments<span>{commented.length}</span></p>
				{#if pendingNote}
					<form
						class="composer below"
						data-comment-id="__composer"
						onsubmit={(event) => {
							event.preventDefault();
							void savePendingNote();
						}}
					>
						<blockquote>{pendingNote.quote}</blockquote>
						<textarea bind:this={inlineField} bind:value={noteText} aria-label="Add comment" placeholder="Add a comment…" rows="2" onkeydown={composerKeys}></textarea>
						<div class="note-actions">
							<button type="button" class="quiet" onclick={cancelPendingNote}>Cancel</button>
							<button type="submit" class="solid">Save comment</button>
						</div>
					</form>
				{/if}
				{#each commented as mark (mark.id)}
					{@render commentCard(mark, 'below')}
				{/each}
			</section>
		{/if}

		{#if showInline}
			<div class="inline-notes" aria-label="Comments beside the text">
				<p class="inline-notes-head" style:top="{inlineHeadingTop}px">Comments<span>{commented.length}</span></p>
				{#if pendingNote}
					<!-- card-slot makes it position:absolute so the computed top places it
						side by side with its block; the cards below get the same from this class. -->
					<form class="card-slot inline-note inline-composer" data-inline-card="__composer" style:top="{inlineTops['__composer'] ?? 0}px"
						onsubmit={(event) => {
							event.preventDefault();
							void savePendingNote();
						}}
					>
						<blockquote>{pendingNote.quote}</blockquote>
						<textarea id="new-note-inline" bind:this={inlineField} bind:value={noteText} aria-label="Add comment" placeholder="Add a comment…" rows="2" onkeydown={composerKeys}></textarea>
						<div class="note-actions">
							<button type="button" class="quiet" onclick={cancelPendingNote}>Cancel</button>
							<button type="submit" class="solid">Save comment</button>
						</div>
					</form>
				{/if}
				{#each commented as mark (mark.id)}
					{@render commentCard(mark, 'gutter')}
				{/each}
			</div>
		{/if}
		</div>

		{#if notesOpen && !anchoredPresentation}
			<aside class="notes" id="article-notes" aria-label="Highlights and comments">
				<div class="notes-head">
					<div>
						<p class="notes-kicker">Your reading</p>
						<h2>Comments and highlights <span>{marks.length}</span></h2>
					</div>
					<button type="button" class="close-notes" aria-label="Close comments" onclick={() => (notesOpen = false)}>×</button>
				</div>

				{#if pendingNote}
					<form
						class="note-form"
						onsubmit={(event) => {
							event.preventDefault();
							void savePendingNote();
						}}
					>
						<blockquote>{pendingNote.quote}</blockquote>
						<label for="new-note">Add comment</label>
						<textarea
							id="new-note"
							bind:this={noteField}
							bind:value={noteText}
							placeholder="What would you like to remember?"
							rows="3"
						></textarea>
						<div class="note-actions">
							<button type="button" class="quiet" onclick={cancelPendingNote}>Cancel</button>
							<button type="submit" class="solid">Save comment</button>
						</div>
					</form>
				{/if}

				{#if marks.length === 0 && !pendingNote}
					<div class="empty">
						<p class="empty-title">Nothing marked yet</p>
						<p>Select a passage to highlight it or add a comment. Only you can see your marks.</p>
					</div>
				{/if}

				{#each marks as mark (mark.id)}
					<article class="note" class:active-comment={activeComment === mark.id} data-comment-id={mark.id}>
						<div class="note-head">
							<button type="button" class="quote" onclick={() => scrollToMark(mark.id)}>
								{mark.quote}
							</button>
							{#if editingId !== mark.id}
								<div class="note-tools">
									<button type="button" class="quiet" class:icon-control={annotationStudy} aria-label="Keep in a note" title="Keep in a note" onclick={() => void beginKeep(mark)}>
										{#if annotationStudy}<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3h12v18l-6-4.5L6 21z" /></svg>{:else}Keep{/if}
									</button>
									<button type="button" class="quiet" class:icon-control={annotationStudy} aria-label={annotationStudy ? (mark.note ? 'Edit comment' : 'Add comment') : undefined} title={annotationStudy ? (mark.note ? 'Edit comment' : 'Add comment') : undefined} onclick={() => beginEdit(mark)}>
										{#if annotationStudy}<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m15 5 4 4M4 20l5-1L20 8a2.8 2.8 0 0 0-4-4L5 15z" /></svg>{:else}{mark.note ? 'Edit note' : 'Add note'}{/if}
									</button>
									<button type="button" class="danger" class:icon-control={annotationStudy} aria-label={annotationStudy ? (mark.note ? 'Delete comment' : 'Delete highlight') : undefined} title={annotationStudy ? (mark.note ? 'Delete comment' : 'Delete highlight') : undefined} onclick={() => void (annotationStudy && mark.note ? removeComment(mark) : remove(mark.id))}>{#if annotationStudy}<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7" /></svg>{:else}Remove{/if}</button>
								</div>
							{/if}
						</div>
						{#if mark.note && editingId !== mark.id}
							<p class="note-text">{mark.note}</p>
						{/if}
						{#if editingId === mark.id}
							<textarea bind:value={editText} rows="3" aria-label={annotationStudy ? 'Edit comment' : 'Edit note'}></textarea>
							<div class="note-actions">
								<button type="button" class="quiet" onclick={() => (editingId = null)}>Cancel</button>
								<button type="button" class="solid" onclick={() => void saveEdit(mark.id)}>Save</button>
							</div>
						{/if}
					</article>
				{/each}

				{#if annotationStudy && deletedComment}<p role="status">Comment deleted. <button class="undo-comment" type="button" onclick={() => void undoComment()}>Undo</button></p>{/if}
				{#if annotationStudy && deletedMark}
					<p role="status">Mark removed. <button class="undo-mark" type="button" onclick={() => void undoRemove()}>Undo</button></p>
				{/if}
				<p class="notes-foot">Marks are private and stay with this article version.</p>
			</aside>
		{/if}
	</div>

	{#if pending}
		<div class="selection-menu" style="left: {pending.x}px; top: {pending.y}px" role="toolbar" aria-label="Selected passage">
			{#each markColours as colour (colour.value)}
				<button
					type="button"
					class="ink"
					aria-label="Highlight {colour.label}"
					title="Highlight {colour.label}"
					data-colour={colour.value}
					onpointerdown={(event) => event.preventDefault()}
					onclick={() => void highlightSelected(colour.value)}
				><span aria-hidden="true"></span></button>
			{/each}
			<span class="hair" aria-hidden="true"></span>
			<button
				type="button"
				class="comment-control"
				aria-label="Add comment"
				title="Add comment"
				onpointerdown={(event) => event.preventDefault()}
				onclick={noteSelected}
			>
				<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16v11H9l-5 4z" /></svg>
			</button>
		</div>
	{/if}

	<p class="sr-status" role="status" aria-live="polite">{status}</p>
</div>

<style>
	/* A word, not a glyph: the reading bar already carries four small icons, and a
	   fifth would be one more thing to hunt for. */
	.notebook-link {
		display: inline-flex;
		align-items: center;
		height: 28px;
		padding: 0 12px;
		border: 1px solid rgb(255 255 255 / 0.16);
		border-radius: 999px;
		color: inherit;
		font: 500 11px/1 system-ui, sans-serif;
		letter-spacing: 0.06em;
		text-transform: uppercase;
		text-decoration: none;
		white-space: nowrap;
	}

	.notebook-link:hover,
	.notebook-link:focus-visible {
		background: rgb(255 255 255 / 0.1);
	}

	.keep-layer {
		position: fixed;
		right: clamp(16px, 4vw, 48px);
		bottom: clamp(16px, 4vw, 48px);
		z-index: 40;
	}
	.article-surface[data-annotation-study='true'] mark[data-colour='comment'] { background: transparent; }
	.comment-reveal { display: inline-grid; place-items: center; vertical-align: baseline; margin-left: 2px; padding: 2px; border: 0; border-radius: 3px; background: transparent; color: var(--r-accent); cursor: pointer; }
	.comment-reveal svg { width: 13px; height: 13px; fill: none; stroke: currentColor; stroke-width: 1.5; }
	.comment-reveal:focus-visible { outline: 2px solid var(--r-accent); outline-offset: 2px; }
	.comment-indicator[aria-disabled='true'] { cursor: progress; }
	.comment-indicator {
		cursor: pointer;
	}
.note-head { display: flex; align-items: flex-start; gap: 8px; }
	.note-head .quote { flex: 1; min-width: 0; }
	.note-tools { display: flex; gap: 0; margin: -6px -6px 0 0; flex: 0 0 auto; }
	.note-tools button { display: grid; place-items: center; width: 26px; height: 26px; padding: 0; border-radius: 6px; }
	.note .note-text { margin-top: 9px; }
	.note-tools svg { width: 13px; height: 13px; fill: none; stroke: currentColor; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; }
	.note.active-comment { outline: 2px solid var(--r-accent); }
	.icon-control svg { width: 18px; height: 18px; fill: none; stroke: currentColor; stroke-width: 1.6; }
	.undo-mark { min-height: 40px; padding: 0 12px; cursor: pointer; }
	.article-surface {
		--r-bg: #fbfaf7;
		--r-fg: #211e19;
		--r-muted: #6f665a;
		--r-line: #ded7c8;
		--r-bar: rgb(251 250 247 / 0.88);
		--r-panel: #f3eee3;
		--r-note: #fffdf8;
		--r-accent: #a2702a;
		--r-mark: #f5e1a7;
		--r-mark-2: #ecd39a;
		--r-soft: rgb(33 30 25 / 0.05);
		position: fixed;
		inset: 0;
		z-index: 80;
		overflow-y: auto;
		overscroll-behavior: contain;
		background: var(--r-bg);
		color: var(--r-fg);
		font-family: 'Source Serif 4', Georgia, 'Times New Roman', serif;
		-webkit-font-smoothing: antialiased;
	}
	.article-surface[data-theme='sepia'] {
		--r-bg: #f3e7cf;
		--r-fg: #33291a;
		--r-muted: #6f5f45;
		--r-line: #d8c6a5;
		--r-bar: rgb(243 231 207 / 0.9);
		--r-panel: #eee1c6;
		--r-note: #f8efdb;
		--r-accent: #96681f;
		--r-mark: #e9cf94;
		--r-mark-2: #dcc191;
		--r-soft: rgb(51 41 26 / 0.06);
	}
	.article-surface[data-theme='night'] {
		--r-bg: #1c1a17;
		--r-fg: #e9e0ce;
		--r-muted: #a89a82;
		--r-line: #3a352c;
		--r-bar: rgb(28 26 23 / 0.9);
		--r-panel: #23201c;
		--r-note: #282521;
		--r-accent: #d0a35a;
		--r-mark: #5a4a22;
		--r-mark-2: #4a3d1d;
		--r-soft: rgb(255 255 255 / 0.06);
	}
	.article-surface[data-font='sans'] {
		font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
	}

	.article-bar {
		position: sticky;
		top: 0;
		z-index: 6;
		display: flex;
		align-items: center;
		gap: 10px;
		min-height: 56px;
		padding: 0 max(14px, calc((100vw - 1120px) / 2));
		background: var(--r-bar);
		border-bottom: 1px solid var(--r-line);
		backdrop-filter: blur(20px) saturate(1.25);
		-webkit-backdrop-filter: blur(20px) saturate(1.25);
		font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
	}
	.back,
	.bar-button {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		height: 32px;
		padding: 0 11px;
		border: 1px solid var(--r-line);
		border-radius: 8px;
		background: transparent;
		color: var(--r-fg);
		font: 500 12px/1 system-ui, -apple-system, sans-serif;
		cursor: pointer;
		white-space: nowrap;
	}
	.back:hover,
	.bar-button:hover,
	.bar-button[aria-expanded='true'] {
		background: var(--r-soft);
	}
	.back svg {
		width: 16px;
		height: 16px;
	}
	.bar-title {
		min-width: 0;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
		color: var(--r-muted);
		font: 500 12px/1 system-ui, -apple-system, sans-serif;
	}
	.bar-space {
		flex: 1;
	}
	.count {
		display: inline-grid;
		place-items: center;
		min-width: 17px;
		height: 17px;
		padding: 0 4px;
		border-radius: 99px;
		background: var(--r-soft);
		color: var(--r-muted);
		font-size: 10px;
		font-variant-numeric: tabular-nums;
	}
	.icon-only {
		width: 32px;
		padding: 0;
		justify-content: center;
	}
	.icon-only svg {
		width: 16px;
		height: 16px;
	}

	.popover-scrim {
		position: fixed;
		inset: 0;
		z-index: 5;
		border: 0;
		padding: 0;
		background: transparent;
	}
	.appearance {
		position: fixed;
		z-index: 8;
		top: 66px;
		right: max(14px, calc((100vw - 1120px) / 2));
		width: 258px;
		padding: 14px;
		border-radius: 14px;
		border: 1px solid var(--r-line);
		background: var(--r-panel);
		color: var(--r-fg);
		box-shadow:
			0 20px 50px rgb(0 0 0 / 0.22),
			0 2px 6px rgb(0 0 0 / 0.1);
		font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
		backdrop-filter: blur(20px);
	}
	.caption {
		margin: 0 0 8px;
		color: var(--r-muted);
		font-size: 10px;
		font-weight: 650;
		letter-spacing: 0.12em;
		text-transform: uppercase;
	}
	.caption + .caption {
		margin-top: 15px;
	}
	.swatches {
		display: flex;
		gap: 10px;
		margin-bottom: 4px;
	}
	.swatch {
		width: 34px;
		height: 34px;
		padding: 0;
		border-radius: 50%;
		border: 1px solid var(--r-line);
		cursor: pointer;
		background-clip: padding-box;
	}
	.swatch.light {
		background: #fbfaf7;
	}
	.swatch.sepia {
		background: #f3e7cf;
	}
	.swatch.night {
		background: #1c1a17;
	}
	.swatch[aria-pressed='true'] {
		box-shadow:
			0 0 0 2px var(--r-accent),
			0 1px 4px rgb(0 0 0 / 0.2);
	}
	.type-row {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 8px;
	}
	.font-segmented,
	.size-controls {
		display: flex;
		padding: 2px;
		border-radius: 8px;
		border: 1px solid var(--r-line);
		background: var(--r-bg);
	}
	.font-segmented button,
	.size-controls button {
		height: 28px;
		padding: 0 9px;
		border: 0;
		border-radius: 6px;
		background: transparent;
		color: var(--r-muted);
		font: 500 11.5px/1 system-ui, -apple-system, sans-serif;
		cursor: pointer;
	}
	.font-segmented button[aria-pressed='true'] {
		background: var(--r-fg);
		color: var(--r-bg);
	}
	.size-controls button {
		font-family: 'Source Serif 4', Georgia, serif;
		font-size: 13px;
	}
	.size-controls button:hover {
		background: var(--r-soft);
		color: var(--r-fg);
	}

	/* The shared CommentCard takes its colours from the host. */
	.article-layout {
		--card-line: var(--r-line);
		--card-bg: var(--r-bg);
		--card-fg: var(--r-fg);
		--card-muted: var(--r-muted);
		--card-soft: var(--r-soft);
		--card-accent: #c5a85d;
		display: grid;
		grid-template-columns: minmax(0, 1fr);
	}
	.article-layout.inline-comments { grid-template-columns: minmax(0, 1fr); align-items: start; }
	.bar-button.hidden { display: none; }
	.bar-button.comments-toggle svg { width: 15px; height: 15px; fill: none; stroke: currentColor; stroke-width: 1.6; stroke-linecap: round; stroke-linejoin: round; }
	.bar-button.comments-toggle[aria-pressed='true'] { background: var(--r-fg); color: var(--r-bg); }
	.reading-wrap { position: relative; width: min(720px, 100%); margin-inline: auto; }
	.article-layout.inline-comments .reading-wrap { margin-left: max(20px, calc((100% - 1006px) / 2)); margin-right: auto; }
	.inline-notes { position: absolute; top: 0; left: calc(100% + 22px); width: 264px; }
	/* Same card as the notebook margin, so a comment reads the same in both. */
	.card-slot.inline-note { position: absolute; left: 0; width: 100%; }
	.composer,
	.inline-composer {
		box-sizing: border-box;
		padding: 14px;
		border: 1px solid var(--r-line);
		border-radius: 12px;
		background: var(--r-note);
		box-shadow: 0 8px 24px rgb(20 15 10 / 0.08);
	}
	.composer textarea,
	.inline-composer textarea {
		display: block;
		box-sizing: border-box;
		width: 100%;
		min-height: 68px;
		margin: 0;
		padding: 10px 12px;
		border: 1px solid var(--r-line);
		border-radius: 9px;
		background: var(--r-bg);
		color: var(--r-fg);
		font: 13px/1.55 system-ui, sans-serif;
		resize: none;
	}
	.composer textarea:focus-visible,
	.inline-composer textarea:focus-visible {
		border-color: var(--r-accent);
		outline: 2px solid color-mix(in srgb, var(--r-accent) 28%, transparent);
		outline-offset: 1px;
	}
	.composer blockquote,
	.inline-composer blockquote {
		margin: 0 0 10px;
		padding-left: 10px;
		border-left: 2px solid var(--r-accent);
		color: var(--r-muted);
	}
	.composer .note-actions,
	.inline-composer .note-actions { margin-top: 11px; }
	/* Small, quiet controls: the words are the content, not the buttons. */
	.composer .note-actions button,
	.inline-composer .note-actions button { height: 25px; padding-inline: 9px; font-size: 11px; }
	.below-comments { display: grid; gap: 12px; margin: 34px 0 0; padding-top: 20px; border-top: 1px solid var(--r-line); }
	.inline-notes-head.static { position: static; margin: 0 0 -2px; }
	.inline-notes-head { position: absolute; top: 0; left: 0; margin: 0; color: var(--r-muted); font: 11px/1.4 system-ui, sans-serif; letter-spacing: 0.08em; text-transform: uppercase; }
	.inline-notes-head span { margin-left: 4px; }
	.card-slot.active-comment > :global(.comment-card) { border-color: var(--r-accent); box-shadow: 0 0 0 2px color-mix(in srgb, var(--r-accent) 30%, transparent); }
	.below-comments blockquote, .inline-composer blockquote { padding-right: 0; font: italic 13px/1.5 'Source Serif 4', Georgia, serif; }
	.article-layout.notes-open {
		grid-template-columns: minmax(0, 1fr) 350px;
	}
	.reading {
		width: min(720px, 100%);
		margin-inline: auto;
		padding: 58px 28px 150px;
	}
	.kicker {
		margin: 0 0 14px;
		color: var(--r-accent);
		font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
		font-size: 10.5px;
		font-weight: 700;
		letter-spacing: 0.19em;
		text-transform: uppercase;
	}
	h1 {
		margin: 0 0 18px;
		font-family: 'Source Serif 4', Georgia, 'Times New Roman', serif;
		font-size: clamp(2.15rem, 4.4vw, 3.35rem);
		font-weight: 600;
		line-height: 1.08;
		letter-spacing: -0.025em;
	}
	.article-surface[data-font='sans'] h1 {
		font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
		font-weight: 700;
		letter-spacing: -0.03em;
	}
	.meta {
		display: flex;
		flex-wrap: wrap;
		gap: 6px 0;
		margin: 0 0 34px;
		padding-bottom: 22px;
		border-bottom: 1px solid var(--r-line);
		color: var(--r-muted);
		font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
		font-size: 11.5px;
		line-height: 1.5;
	}
	.meta span + span::before {
		content: '·';
		margin: 0 7px;
		color: var(--r-muted);
		opacity: 0.65;
	}
	.meta a {
		color: var(--r-accent);
		text-decoration: none;
		margin-left: 2px;
	}
	.meta a:hover {
		text-decoration: underline;
		text-underline-offset: 2px;
	}
	.body {
		font-size: var(--article-size, 19px);
		line-height: 1.78;
	}
	.block {
		margin: 0 0 1.15em;
	}
	.block:focus-visible {
		outline: 2px solid var(--r-accent);
		outline-offset: 5px;
		border-radius: 2px;
	}
	p.block {
		hyphens: auto;
		text-wrap: pretty;
	}
	p.block:first-of-type {
		font-size: 1.055em;
		line-height: 1.72;
	}
	h2.block,
	h3.block {
		margin: 1.8em 0 0.55em;
		font-family: 'Source Serif 4', Georgia, serif;
		font-size: 1.42em;
		font-weight: 600;
		line-height: 1.2;
		letter-spacing: -0.012em;
	}
	blockquote.block {
		margin: 1.6em 0;
		padding: 0.1em 0 0.1em 1.15em;
		border-left: 2px solid var(--r-accent);
		color: var(--r-fg);
		font-size: 1.18em;
		font-style: italic;
		line-height: 1.55;
	}
	.list {
		padding-left: 1.25em;
	}
	.list li {
		margin: 0.35em 0;
	}
	.code {
		overflow-x: auto;
		padding: 14px 16px;
		border-radius: 8px;
		background: var(--r-soft);
		font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
		font-size: 0.78em;
		line-height: 1.55;
		white-space: pre-wrap;
	}
	.media {
		margin: 1.7em 0;
	}
	.media :global(img),
	.media :global([role='img']) {
		border-radius: 8px;
	}
	.body mark {
		background: var(--r-mark);
		color: inherit;
		box-shadow: 0 0 0 2px var(--r-mark);
		border-radius: 2px;
		-webkit-box-decoration-break: clone;
		box-decoration-break: clone;
	}
	.body mark[data-colour='amber'] {
		background: var(--r-mark);
		box-shadow: 0 0 0 2px var(--r-mark);
	}
	.body mark[data-colour='sky'] {
		background: #b8dcf2;
		box-shadow: 0 0 0 2px #b8dcf2;
	}
	.body mark[data-colour='rose'] {
		background: #f3bfc9;
		box-shadow: 0 0 0 2px #f3bfc9;
	}
	.body mark[data-colour='sage'] {
		background: #cfe0bd;
		box-shadow: 0 0 0 2px #cfe0bd;
	}
	.article-surface[data-theme='night'] .body mark[data-colour='sky'],
	.article-surface[data-theme='night'] .body mark[data-colour='rose'],
	.article-surface[data-theme='night'] .body mark[data-colour='sage'] {
		color: #1c1a17;
	}
	/*
	 * A highlight is a highlighter: the words carry a soft wash. A comment is not
	 * a second line of decoration — it is a row of small dots under the words it
	 * belongs to. Strength changes the wash; no state draws a dashed underline.
	 */
	.article-surface .body mark[data-colour='comment'],
	.article-surface .body mark[data-colour='comment']:hover {
		background-color: transparent;
		background-image: radial-gradient(circle, #b08a72 1.05px, transparent 1.2px);
		background-size: 5px 5px;
		background-position: 0 100%;
		background-repeat: repeat-x;
		box-shadow: none;
		text-decoration: none;
	}
	/* A comment is dots under the words, whether or not the words are highlighted. */
	.article-surface .body mark[data-commented='true'] {
		background-image: radial-gradient(circle, #8a6b4f 1.05px, transparent 1.2px);
		background-size: 5px 5px;
		background-position: 0 100%;
		background-repeat: repeat-x;
	}
	.article-surface[data-theme='night'] .body mark[data-colour='comment'],
	.article-surface[data-theme='night'] .body mark[data-commented='true'] {
		background-image: radial-gradient(circle, #d2a878 1.05px, transparent 1.2px);
	}
	.article-surface[data-mark-intensity='quiet'] .body mark[data-colour='amber'] {
		background-color: color-mix(in srgb, #f5e1a7 48%, transparent);
		box-shadow: none;
	}
	.article-surface[data-mark-intensity='quiet'] .body mark[data-colour='sky'] {
		background-color: color-mix(in srgb, #b8dcf2 48%, transparent);
		box-shadow: none;
	}
	.article-surface[data-mark-intensity='quiet'] .body mark[data-colour='sage'] {
		background-color: color-mix(in srgb, #cfe0bd 48%, transparent);
		box-shadow: none;
	}
	.article-surface[data-mark-intensity='quiet'] .body mark[data-colour='rose'] {
		background-color: color-mix(in srgb, #f3bfc9 48%, transparent);
		box-shadow: none;
	}
	.article-surface[data-mark-intensity='balanced'] .body mark:not([data-colour='comment']) {
		box-shadow: none;
	}
	/*
	 * A plain highlight is a mark on the page, not a control. It must not react
	 * to hover: a colour that flashes promises an action that does not exist.
	 * Only a comment is interactive, and it says so with a pointer cursor.
	 */
	.end {
		margin: 3.5em 0 0;
		color: var(--r-muted);
		font-family: system-ui, -apple-system, sans-serif;
		font-size: 10px;
		letter-spacing: 0.2em;
		text-align: center;
		text-transform: uppercase;
	}

	.selection-menu {
		position: fixed;
		z-index: 9;
		display: flex;
		gap: 4px;
		padding: 5px;
		border-radius: 10px;
		border: 1px solid var(--r-line);
		background: var(--r-note);
		box-shadow:
			0 14px 36px rgb(20 15 10 / 0.26),
			0 2px 6px rgb(20 15 10 / 0.12);
		transform: translate(-50%, -100%);
		font-family: system-ui, -apple-system, sans-serif;
	}
	.selection-menu button {
		display: inline-flex;
		align-items: center;
		gap: 5px;
		height: 28px;
		padding: 0 9px;
		border: 0;
		border-radius: 7px;
		background: transparent;
		color: var(--r-fg);
		font: 500 12px/1 system-ui, -apple-system, sans-serif;
		cursor: pointer;
	}
	.selection-menu button:hover {
		background: var(--r-soft);
	}
	/* The ink itself is the control: a reader picks a colour, not a word. */
	.selection-menu .ink {
		width: 28px;
		padding: 0;
		justify-content: center;
	}
	.selection-menu .ink > span {
		width: 15px;
		height: 15px;
		border-radius: 50%;
		border: 1px solid rgb(28 26 23 / 0.22);
	}
	.ink[data-colour='amber'] > span { background: #f2e0a4; }
	.ink[data-colour='sage'] > span { background: #cfe0bd; }
	.ink[data-colour='sky'] > span { background: #b8dcf2; }
	.ink[data-colour='rose'] > span { background: #f3bfc9; }
	.selection-menu .comment-control {
		width: 30px;
		padding: 0;
		justify-content: center;
	}
	.comment-control svg {
		width: 15px;
		height: 15px;
		fill: none;
		stroke: currentColor;
		stroke-width: 1.6;
		stroke-linejoin: round;
	}
	.selection-menu .hair {
		width: 1px;
		height: 18px;
		align-self: center;
		background: var(--r-line);
	}

	.reading mark.flash { animation: mark-flash 1200ms ease-out; }
	@keyframes mark-flash {
		0% { box-shadow: 0 0 0 0 rgba(133, 91, 32, 0.55); }
		35% { box-shadow: 0 0 0 5px rgba(133, 91, 32, 0.28); }
		100% { box-shadow: 0 0 0 0 rgba(133, 91, 32, 0); }
	}
	@media (prefers-reduced-motion: reduce) {
		.reading mark.flash { animation: none; outline: 2px solid rgba(133, 91, 32, 0.55); outline-offset: 2px; }
	}
	.notes {
		position: sticky;
		top: 56px;
		align-self: start;
		height: calc(100vh - 56px);
		overflow-y: auto;
		padding: 24px 20px 40px;
		border-left: 1px solid var(--r-line);
		background: var(--r-panel);
		font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
	}
	.notes-head {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 10px;
		margin-bottom: 18px;
	}
	.notes-kicker {
		margin: 0 0 3px;
		color: var(--r-muted);
		font-size: 9.5px;
		font-weight: 650;
		letter-spacing: 0.16em;
		text-transform: uppercase;
	}
	.notes h2 {
		margin: 0;
		font-size: 20px;
		font-weight: 550;
		letter-spacing: -0.015em;
	}
	.notes h2 span {
		margin-left: 4px;
		color: var(--r-muted);
		font-size: 13px;
		font-weight: 500;
	}
	.close-notes {
		width: 28px;
		height: 28px;
		border: 0;
		border-radius: 7px;
		background: transparent;
		color: var(--r-muted);
		font-size: 20px;
		line-height: 1;
		cursor: pointer;
	}
	.close-notes:hover {
		background: var(--r-soft);
		color: var(--r-fg);
	}
	.empty {
		margin: 30px 0;
		padding: 18px;
		border-radius: 12px;
		background: var(--r-note);
		color: var(--r-muted);
		font-size: 12px;
		line-height: 1.55;
	}
	.empty-title {
		margin: 0 0 4px;
		color: var(--r-fg);
		font-size: 13px;
		font-weight: 600;
	}
	.empty p:last-child {
		margin: 0;
	}
	.note-form {
		margin-bottom: 18px;
		padding: 14px;
		border-radius: 12px;
		border: 1px solid var(--r-line);
		background: var(--r-note);
	}
	.note-form blockquote {
		margin: 0 0 12px;
		padding-left: 10px;
		border-left: 2px solid var(--r-accent);
		color: var(--r-fg);
		font-family: 'Source Serif 4', Georgia, serif;
		font-size: 14px;
		font-style: italic;
		line-height: 1.5;
	}
	.note-form label {
		display: block;
		margin-bottom: 6px;
		color: var(--r-muted);
		font-size: 11px;
		font-weight: 550;
	}
	.note-form textarea,
	.note textarea {
		display: block;
		width: 100%;
		min-height: 76px;
		margin: 0 0 10px;
		padding: 9px 10px;
		border: 1px solid var(--r-line);
		border-radius: 8px;
		background: var(--r-bg);
		color: var(--r-fg);
		font: 13px/1.5 system-ui, -apple-system, sans-serif;
		resize: vertical;
	}
	.note {
		margin: 0 0 10px;
		padding: 12px;
		border-radius: 12px;
		border-left: 3px solid var(--r-accent);
		background: var(--r-note);
	}
	.quote {
		display: block;
		width: 100%;
		margin: 0 0 7px;
		padding: 0;
		border: 0;
		background: none;
		color: var(--r-fg);
		font: italic 14px/1.45 'Source Serif 4', Georgia, serif;
		text-align: left;
		cursor: pointer;
	}
	.quote:hover {
		text-decoration: underline;
		text-underline-offset: 2px;
	}
	.note-text {
		margin: 0 0 9px;
		color: var(--r-fg);
		font-size: 12.5px;
		line-height: 1.5;
	}
	.note-actions {
		display: flex;
		justify-content: flex-end;
		gap: 6px;
	}
	.note-actions button {
		height: 27px;
		padding: 0 9px;
		border-radius: 7px;
		font: 500 11px/1 system-ui, -apple-system, sans-serif;
		cursor: pointer;
	}
	.note-actions .quiet {
		border: 1px solid var(--r-line);
		background: transparent;
		color: var(--r-fg);
	}
	.note-actions .quiet:hover {
		background: var(--r-soft);
	}
	.note-actions .solid {
		border: 1px solid transparent;
		background: var(--r-fg);
		color: var(--r-bg);
	}
	.notes-foot {
		margin: 22px 0 0;
		padding-top: 12px;
		border-top: 1px solid var(--r-line);
		color: var(--r-muted);
		font-size: 9.5px;
		line-height: 1.45;
	}
	.sr-status {
		position: absolute;
		width: 1px;
		height: 1px;
		overflow: hidden;
		clip-path: inset(50%);
	}
	.article-surface :focus-visible {
		outline: 2px solid var(--r-accent);
		outline-offset: 3px;
	}
	@media (max-width: 1000px) {
		.article-layout.notes-open {
			grid-template-columns: minmax(0, 1fr);
		}
		.reading mark.flash { animation: mark-flash 1200ms ease-out; }
	@keyframes mark-flash {
		0% { box-shadow: 0 0 0 0 rgba(133, 91, 32, 0.55); }
		35% { box-shadow: 0 0 0 5px rgba(133, 91, 32, 0.28); }
		100% { box-shadow: 0 0 0 0 rgba(133, 91, 32, 0); }
	}
	@media (prefers-reduced-motion: reduce) {
		.reading mark.flash { animation: none; outline: 2px solid rgba(133, 91, 32, 0.55); outline-offset: 2px; }
	}
	.notes {
			position: fixed;
			z-index: 5;
			top: auto;
			left: 0;
			right: 0;
			bottom: 0;
			height: auto;
			max-height: 62vh;
			padding: 18px 18px 28px;
			border-left: 0;
			border-top: 1px solid var(--r-line);
			border-radius: 18px 18px 0 0;
			box-shadow: 0 -16px 44px rgb(20 15 10 / 0.2);
		}
		.notes::before {
			content: '';
			display: block;
			width: 36px;
			height: 4px;
			margin: -6px auto 14px;
			border-radius: 99px;
			background: var(--r-line);
		}
	}
	@media (max-width: 640px) {
		.article-bar {
			min-height: 52px;
			padding: 0 10px;
			gap: 6px;
		}
		.bar-title {
			display: none;
		}
		.back,
		.bar-button {
			padding: 0 9px;
		}
		.reading {
			padding: 38px 20px 120px;
		}
		h1 {
			font-size: 2rem;
		}
		.body {
			font-size: calc(var(--article-size, 19px) - 1px);
		}
		.appearance {
			right: 10px;
			width: min(258px, calc(100vw - 20px));
		}
	}
	@media (prefers-reduced-motion: reduce) {
		.quote {
			scroll-behavior: auto;
		}
	}
</style>
