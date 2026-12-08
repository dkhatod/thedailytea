<script lang="ts">
	/**
	 * The article reader (docs/reader-rebuild-design.md (Stories and annotations)).
	 *
	 * A distraction-free reading surface with its own palette, type and notes.
	 * It is not paper: the edition's grain and pressed ink stop at the overlay
	 * edge.
	 *
	 * This file is the reader's *session*, not its surfaces: the palette tokens,
	 * the dialog's keys, focus and exit, and the marks the reader is making —
	 * what is selected, what is being drafted, what was just removed. The reading
	 * column, the comment cards, the notes panel, the bar, the appearance popover
	 * and the selection tools are their own components; each is handed what it
	 * shows and reports what was pressed.
	 */
	import { tick, type Snippet } from 'svelte';
	import type { EditionItem } from '../layout/types';
	import { depthBp } from './memory';
	import { popoverOwnsEscape } from '../layout/why';
	import ReaderAppearance from './ReaderAppearance.svelte';
	import ReaderArticle from './ReaderArticle.svelte';
	import ReaderComments from './ReaderComments.svelte';
	import ReaderNotes from './ReaderNotes.svelte';
	import ReaderSelectionMenu from './ReaderSelectionMenu.svelte';
	import ReaderToolbar from './ReaderToolbar.svelte';
	import { isMarkable, type Mark, type MarkColour } from './marks';
	import { readBlockSelection, selectBlockContents } from './selection';
	import type { ArticleFont, ArticleTheme } from './settings';
	import { useMarginNotes } from './useMarginNotes.svelte';
	import { useReaderExit } from './useReaderExit.svelte';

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
		/** The deepest point reached, in basis points, as the reader scrolls (amendment 1 §2). */
		onDepth?: (depth: number) => void;
		/** "Not this one": the reader's own word that the paper should not offer it again. */
		onDismiss?: () => void;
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
		onDepth,
		onDismiss,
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
	let dismissNote = $state('');

	// Comments sit beside the words they belong to, in a gutter of their own.
	let readingWrap = $state<HTMLElement>();
	// `null`, not `undefined`: the composer's field is a bindable with a fallback,
	// and Svelte refuses to bind undefined into one (props_invalid_value).
	let inlineField = $state<HTMLTextAreaElement | null>(null);

	/** A comment has words to point at; a bare highlight does not. */
	const notebookNavigation = $derived(annotationStudy && (backLabel === 'Notebook' || backLabel === 'Back to notebook'));
	const commented = $derived(marks.filter((mark) => mark.note));
	const anchoredPresentation = $derived(annotationStudy || anchoredComments);
	/**
	 * The comment gutter measures and places its own cards; the reader says which
	 * cards go beside which anchor and never queries the text itself.
	 */
	const gutter = useMarginNotes({
		wrap: () => readingWrap,
		notes: () => [
			...commented.map((mark) => ({
				id: mark.id,
				anchor: article?.querySelector(`[data-mark-id="${mark.id}"]`) ?? null,
				fallbackHeight: 56
			})),
			...pendingNote
				? [
						{
							id: '__composer',
							anchor: article?.querySelector(`[data-block-index="${pendingNote.blockIndex}"]`) ?? null,
							fallbackHeight: 150
						}
					]
				: []
		]
	});

	const inlineComments = $derived(anchoredPresentation && gutter.wide);
	let appearanceOpen = $state(false);
	let pending = $state<(Pending & { x: number; y: number }) | null>(null);
	let pendingNote = $state<Pending | null>(null);
	/** Nothing to show means no gutter, and the reading column stays centred. */
	const hasComments = $derived(commented.length > 0 || pendingNote !== null);
	const showInline = $derived(inlineComments && hasComments);
	/** No room for a gutter: the comments follow the article instead of vanishing. */
	const belowComments = $derived(anchoredPresentation && !gutter.wide && hasComments);
	/** Where the comment cards go, decided once: beside the text or under it. */
	const commentPlacement = $derived(showInline ? 'gutter' : belowComments ? 'below' : 'none');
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
			exit.closeAndPop();
			return;
		}
		if (event.key !== 'Escape') return;
		// An open popover owns this press; the platform closes it (see why.ts).
		if (popoverOwnsEscape()) return;
		event.preventDefault();
		if (appearanceOpen) appearanceOpen = false;
		else if (notesOpen) {
			notesOpen = false;
			pendingNote = null;
		} else exit.closeAndPop();
	}

	// Read when the reader acts, not when it opens: a host may hand in a fresh
	// callback between renders, and the exit must use the one it was given.
	const exit = useReaderExit({
		onClose: () => onClose(),
		onWheelBack: () => onWheelBack?.()
	});

	$effect(() => {
		// Place the composer beside its block before it takes focus. Focus on a card
		// still at the top of the column scrolls the reading there, and the writer
		// loses the passage they marked (TASK-DK0083).
		if (!pendingNote) return;
		void tick().then(async () => {
			gutter.place();
			// The card is drawn only once it has an offset (a card at the top of
			// the column would read as a comment that moved), so the field is
			// focusable one render after it was measured.
			await tick();
			inlineField?.focus({ preventScroll: true });
		});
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

	/**
	 * The reading, measured as it happens: the one scroll container for A4 and phone reports the
	 * share of the piece the reader has reached, and the host decides when that is worth a write
	 * (`memory.ts` `nextDepthStep`). A failed measure never stops the reading.
	 */
	function onScroll(): void {
		pending = null;
		if (!surface) return;
		onDepth?.(depthBp(surface.scrollTop, surface.clientHeight, surface.scrollHeight));
	}

	/** The reader says the piece is not for them. The words say what happened, not what to do. */
	function notThisOne(): void {
		onDismiss?.();
		dismissNote = 'Noted. The paper will not offer this again.';
	}

	/** A commented underline takes you to what you wrote about it. */
	async function scrollToComment(id: string): Promise<void> {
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

	/**
	 * A click on the dotted words opens their comment. A drag that selected those
	 * words is a reader marking a new passage, not asking to read an old comment.
	 */
	function openCommented(id: string): void {
		if (window.getSelection()?.toString()) return;
		void scrollToComment(id);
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
	onscroll={onScroll}
	onkeydown={keyOnBlock}
	onwheel={exit.onWheel}
>
	<ReaderToolbar
		title={item.title}
		{backLabel}
		{annotationStudy}
		{notebookHref}
		{navigationReady}
		{notesOpen}
		markCount={marks.length}
		{appearanceOpen}
		{anchoredPresentation}
		{headerTools}
		bind:backButton
		onBack={exit.closeAndPop}
		onNotebook={onNotebook}
		onToggleNotes={() => {
			notesOpen = !notesOpen;
			if (!notesOpen) pendingNote = null;
			else setTimeout(() => noteField?.focus(), 0);
		}}
		onToggleAppearance={() => (appearanceOpen = !appearanceOpen)}
	/>

	<ReaderAppearance
		open={appearanceOpen}
		{theme}
		{font}
		{intensity}
		{annotationStudy}
		{onTheme}
		{onFont}
		{onTextSize}
		{onIntensity}
		onClose={() => (appearanceOpen = false)}
	/>


{#snippet undoStatus()}
	{#if annotationStudy && deletedComment}
		<p role="status">Comment deleted. <button class="undo-comment" type="button" onclick={() => void undoComment()}>Undo</button></p>
	{/if}
	{#if annotationStudy && deletedMark}
		<p role="status">Mark removed. <button class="undo-mark" type="button" onclick={() => void undoRemove()}>Undo</button></p>
	{/if}
{/snippet}

<div class="article-layout" class:notes-open={notesOpen && !anchoredPresentation} class:inline-comments={inlineComments}>
		<div class="reading-wrap" bind:this={readingWrap}>
		<ReaderArticle
			{item}
			{marks}
			{timezone}
			{theme}
			{font}
			{intensity}
			{annotationStudy}
			{anchoredPresentation}
			{navigationReady}
			{flashId}
			bind:element={article}
			onOpenComment={(id) => openCommented(id)}
			onScrollToComment={(id) => void scrollToComment(id)}
		/>

		<ReaderComments
			where={commentPlacement}
			{commented}
			{pendingNote}
			bind:noteText
			bind:field={inlineField}
			{editingId}
			bind:editText
			{annotationStudy}
			tops={gutter.tops}
			headingTop={gutter.headingTop}
			isActive={(mark) => activeComment === mark.id || onActiveRange(mark)}
			onSaveDraft={() => void savePendingNote()}
			onCancelDraft={cancelPendingNote}
			onComposerKeys={composerKeys}
			onQuote={(id) => scrollToMark(id)}
			onEdit={(mark) => void beginEdit(mark)}
			onRemove={(mark) => void (annotationStudy ? removeComment(mark) : remove(mark.id))}
			onSaveEdit={(id) => void saveEdit(id)}
			onCancelEdit={() => (editingId = null)}
		/>
		</div>

		{#if notesOpen && !anchoredPresentation}
			<ReaderNotes
				{marks}
				{annotationStudy}
				{editingId}
				bind:editText
				{activeComment}
				{pendingNote}
				bind:noteText
				bind:field={noteField}
				undo={undoStatus}
				onClose={() => (notesOpen = false)}
				onSaveDraft={() => void savePendingNote()}
				onCancelDraft={cancelPendingNote}
				onQuote={(id) => scrollToMark(id)}
				onEdit={(mark) => void beginEdit(mark)}
				onRemove={(mark) => void (annotationStudy && mark.note ? removeComment(mark) : remove(mark.id))}
				onSaveEdit={(id) => void saveEdit(id)}
				onCancelEdit={() => (editingId = null)}
			/>
		{/if}
	</div>

	{#if onDismiss}
		<!-- The quiet end of the piece: a reader who did not want it says so once. -->
		<div class="article-tail">
			<button type="button" class="not-this-one" onclick={notThisOne}>Not this one</button>
			<p class="not-this-one-note" role="status">{dismissNote}</p>
		</div>
	{/if}

	{#if anchoredPresentation && (deletedComment || deletedMark)}
		<!-- The anchored reader has no notes panel to hold the undo, so it floats
		     where the deleted card was last seen. -->
		<div class="undo-toast">{@render undoStatus()}</div>
	{/if}

	{#if pending}
		<ReaderSelectionMenu x={pending.x} y={pending.y} onHighlight={(colour) => void highlightSelected(colour)} onComment={noteSelected} />
	{/if}

	<p class="sr-status" role="status" aria-live="polite">{status}</p>
</div>

<style>
	.undo-mark { min-height: 40px; padding: 0 12px; cursor: pointer; }
	.undo-toast {
		position: fixed;
		left: 50%;
		bottom: 20px;
		z-index: 30;
		display: flex;
		gap: 10px;
		align-items: center;
		padding: 9px 14px;
		border: 1px solid var(--r-line);
		border-radius: 999px;
		background: var(--r-note);
		color: var(--r-fg);
		box-shadow: 0 10px 28px rgb(20 15 10 / 0.2);
		transform: translateX(-50%);
		font: 12px/1.4 system-ui, sans-serif;
	}
	.undo-toast p { margin: 0; }
	.undo-toast button { padding: 0; border: 0; background: none; color: var(--r-accent); font: inherit; font-weight: 600; text-decoration: underline; cursor: pointer; }
	.undo-toast button:focus-visible { outline: 2px solid var(--r-accent); outline-offset: 3px; border-radius: 3px; }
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
	.reading-wrap { position: relative; width: min(720px, 100%); margin-inline: auto; }
	.article-tail {
		display: flex;
		flex-wrap: wrap;
		gap: 4px 14px;
		align-items: baseline;
		width: min(720px, 100%);
		margin: 0 auto 64px;
		padding-top: 14px;
		border-top: 1px solid var(--r-line);
	}
	.not-this-one {
		min-height: 40px;
		padding: 0;
		border: 0;
		background: none;
		color: var(--r-muted);
		font: inherit;
		font-size: 13px;
		text-decoration: underline;
		text-underline-offset: 3px;
		cursor: pointer;
	}
	.not-this-one:hover { color: var(--r-accent); }
	.not-this-one-note { margin: 0; color: var(--r-muted); font-size: 13px; }
	.article-layout.notes-open {
		grid-template-columns: minmax(0, 1fr) 350px;
	}
	.sr-status {
		position: absolute;
		width: 1px;
		height: 1px;
		overflow: hidden;
		clip-path: inset(50%);
	}
	.article-surface :global(:focus-visible) {
		outline: 2px solid var(--r-accent);
		outline-offset: 3px;
	}
	@media (max-width: 1000px) {
		.article-layout.notes-open {
			grid-template-columns: minmax(0, 1fr);
		}
	}
</style>
