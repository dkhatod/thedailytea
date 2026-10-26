<script lang="ts">
	import { tick } from 'svelte';
	import { segmentBlock, type Mark } from '../../reader/marks';
	import type { EditionItem } from '../../layout/types';
	import type { StudyMark } from './fixtures';

	/**
	 * The split reader. It holds the article inside the margin pane so marking
	 * and writing never share a route. Geometry is the same as the full reader:
	 * a mark is an offset range inside one stored block.
	 */
	let {
		source,
		marks,
		intensity = 'quiet',
		onCreate,
		onChangeNote,
		onDelete,
		onFocusMode,
		onPopOut,
		onClose
	}: {
		source: { id: string; item: EditionItem };
		marks: StudyMark[];
		intensity?: 'quiet' | 'balanced' | 'visible';
		onCreate: (mark: Omit<Mark, 'id'>) => Promise<StudyMark | null>;
		onChangeNote: (id: string, note: string) => Promise<void>;
		onDelete: (id: string) => Promise<void>;
		/** A comment needs room: the host widens the margin while one is open. */
		onFocusMode?: (open: boolean) => void;
		onPopOut: () => void;
		onClose: () => void;
	} = $props();

	type Range = { blockIndex: number; startOffset: number; endOffset: number; quote: string };
	let selected = $state<Range | null>(null);
	let barAt = $state({ x: 0, y: 0 });
	let composer = $state<{ range: Range; text: string } | null>(null);
	let editing = $state<{ id: string; text: string } | null>(null);
	let busy = $state(false);

	const blocks = $derived(source.item.body ?? []);
	const commented = $derived([...marks].filter((mark) => !!mark.note).sort((a, b) => a.blockIndex - b.blockIndex || a.startOffset - b.startOffset));

	function blockAt(node: Node | null): HTMLElement | null {
		const element = node instanceof Element ? node : (node?.parentElement ?? null);
		return element?.closest<HTMLElement>('[data-block-index]') ?? null;
	}

	function textOf(index: number): string {
		const block = blocks[index] as { text?: unknown } | undefined;
		return typeof block?.text === 'string' ? block.text : '';
	}

	/** Offsets within one block, or nothing. Cross-block selection is refused. */
	function readSelection(): Range | null {
		const range = window.getSelection();
		if (!range || range.isCollapsed || range.rangeCount === 0) return null;
		const startBlock = blockAt(range.getRangeAt(0).startContainer);
		const endBlock = blockAt(range.getRangeAt(0).endContainer);
		if (!startBlock || startBlock !== endBlock) return null;
		const blockIndex = Number(startBlock.dataset.blockIndex);
		const text = textOf(blockIndex);
		const box = document.createRange();
		box.selectNodeContents(startBlock);
		box.setEnd(range.getRangeAt(0).startContainer, range.getRangeAt(0).startOffset);
		const startOffset = box.toString().length;
		const endOffset = startOffset + range.toString().length;
		if (endOffset <= startOffset || endOffset > text.length) return null;
		return { blockIndex, startOffset, endOffset, quote: text.slice(startOffset, endOffset) };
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
		if (target?.closest('.split-head, .split-bar, .split-composer')) return;
		const next = readSelection();
		selected = next;
		composer = null;
		if (next) {
			const range = window.getSelection();
			if (range && range.rangeCount) place(range.getRangeAt(0).getBoundingClientRect());
		}
	}

	function clearSelection() {
		selected = null;
		window.getSelection()?.removeAllRanges();
	}

	async function mark(kind: 'highlight' | 'comment') {
		if (!selected) return;
		const range = selected;
		if (kind === 'comment') {
			// A comment starts as its own mark; saving gives it text.
			composer = { range, text: '' };
			selected = null;
			await tick();
			document.getElementById('split-comment')?.focus();
			return;
		}
		busy = true;
		await onCreate({ ...range, colour: 'amber', note: null });
		busy = false;
		clearSelection();
	}

	async function saveComment() {
		if (!composer) return;
		const text = composer.text.trim();
		busy = true;
		const saved = await onCreate({
			...composer.range,
			colour: text ? 'comment' : 'amber',
			note: text || null
		});
		busy = false;
		composer = null;
		if (saved?.note) editing = { id: saved.id, text: saved.note };
		clearSelection();
	}

	async function saveEdit() {
		if (!editing) return;
		const text = editing.text.trim();
		if (text) await onChangeNote(editing.id, text);
		else await onDelete(editing.id);
		editing = null;
	}

	async function removeMark(id: string) {
		await onDelete(id);
		editing = null;
		composer = null;
	}

	let lastFocusMode = false;
	$effect(() => {
		const open = !!composer || !!editing;
		if (open === lastFocusMode) return;
		lastFocusMode = open;
		onFocusMode?.(open);
	});

	let highlightId = $state<string | null>(null);

	/** Clicking a dotted underline shows the comment, and only that. */
	function reveal(mark: StudyMark): void {
		void tick().then(() => {
			const card = document.querySelector<HTMLElement>(`[data-comment-id="${mark.id}"]`);
			if (!card) return;
			card.scrollIntoView({ behavior: 'smooth', block: 'center' });
			highlightId = mark.id;
			setTimeout(() => {
				if (highlightId === mark.id) highlightId = null;
			}, 1600);
		});
	}

	let flashId = $state<string | null>(null);

	/** The quote on a card takes you to the words it came from. */
	function scrollToPassage(mark: StudyMark): void {
		const target = document.querySelector<HTMLElement>(`.split-body [data-mark-id="${mark.id}"]`);
		if (!target) return;
		target.scrollIntoView({ behavior: 'smooth', block: 'center' });
		flashId = mark.id;
		setTimeout(() => {
			if (flashId === mark.id) flashId = null;
		}, 1400);
	}

	function open(mark: StudyMark) {
		editing = { id: mark.id, text: mark.note ?? '' };
		void tick().then(() => document.getElementById(`split-edit-${mark.id}`)?.focus());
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
		if (event.key !== 'Escape') return;
		if (composer) composer = null;
		else if (editing) editing = null;
		else if (selected) selected = null;
	}
