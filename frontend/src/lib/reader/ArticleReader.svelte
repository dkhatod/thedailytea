<script lang="ts">
	/**
	 * The article reader (docs/reader-design.md §7).
	 *
	 * A distraction-free surface: the item's own text, one toolbar, and the
	 * margin marks. It is not a camera stop — closing it returns to the exact
	 * page the reader was on.
	 *
	 * Blocks are drawn here, not through the item renderers, because a mark
	 * anchors to a *stored block index* (ADR-0014): the element that carries
	 * `data-block-index` must be the block the offsets were measured against.
	 */
	import type { BodyBlock, EditionItem } from '../layout/types';
	import { segmentBlock, type Mark } from './marks';

	interface Props {
		item: EditionItem;
		marks: Mark[];
		textSize: number;
		onClose: () => void;
		onTextSize: (direction: -1 | 1) => void;
		onCreate: (mark: Omit<Mark, 'id'>) => void;
		onNote: (id: string, note: string) => void;
		onDelete: (id: string) => void;
	}

	let { item, marks, textSize, onClose, onTextSize, onCreate, onNote, onDelete }: Props = $props();

	/** The block kinds that carry text a reader can mark. */
	const textBlocks = $derived(
		(item.body ?? []).map((block, index) => ({ block, index })).filter(({ block }) => hasText(block))
	);

	let article = $state<HTMLElement | null>(null);
	let pending = $state<{ blockIndex: number; startOffset: number; endOffset: number; quote: string } | null>(null);
	let colour = $state<'amber' | 'sky' | 'rose' | 'sage'>('amber');
	let noteFor = $state<string | null>(null);
	let noteText = $state('');

	function hasText(block: BodyBlock): boolean {
		return block.kind === 'paragraph' || block.kind === 'heading' || block.kind === 'quote';
	}

	function marksFor(index: number): Mark[] {
		return marks.filter((mark) => mark.blockIndex === index);
	}

	// A selection is a document event, not a mouse event: listening for it keeps
	// keyboard selection working too, and avoids a handler on a static element.
	$effect(() => {
		if (!article) return;
		const onSelectionChange = () => readSelection();
		document.addEventListener('selectionchange', onSelectionChange);
		return () => document.removeEventListener('selectionchange', onSelectionChange);
	});

	/** Read a selection as a block index and two offsets inside that block. */
	function readSelection() {
		const selection = window.getSelection();
		pending = null;
		if (!selection || selection.isCollapsed || selection.rangeCount === 0) return;
		const range = selection.getRangeAt(0);
		const startBlock = elementOf(range.startContainer)?.closest('[data-block-index]');
		const endBlock = elementOf(range.endContainer)?.closest('[data-block-index]');
		if (!startBlock || startBlock !== endBlock) return;
		const blockIndex = Number(startBlock.getAttribute('data-block-index'));
		if (!Number.isInteger(blockIndex)) return;
		const before = document.createRange();
		before.selectNodeContents(startBlock);
		before.setEnd(range.startContainer, range.startOffset);
		const through = document.createRange();
		through.selectNodeContents(startBlock);
		through.setEnd(range.endContainer, range.endOffset);
		const startOffset = before.toString().length;
		const endOffset = through.toString().length;
		if (endOffset <= startOffset) return;
		pending = { blockIndex, startOffset, endOffset, quote: range.toString() };
	}

	function elementOf(node: Node): Element | null {
		return node.nodeType === Node.ELEMENT_NODE
			? (node as Element)
			: (node.parentElement as Element | null);
	}

	function saveMark() {
		if (!pending) return;
		onCreate({ ...pending, colour, note: null });
		pending = null;
		window.getSelection()?.removeAllRanges();
	}

	function openNote(mark: Mark) {
		noteFor = noteFor === mark.id ? null : mark.id;
		noteText = mark.note ?? '';
	}

	function saveNote(id: string) {
		onNote(id, noteText);
		noteFor = null;
	}

	const QUOTE_LABEL: Record<string, string> = {
		paragraph: 'p',
		heading: 'h4',
		quote: 'blockquote'
	};
</script>

