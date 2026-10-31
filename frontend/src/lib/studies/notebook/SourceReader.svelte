<script lang="ts">
	import { tick } from 'svelte';
	import CommentCard from '../../reader/CommentCard.svelte';
	import Media from '../../renderers/Media.svelte';
	import { segmentBlock, type Mark } from '../../reader/marks';
	import { readBlockSelection, selectBlockContents } from '../../reader/selection';
	import type { EditionItem } from '../../layout/types';
	import type { StudyMark } from './fixtures';
	import { emptySourceDraft, type SourceDraft, type SourceRange } from './sourceDraft';

	/**
	 * The split reader. It holds the article inside the margin pane so marking
	 * and writing never share a route. Geometry is the same as the full reader:
	 * a mark is an offset range inside one stored block.
	 */
	let {
		source,
		marks,
		draft: suppliedDraft,
		intensity = 'quiet',
		onCreate,
		onChangeNote,
		onDelete,
		deleteLabel = 'Delete comment',
		onFocusMode,
		onPopOut,
		focusBlock,
		onClose,
		backLabel
	}: {
		source: { id: string; item: EditionItem };
		marks: StudyMark[];
		draft?: SourceDraft;
		intensity?: 'quiet' | 'balanced' | 'visible';
		onCreate: (mark: Omit<Mark, 'id'>) => Promise<StudyMark | null>;
		onChangeNote: (id: string, note: string) => Promise<boolean | void>;
		onDelete: (id: string) => Promise<boolean | void>;
		deleteLabel?: string;
		/** A comment needs room: the host widens the margin while one is open. */
		onFocusMode?: (open: boolean) => void;
		onPopOut?: () => void;
		focusBlock?: number;
		onClose: () => void;
		/** When set, the header carries a back button with this name. */
		backLabel?: string;
	} = $props();

	let localDraft = $state(emptySourceDraft());
	const draft = $derived(suppliedDraft ?? localDraft);
	let selected = $state<SourceRange | null>(null);
	let barAt = $state({ x: 0, y: 0 });
	let article = $state<HTMLDivElement>();
	let container = $state<HTMLElement>();

	$effect(() => {
		const index = focusBlock;
		const element = article;
		if (index === undefined || !element) return;
		void tick().then(() => {
			if (element.isConnected) element.querySelector<HTMLElement>(`[data-block-index="${index}"]`)?.scrollIntoView({ block: 'center' });
		});
	});

	const blocks = $derived(source.item.body ?? []);
	const commented = $derived([...marks].filter((mark) => !!mark.note).sort((a, b) => a.blockIndex - b.blockIndex || a.startOffset - b.startOffset));

	/** Shared range reader refuses cross-block and foreign-reader selections. */
	function readSelection(): SourceRange | null {
		return article ? readBlockSelection(article, window.innerWidth) : null;
	}

	function place(rect: DOMRect) {
		const width = 228;
		barAt = {
			x: Math.max(8, Math.min(rect.left + rect.width / 2 - width / 2, window.innerWidth - width - 8)),
			y: Math.min(rect.bottom + 8, window.innerHeight - 60)
		};
	}

	/**
	 * A pointerup anywhere used to redraw the selection state, which cleared an
	 * open composer when its own Save button was pressed. Chrome that belongs to
	 * the reader keeps its state; only a release inside the text changes it.
	 */
	function capture(event: PointerEvent) {
		const target = event.target instanceof Element ? event.target : null;
		if (target && container?.contains(target) && target.closest('.split-head, .split-bar, .split-composer')) return;
		if (!target || !article?.contains(target)) { selected = null; return; }
		if (draft.composer || draft.editing || draft.busy) return;
		const next = readSelection();
		selected = next;
		if (next) {
			const range = window.getSelection();
			if (range && range.rangeCount) place(range.getRangeAt(0).getBoundingClientRect());
		}
	}

	function clearSelection() {
		selected = null;
		const selection = window.getSelection();
		if (selection?.anchorNode && article?.contains(selection.anchorNode)) selection.removeAllRanges();
	}

	async function mark(kind: 'highlight' | 'comment') {
		const state = draft;
		if (!selected || state.busy) return;
		const range = selected;
		if (kind === 'comment') {
			state.composer = { range, text: '' };
			selected = null;
			await tick();
			document.getElementById('split-comment')?.focus();
			return;
		}
		state.busy = true;
		state.problem = '';
		try {
			if (await onCreate({ ...range, colour: 'amber', note: null })) clearSelection();
			else state.problem = 'The highlight was not saved. Try again.';
		} catch { state.problem = 'The highlight was not saved. Try again.'; }
		finally { state.busy = false; }
	}

	async function saveComment() {
		const state = draft;
		const composer = state.composer;
		if (!composer || state.busy) return;
		const text = composer.text.trim();
		if (!text) return;
		// The writer is done with the composer the moment they press save: the card
		// shows immediately, so the box must not sit there waiting to be told.
		state.composer = null;
		state.busy = true;
		state.problem = '';
		clearSelection();
		try {
			const saved = await onCreate({ ...composer.range, colour: 'amber', note: text });
			if (!saved) {
				// Nothing was kept, so give the words back instead of losing them.
				state.problem = 'The comment was not saved. Try again.';
				state.composer = composer;
			}
		} catch {
			state.problem = 'The comment was not saved. Try again.';
			state.composer = composer;
		}
		finally { state.busy = false; }
	}

	async function saveEdit() {
		const state = draft;
		const editing = state.editing;
		if (!editing || state.busy) return;
		const text = state.editText.trim();
		if (!text) return;
		state.busy = true;
		state.problem = '';
		try {
			if (await onChangeNote(editing.id, text) !== false) state.editing = null;
			else state.problem = 'The comment was not saved. Try again.';
		} catch { state.problem = 'The comment was not saved. Try again.'; }
		finally { state.busy = false; }
	}

	async function removeMark(id: string) {
		const state = draft;
		if (state.busy) return;
		state.busy = true;
		state.problem = '';
		try {
			if (await onDelete(id) === false) state.problem = 'The annotation was not deleted.';
			else if (state.editing?.id === id) state.editing = null;
		} catch { state.problem = 'The annotation was not deleted. Try again.'; }
		finally { state.busy = false; }
	}

	let lastFocusMode = false;
	$effect(() => {
		const open = !!draft.composer || !!draft.editing;
		if (open === lastFocusMode) return;
		lastFocusMode = open;
		onFocusMode?.(open);
	});

	/** The passage a run of comment cards belongs to. Two comments can name the same
	 *  words, so a reveal is keyed by the range, not by one mark's id. */
	type MarkRange = { blockIndex: number; startOffset: number; endOffset: number };
	let revealedRange = $state<MarkRange | null>(null);

	const sharesRange = (mark: StudyMark, range: MarkRange | null): boolean =>
		!!range && mark.blockIndex === range.blockIndex && mark.startOffset === range.startOffset && mark.endOffset === range.endOffset;

	/** The drawn passages that belong to the revealed words. */
	const revealed = (id: string): boolean => {
		const mark = marks.find((row) => row.id === id);
		return mark ? sharesRange(mark, revealedRange) : false;
	};

	/** Clicking a dotted underline shows every comment written on those words. */
	function reveal(mark: StudyMark): void {
		const range = { blockIndex: mark.blockIndex, startOffset: mark.startOffset, endOffset: mark.endOffset };
		void tick().then(() => {
			const card = container?.querySelector<HTMLElement>(`[data-comment-id="${mark.id}"]`);
			if (!card) return;
			card.scrollIntoView({ behavior: 'smooth', block: 'center' });
			revealedRange = range;
			setTimeout(() => {
				if (sharesRange(mark, revealedRange)) revealedRange = null;
			}, 1600);
		});
	}

	function open(mark: StudyMark) {
		draft.editing = { id: mark.id, text: mark.note ?? '' };
		draft.editText = mark.note ?? '';
		// The card focuses its own field when it opens for editing.
	}

	/** Grows with the text, so a long comment never scrolls inside a small box. */
	function autogrow(node: HTMLTextAreaElement) {
		const resize = () => {
			node.style.height = 'auto';
			node.style.height = `${node.scrollHeight}px`;
		};
		resize();
		node.addEventListener('input', resize);
		return { update: resize, destroy: () => node.removeEventListener('input', resize) };
	}

	function keydown(event: KeyboardEvent) {
		const target = event.target;
		if (!(target instanceof HTMLElement) || !container?.contains(target) || event.defaultPrevented) return;
		if (event.key === 'Escape') {
			event.preventDefault();
			event.stopPropagation();
			if (draft.busy) return;
			if (draft.composer) draft.composer = null;
			else if (draft.editing) draft.editing = null;
			else if (selected) clearSelection();
			else onClose();
		} else if (!draft.busy && !draft.composer && !draft.editing && !event.metaKey && !event.ctrlKey && !event.altKey && target.hasAttribute('data-block-index') && article?.contains(target) && ['h', 'n'].includes(event.key.toLowerCase())) {
			event.preventDefault();
			selectBlockContents(target);
			selected = readSelection();
			void mark(event.key.toLowerCase() === 'h' ? 'highlight' : 'comment');
		}
	}