</script>

<svelte:window onpointerup={capture} onkeydown={keydown} />

<section class="split-reader" aria-label="Article reader" data-intensity={intensity}>
	<header class="split-head">
		<p>
			<span class="eyebrow">{source.item.sectionKey} · {source.item.source}</span>
			<strong>{source.item.title}</strong>
		</p>
		<button class="quiet pop-out" aria-label="Open in full reader" title="Open in full reader" onclick={onPopOut}>
			<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14 4h6v6M20 4l-8 8M9 5H5v14h14v-4" /></svg>
		</button>
	</header>

	<div class="split-columns">
	<div class="split-body">
		{#each blocks as block, index (index)}
			{#if 'text' in block && block.kind === 'heading'}
				<h3 data-block-index={index}>{block.text}</h3>
			{:else if 'text' in block}
				<p data-block-index={index} class={block.kind === 'quote' ? 'quote' : ''}>
					{#each segmentBlock(block.text, marks.filter((m) => m.blockIndex === index)) as segment, i (i)}
						{#if segment.markId}
							<mark data-mark-id={segment.markId} data-colour={segment.colour} class:commented={!!marks.find((m) => m.id === segment.markId)?.note} class:flash={flashId === segment.markId}
								><button
									class="mark-text"
									aria-label={marks.find((m) => m.id === segment.markId)?.note ? 'Open comment' : 'Open highlight'}
									onclick={() => reveal(marks.find((m) => m.id === segment.markId)!)}
								>{segment.text}</button
								></mark
							>
						{:else}{segment.text}{/if}
					{/each}
				</p>
			{/if}
		{/each}

		<p class="split-hint">Select a sentence to highlight it, or to leave a comment.</p>
	</div>
	<aside class="split-comments" aria-label="Comments in this article">
		<p class="eyebrow">COMMENTS <span>{commented.length}</span></p>
		{#if composer}
		<form
			class="split-composer"
			onsubmit={(event) => { event.preventDefault(); void saveComment(); }}
		>
			<p class="eyebrow">COMMENT ON YOUR SELECTION</p>
			<blockquote>“{composer.range.quote}”</blockquote>
			<textarea id="split-comment" bind:value={composer.text} rows="1" aria-label="Comment" placeholder="What do you want to remember?" use:autogrow></textarea>
			<div class="composer-actions">
				<button type="submit" class="icon-action" aria-label="Save comment" title="Save comment" disabled={busy}><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m5 13 4 4L19 7" /></svg></button>
				<button type="button" class="icon-action" aria-label="Cancel" title="Cancel" onclick={() => (composer = null)}><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" /></svg></button>
			</div>
		</form>
	{/if}

		{#if editing}
		<form class="split-composer edit" onsubmit={(event) => { event.preventDefault(); void saveEdit(); }}>
			<textarea id={`split-edit-${editing.id}`} bind:value={editing.text} rows="1" aria-label="Edit comment" use:autogrow></textarea>
			<div class="composer-actions">
				<button type="submit" class="icon-action" aria-label="Save comment" title="Save comment"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m5 13 4 4L19 7" /></svg></button>
				<button type="button" class="icon-action" aria-label="Cancel editing" title="Cancel" onclick={() => (editing = null)}><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" /></svg></button>
			</div>
		</form>
	{/if}
		{#each commented as mark (mark.id)}
			<article class="split-comment" data-comment-id={mark.id} class:revealed={highlightId === mark.id} class:active-comment={editing?.id === mark.id}>
				<p class="split-comment-kind">Comment</p>
				<div class="split-comment-head">
					<button type="button" class="split-comment-quote" title="Show this passage in the article" onclick={() => scrollToPassage(mark)}>“{mark.quote}”</button>
					<div class="split-comment-actions">
						<button type="button" class="icon" aria-label="Edit comment on “{mark.quote.slice(0, 24)}”" title="Edit comment" onclick={() => open(mark)}>
							<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m15 5 4 4M4 20l5-1L20 8a2.8 2.8 0 0 0-4-4L5 15z" /></svg>
						</button>
						<button type="button" class="icon" aria-label="Delete highlight on “{mark.quote.slice(0, 24)}”" title="Delete this mark" onclick={() => void removeMark(mark.id)}>
							<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15" /></svg>
						</button>
					</div>
				</div>
				<p class="split-comment-note">{mark.note}</p>
			</article>
		{:else}
			<p class="split-comments-empty">Select a passage and choose Comment.</p>
		{/each}
	</aside>
	</div>

	{#if selected}
		<div class="split-bar" style:left="{barAt.x}px" style:top="{barAt.y}px" role="group" aria-label="Mark the selection">
			<button onpointerdown={(event) => event.preventDefault()} disabled={busy} onclick={() => void mark('highlight')}>Highlight</button>
			<button onpointerdown={(event) => event.preventDefault()} disabled={busy} onclick={() => void mark('comment')}>Comment</button>
		</div>
	{/if}

</section>

<style>
	.split-reader { display: flex; flex-direction: column; min-height: 0; height: 100%; container-type: inline-size; }
	/* One scroll for the whole tab: the article, then its comments beneath it. */
	.split-columns { flex: 1; min-height: 0; overflow-y: auto; scroll-behavior: smooth; }
	@media (prefers-reduced-motion: reduce) { .split-columns { scroll-behavior: auto; } }
	/* The article sits beside your writing in a narrow column, so its comments go
	   below it rather than nowhere: the tab is meant to be the reading itself. */
	.split-comments { min-width: 0; display: flex; flex-direction: column; gap: 10px; margin-top: 6px; padding: 4px 20px 44px; border-top: 1px solid var(--n-line); }
	@container (min-width: 470px) {
		.split-columns { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 218px); }
		.split-comments { margin-top: 0; padding: 18px 14px 40px; border-top: 0; border-left: 1px solid var(--n-line); }
	}
	.split-comments .eyebrow { margin: 20px 0 12px; }
	.split-comments .eyebrow span { margin-left: 5px; color: var(--n-muted); }
	.split-comment-kind { margin: 0 0 6px; color: var(--n-muted); font: 10px/1 system-ui, sans-serif; letter-spacing: 0.09em; text-transform: uppercase; }
	.split-comment { min-width: 0; padding: 11px 12px; border: 1px solid var(--n-line); border-radius: 10px; background: var(--n-note); transition: border-color 130ms ease, box-shadow 130ms ease; }
	.split-comment:hover { border-color: #cbb072; box-shadow: 0 1px 3px #211e190f; }
	.split-comment.revealed { border-color: #cbb072; box-shadow: 0 0 0 2px #cbb07255; }
	.split-comment.active-comment { border-color: var(--n-accent); }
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
	.split-comment-head { display: flex; align-items: flex-start; gap: 4px; }
	.split-comment-quote { flex: 1; min-width: 0; margin: 0; padding: 0 0 0 8px; border: 0; border-left: 2px solid #c5a85d; background: none; color: var(--n-muted); font: italic 11.5px/1.5 'Source Serif 4', Georgia, serif; text-align: left; text-wrap: pretty; overflow-wrap: anywhere; cursor: pointer; display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 3; line-clamp: 3; overflow: hidden; }
	.split-comment-quote:hover, .split-comment-quote:focus-visible { color: var(--n-fg); border-left-color: var(--n-accent); }
	.split-comment-note { margin: 8px 0 0; color: var(--n-fg); font: 11.5px/1.65 system-ui, sans-serif; text-wrap: pretty; white-space: pre-wrap; overflow-wrap: anywhere; }
	.split-comment-actions { display: flex; gap: 1px; margin: -4px -5px 0 0; }
	.split-composer { position: static; margin: 0 0 10px; border: 1px solid var(--n-line); border-radius: 10px; }
	.split-comment-actions button { display: grid; place-items: center; min-width: 24px; min-height: 24px; padding: 0; border: 0; border-radius: 5px; background: transparent; color: var(--n-muted); }
	.split-comment-actions button:hover { background: var(--n-soft); color: var(--n-fg); }
	.split-comment-actions svg { width: 12px; height: 12px; fill: none; stroke: currentColor; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; }
	.split-comment-actions button:hover { color: var(--n-fg); }
	.split-comments-empty { margin: 0; color: var(--n-muted); font: 11px/1.6 system-ui, sans-serif; }
	.split-head { display: flex; align-items: center; gap: 10px; padding: 10px 12px; border-bottom: 1px solid var(--n-line); }
	.split-head p { flex: 1; min-width: 0; margin: 0; display: grid; gap: 2px; }
	.split-head .eyebrow { margin: 0; }
	.split-head strong { font: 600 14px/1.3 'Source Serif 4', Georgia, serif; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
	.pop-out { display: grid; place-items: center; width: 30px; height: 30px; padding: 0; }
	.pop-out svg { width: 15px; height: 15px; fill: none; stroke: currentColor; stroke-width: 1.6; stroke-linecap: round; stroke-linejoin: round; }
	.split-body { padding: 18px 20px 30px; font: 16px/1.75 'Source Serif 4', Georgia, serif; }
	.split-body p { margin: 0 0 1.05em; }
	.split-body h3 { margin: 1.5em 0 0.55em; font-size: 1.1em; }
	.split-body .quote { border-left: 2px solid var(--n-accent); padding-left: 12px; font-style: italic; }
	.split-body mark { color: inherit; cursor: pointer; border-radius: 2px; box-decoration-break: clone; background: color-mix(in srgb, #f5e1a7 52%, transparent); }	.mark-text { padding: 0; border: 0; background: none; color: inherit; font: inherit; text-align: left; cursor: pointer; }
	.split-body mark[data-colour='sage'] { background: color-mix(in srgb, #cfe0bd 52%, transparent); }
	.split-body mark[data-colour='sky'] { background: color-mix(in srgb, #b8dcf2 52%, transparent); }
	.split-body mark[data-colour='rose'] { background: color-mix(in srgb, #f3bfc9 52%, transparent); }
	/* A comment is dots under the words; it never adds a second line. */
	.split-body mark[data-colour='comment'] {
		background-color: transparent;
		background-image: radial-gradient(circle, #b08a72 1.05px, transparent 1.2px);
		background-size: 5px 5px;
		background-position: 0 100%;
		background-repeat: repeat-x;
	}
	/* Commented marks keep their wash and gain dots; a comment is never invisible. */
	.split-body mark.commented {
		background-image: radial-gradient(circle, #8a6b4f 1.05px, transparent 1.2px);
		background-size: 5px 5px;
		background-position: 0 100%;
		background-repeat: repeat-x;
	}
	.split-reader[data-intensity='visible'] mark[data-colour='amber'] { background-color: #f2e0a4; }
	.split-hint { margin-top: 26px; color: var(--n-muted); font: 11px/1.6 system-ui, sans-serif; }
	.split-bar { position: fixed; z-index: 60; display: flex; gap: 4px; padding: 5px; border-radius: 9px; background: var(--n-fg); box-shadow: 0 8px 24px #211e1933; }
	.split-bar button { min-height: 30px; padding: 0 10px; border: 0; border-radius: 6px; background: transparent; color: #fbf8f1; font: 11px/1 system-ui, sans-serif; cursor: pointer; }
	.split-bar button:hover { background: #ffffff26; }
	.split-composer, .split-composer.edit { display: grid; gap: 8px; padding: 12px 13px; background: var(--n-note); }
	.split-composer .eyebrow { margin: 0; }
	.split-composer blockquote { margin: 0; padding-left: 10px; border-left: 2px solid #c5a85d; font: italic 12px/1.6 'Source Serif 4', Georgia, serif; color: var(--n-muted); }
	.split-composer textarea { width: 100%; box-sizing: border-box; padding: 8px; border: 1px solid var(--n-line); border-radius: 7px; background: var(--n-note); color: var(--n-fg); font: 13px/1.6 system-ui, sans-serif; resize: vertical; }
	.split-composer div { display: flex; gap: 6px; }
	.split-composer button { min-height: 32px; padding: 0 12px; border-radius: 7px; border: 1px solid var(--n-line); background: transparent; color: var(--n-fg); font: 11px system-ui, sans-serif; cursor: pointer; }
	@media (max-width: 900px) {
		.split-head { padding: 10px 14px; }
		.split-body { font-size: 17px; padding: 16px 16px 48px; }
	}
</style>