<div class="reader-overlay fixed inset-0 z-50 overflow-auto bg-(--paper) text-(--ink)" data-overlay="article">
	<div class="sticky top-0 z-10 flex items-center gap-2 border-b border-(--rule) bg-(--paper) px-4 py-2">
		<button
			type="button"
			class="font-label text-[11px] tracking-[0.18em] uppercase hover:underline"
			onclick={onClose}
		>
			← Back to the paper
		</button>
		<span class="ml-auto flex items-center gap-1">
			<button type="button" class="tool" aria-label="Smaller text" onclick={() => onTextSize(-1)}>A−</button>
			<button type="button" class="tool" aria-label="Larger text" onclick={() => onTextSize(1)}>A+</button>
		</span>
	</div>

	<article
		class="mx-auto max-w-[42rem] px-5 py-8"
		style="font-size: {textSize}px;"
		bind:this={article}
	>
		<h1 class="font-headline text-[2rem] leading-[1.1] font-bold">{item.title ?? 'Untitled'}</h1>
		<p class="font-label mt-2 text-[11px] tracking-[0.14em] text-(--muted) uppercase">
			{item.source}{item.byline ? ` · ${item.byline}` : ''}
		</p>

		{#if pending}
			<div class="my-4 flex flex-wrap items-center gap-2 border-y border-(--rule) py-2">
				<span class="font-label text-[10px] tracking-[0.18em] uppercase">Mark “{pending.quote.slice(0, 40)}”</span>
				{#each ['amber', 'sky', 'rose', 'sage'] as swatch (swatch)}
					<button
						type="button"
						class="swatch"
						class:is-on={colour === swatch}
						aria-label={swatch}
						aria-pressed={colour === swatch}
						onclick={() => (colour = swatch as typeof colour)}
					></button>
				{/each}
				<button type="button" class="font-label text-[11px] underline" onclick={saveMark}>Keep it</button>
			</div>
		{/if}

		<div class="story-body mt-6 leading-[1.6]">
			{#each item.body ?? [] as block, index (index)}
				{#if block.kind === 'paragraph' || block.kind === 'heading' || block.kind === 'quote'}
					<svelte:element
						this={QUOTE_LABEL[block.kind]}
						class={block.kind === 'quote' ? 'my-4 border-l-2 border-(--rule-strong) pl-3 italic' : 'my-3'}
						data-block-index={index}
						style={block.kind === 'heading' ? 'font-weight: 700' : ''}
					>
						{#each segmentBlock(block.text, marksFor(index)) as segment (segment.markId ?? segment.text)}
							{#if segment.markId}
								<mark class="mark" data-colour={segment.colour}>{segment.text}</mark>
							{:else}
								{segment.text}
							{/if}
						{/each}
					</svelte:element>
				{:else if block.kind === 'list'}
					<ul class="my-3 list-disc pl-5">
						{#each block.items as entry (entry)}<li>{entry}</li>{/each}
					</ul>
				{:else if block.kind === 'code'}
					<pre class="my-3 overflow-auto bg-black/5 p-2 text-[0.85em]">{block.text}</pre>
				{/if}
			{/each}
		</div>

		{#if marks.length > 0}
			<section class="mt-10 border-t border-(--rule-strong) pt-3">
				<h2 class="font-label text-[10px] tracking-[0.2em] uppercase">Your marks</h2>
				<ul class="mt-2">
					{#each marks as mark (mark.id)}
						<li class="border-b border-(--rule) py-2">
							<p class="story-body text-[0.8em] italic">“{mark.quote}”</p>
							{#if mark.note && noteFor !== mark.id}
								<p class="mt-1 text-[0.8em]">{mark.note}</p>
							{/if}
							<div class="mt-1 flex gap-3 text-[0.7em]">
								<button type="button" class="underline" onclick={() => openNote(mark)}>
									{mark.note ? 'Edit note' : 'Add a note'}
								</button>
								<button type="button" class="underline" onclick={() => onDelete(mark.id)}>Remove</button>
							</div>
							{#if noteFor === mark.id}
								<textarea
									class="mt-1 w-full border border-(--rule) bg-transparent p-1 text-[0.8em]"
									rows="2"
									bind:value={noteText}
								></textarea>
								<button type="button" class="mt-1 text-[0.7em] underline" onclick={() => saveNote(mark.id)}>
									Save note
								</button>
							{/if}
						</li>
					{/each}
				</ul>
			</section>
		{/if}
	</article>
</div>

<style>
	.tool {
		font-family: var(--font-label, system-ui);
		padding: 0.15rem 0.5rem;
		font-size: 13px;
	}
	.swatch {
		width: 1rem;
		height: 1rem;
		border: 1px solid rgba(0, 0, 0, 0.3);
		border-radius: 2px;
	}
	.swatch.is-on {
		outline: 2px solid currentColor;
		outline-offset: 1px;
	}
	.swatch[aria-label='amber'] {
		background: #f5d98b;
	}
	.swatch[aria-label='sky'] {
		background: #b8dcf2;
	}
	.swatch[aria-label='rose'] {
		background: #f3bfc9;
	}
	.swatch[aria-label='sage'] {
		background: #cfe0bd;
	}
	.mark[data-colour='amber'] {
		background: #f5d98b;
	}
	.mark[data-colour='sky'] {
		background: #b8dcf2;
	}
	.mark[data-colour='rose'] {
		background: #f3bfc9;
	}
	.mark[data-colour='sage'] {
		background: #cfe0bd;
	}
	.mark {
		color: inherit;
	}
</style>