</script>

<svelte:window onpointerup={capture} onkeydowncapture={keydown} />

<section class="split-reader" aria-label="Article reader" data-intensity={intensity} bind:this={container}>
	{#if draft.problem}<p class="split-problem" role="status">{draft.problem}</p>{/if}
	<header class="split-head">
		{#if backLabel}<button type="button" class="back" aria-label={backLabel} title={backLabel} onclick={onClose}>
			<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M9.5 3.5 4.5 8l5 4.5" /></svg>
		</button>{/if}
		<p>
			<span class="eyebrow">{source.item.sectionKey} · {source.item.source}</span>
			<strong>{source.item.title}</strong>
		</p>
		{#if onPopOut}<button class="quiet pop-out" aria-label="Open in full reader" title="Open in full reader" onclick={onPopOut}>
			<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14 4h6v6M20 4l-8 8M9 5H5v14h14v-4" /></svg>
		</button>{/if}
	</header>

	<div class="split-columns">
	<div class="split-body" bind:this={article}>
		{#each blocks as block, index (index)}
			{#if 'text' in block}
				<svelte:element this={block.kind === 'heading' ? 'h3' : block.kind === 'code' ? 'pre' : 'p'} data-block-index={index} tabindex="0" aria-keyshortcuts="H N" class={block.kind === 'quote' ? 'quote' : ''}>
					{#each segmentBlock(block.text, marks.filter((m) => m.blockIndex === index)) as segment, i (i)}
						{#if segment.markId}
							<button
								class="mark-text"
								aria-label={marks.find((m) => m.id === segment.markId)?.note ? 'Open comment' : 'Open highlight'}
								onclick={() => reveal(marks.find((m) => m.id === segment.markId)!)}
							><mark data-mark-id={segment.markId} data-colour={segment.colour} class:commented={!!marks.find((m) => m.id === segment.markId)?.note} class:flash={revealed(segment.markId)}>{segment.text}</mark></button>
						{:else}{segment.text}{/if}
					{/each}
				</svelte:element>
			{:else if block.kind === 'image'}
				<figure><Media image={{ url: block.url, alt: block.alt ?? '' }} ratio="" /></figure>
			{:else if block.kind === 'list'}
				<svelte:element this={block.ordered ? 'ol' : 'ul'}>
					{#each block.items as item, i (i)}<li>{item}</li>{/each}
				</svelte:element>
			{/if}
		{/each}
		{#if !blocks.length && source.item.summary}<p>{source.item.summary}</p>{/if}

		<p class="split-hint">Select a sentence to highlight it, or to leave a comment.</p>
	</div>
	<aside class="split-comments" aria-label="Comments in this article">
		<p class="eyebrow">COMMENTS <span>{commented.length}</span></p>
		{#if draft.composer}
		<form
			class="split-composer"
			onsubmit={(event) => { event.preventDefault(); void saveComment(); }}
		>
			<p class="eyebrow">COMMENT ON YOUR SELECTION</p>
			<blockquote>“{draft.composer.range.quote}”</blockquote>
			<textarea id="split-comment" bind:value={draft.composer.text} readonly={draft.busy} rows="1" aria-label="Comment" placeholder="What do you want to remember?" use:autogrow></textarea>
			<div class="composer-actions">
				<button type="submit" class="icon-action" aria-label="Save comment" title={draft.composer.text.trim() ? 'Save comment' : 'Write something first'} disabled={draft.busy || !draft.composer.text.trim()}><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m5 13 4 4L19 7" /></svg></button>
				<button type="button" class="icon-action" aria-label="Cancel" title="Cancel" disabled={draft.busy} onclick={() => (draft.composer = null)}><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" /></svg></button>
			</div>
		</form>
	{/if}

		{#each commented as mark (mark.id)}
			<div class="card-slot" class:revealed={sharesRange(mark, revealedRange)} data-comment-id={mark.id}>
				<CommentCard
					label="Comment"
					quote={mark.quote}
					busy={draft.busy}
					{deleteLabel}
					note={mark.note ?? ''}
					editing={draft.editing?.id === mark.id}
					bind:editText={draft.editText}
					onQuote={() => reveal(mark)}
					onEdit={() => open(mark)}
					onDelete={() => void removeMark(mark.id)}
					onSave={() => void saveEdit()}
					onCancel={() => (draft.editing = null)}
				/>
			</div>
		{/each}
		{#if !commented.length}
			<p class="split-comments-empty">Select a passage and choose Comment.</p>
		{/if}
	</aside>
	</div>

	{#if selected}
		<div class="split-bar" style:left="{barAt.x}px" style:top="{barAt.y}px" role="group" aria-label="Mark the selection">
			<button onpointerdown={(event) => event.preventDefault()} disabled={draft.busy} onclick={() => void mark('highlight')}>Highlight</button>
			<button onpointerdown={(event) => event.preventDefault()} disabled={draft.busy} onclick={() => void mark('comment')}>Comment</button>
		</div>
	{/if}

</section>

<style>
	.split-problem { margin: 0; padding: 10px 16px; color: var(--n-fg); font: 12px/1.6 system-ui, sans-serif; border-bottom: 1px solid var(--n-line); }
	.split-reader {
		/* The shared CommentCard takes its colours from the host. */
		--card-line: var(--n-line);
		--card-bg: var(--n-note);
		--card-fg: var(--n-fg);
		--card-muted: var(--n-muted);
		--card-soft: var(--n-soft);
		--card-accent: #c5a85d;
		display: flex; flex-direction: column; min-height: 0; height: 100%; container-type: inline-size; }
	/* One scroll for the whole tab: the article, then its comments beneath it. */
	.split-columns { flex: 1; min-height: 0; overflow-y: auto; scroll-behavior: smooth; }
	@media (prefers-reduced-motion: reduce) { .split-columns { scroll-behavior: auto; } }
	/* The article sits beside your writing in a narrow column, so its comments go
	   below it rather than nowhere: the tab is meant to be the reading itself. */
	/* A revealed card is the one the article just pointed at. */
	.card-slot { min-width: 0; }
	/* The margin column is narrow: three lines of quotation is enough there. */
	.card-slot :global(.comment-card .quote) { display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 3; line-clamp: 3; overflow: hidden; }
	.card-slot.revealed > :global(.comment-card) { border-color: #cbb072; box-shadow: 0 0 0 2px #cbb07255; }
	.split-comments { min-width: 0; display: flex; flex-direction: column; gap: 10px; margin-top: 6px; padding: 4px 20px 44px; border-top: 1px solid var(--n-line); }
	@container (min-width: 470px) {
		.split-columns { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 218px); }
		.split-comments { margin-top: 0; padding: 18px 14px 40px; border-top: 0; border-left: 1px solid var(--n-line); }
	}
	.split-comments .eyebrow { margin: 20px 0 12px; }
	.split-comments .eyebrow span { margin-left: 5px; color: var(--n-muted); }
	.split-body mark.flash { animation: split-flash 1300ms ease-out; }
	@keyframes split-flash {
		0% { box-shadow: 0 0 0 0 #855b2088; }
		35% { box-shadow: 0 0 0 4px #855b2033; }
		100% { box-shadow: 0 0 0 0 #855b2000; }
	}
	@media (prefers-reduced-motion: reduce) { .split-body mark.flash { animation: none; outline: 2px solid #855b2088; outline-offset: 2px; } }
	.composer-actions { display: flex; gap: 6px; margin-top: 8px; }
	.icon-action { display: grid; place-items: center; width: 26px; height: 26px; padding: 0; border: 1px solid var(--n-line); border-radius: 7px; background: var(--n-note); color: var(--n-fg); cursor: pointer; }
	.icon-action:hover { border-color: #cbb072; }
	.icon-action svg { width: 14px; height: 14px; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }
	.split-composer textarea { width: 100%; padding: 8px 9px; border: 1px solid var(--n-line); border-radius: 8px; background: var(--n-note); color: var(--n-fg); font: 12px/1.6 system-ui, sans-serif; resize: none; overflow: hidden; box-sizing: border-box; }
	.split-composer { position: static; margin: 0 0 10px; border: 1px solid var(--n-line); border-radius: 10px; }
	.split-comments-empty { margin: 0; color: var(--n-muted); font: 11px/1.6 system-ui, sans-serif; }
	.split-head { display: flex; align-items: center; gap: 10px; padding: 10px 12px; border-bottom: 1px solid var(--n-line); }
	.split-head p { flex: 1; min-width: 0; margin: 0; display: grid; gap: 2px; }
	.split-head .eyebrow { margin: 0; }
	.split-head strong { font: 600 14px/1.3 'Source Serif 4', Georgia, serif; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
	.pop-out { display: grid; place-items: center; width: 30px; height: 30px; padding: 0; }
	.pop-out svg { width: 15px; height: 15px; fill: none; stroke: currentColor; stroke-width: 1.6; stroke-linecap: round; stroke-linejoin: round; }
	/* Back sits on the title's row, so leaving the source costs no chrome of its own. */
	.back { flex: none; display: grid; place-items: center; min-width: 28px; min-height: 28px; padding: 0; border: 0; border-radius: 6px; background: transparent; color: var(--n-muted); cursor: pointer; }
	.back:hover { background: var(--n-soft); }
	.back svg { width: 15px; height: 15px; fill: none; stroke: currentColor; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; }
	.split-body { padding: 18px 20px 30px; font: 16px/1.75 'Source Serif 4', Georgia, serif; }
	.split-body :global(p) { margin: 0 0 1.05em; }
	.split-body :global(h3) { margin: 1.5em 0 0.55em; font-size: 1.1em; }
	.split-body :global(pre) { white-space: pre-wrap; overflow-wrap: anywhere; font: 13px/1.6 monospace; margin-bottom: 1.3em; }
	.split-body :global(ul), .split-body :global(ol) { padding-left: 1.4em; margin-bottom: 1.3em; }
	.split-body :global(ul) { list-style: disc; }
	.split-body :global(ol) { list-style: decimal; }
	.split-body figure { margin: 1em 0; }
	.split-body .quote { border-left: 2px solid var(--n-accent); padding-left: 12px; font-style: italic; }
	/* Keep the host's ink at every intensity; colour belongs to the mark, not the text. */
	.split-body mark { --mark-fill: var(--n-mark-amber, #f2e0a4); color: var(--n-fg); cursor: pointer; border-radius: 2px; box-decoration-break: clone; background: color-mix(in srgb, var(--mark-fill) var(--mark-strength, 14%), transparent); }
	.mark-text { padding: 0; border: 0; background: none; color: inherit; font: inherit; text-align: left; cursor: pointer; }
	.split-body mark[data-colour='sage'] { --mark-fill: var(--n-mark-sage, #cfe0bd); }
	.split-body mark[data-colour='sky'] { --mark-fill: var(--n-mark-sky, #b8dcf2); }
	.split-body mark[data-colour='rose'] { --mark-fill: var(--n-mark-rose, #f3bfc9); }
	/* Quiet keeps a restrained wash and a definite edge instead of fading the ink. */
	.split-reader[data-intensity='quiet'] mark:not(.commented) { border-bottom: 2px solid color-mix(in srgb, var(--mark-fill) 30%, var(--n-fg)); }
	.split-reader[data-intensity='balanced'] { --mark-strength: 52%; }
	.split-reader[data-intensity='visible'] { --mark-strength: 100%; }
	/* A comment gains dots and keeps the wash it has at every intensity; it never
	   adds a second line, and it is never invisible. */
	.split-body mark.commented {
		background-image: radial-gradient(circle, #8a6b4f 1.05px, transparent 1.2px);
		background-size: 5px 5px;
		background-position: 0 100%;
		background-repeat: repeat-x;
	}
	.split-hint { margin-top: 26px; color: var(--n-muted); font: 11px/1.6 system-ui, sans-serif; }
	.split-bar { position: fixed; z-index: 60; display: flex; gap: 4px; padding: 5px; border-radius: 9px; background: var(--n-toolbar-bg, #211e19); box-shadow: 0 8px 24px #211e1933; }
	.split-bar button { min-height: 30px; padding: 0 10px; border: 0; border-radius: 6px; background: transparent; color: var(--n-toolbar-fg, #fbf8f1); font: 11px/1 system-ui, sans-serif; cursor: pointer; }
	.split-bar button:hover { text-decoration: underline; text-underline-offset: 3px; }
	.split-composer { display: grid; gap: 8px; padding: 12px 13px; background: var(--n-note); }
	.split-composer .eyebrow { margin: 0; }
	.split-composer blockquote { margin: 0; padding-left: 10px; border-left: 2px solid #c5a85d; font: italic 12px/1.6 'Source Serif 4', Georgia, serif; color: var(--n-muted); }
	.split-composer textarea { width: 100%; box-sizing: border-box; padding: 8px; border: 1px solid var(--n-line); border-radius: 7px; background: var(--n-note); color: var(--n-fg); font: 13px/1.6 system-ui, sans-serif; resize: vertical; }
	.split-composer div { display: flex; gap: 6px; }
	.split-composer button { min-height: 32px; padding: 0 12px; border-radius: 7px; border: 1px solid var(--n-line); background: transparent; color: var(--n-fg); font: 11px system-ui, sans-serif; cursor: pointer; }
	@media (max-width: 900px) {
		.split-head { padding: 10px 14px; }
		.split-body { font-size: 17px; padding: 16px 16px 48px; }
	}
	@media (hover: none), (pointer: coarse) { .back { min-width: 44px; min-height: 44px; } }
</style>
