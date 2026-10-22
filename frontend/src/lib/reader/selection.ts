/**
 * Reading a window selection as a mark (ADR-0014, docs/reader-rebuild-design.md
 * (Stories and annotations)).
 *
 * A mark anchors to a *stored block index* and two offsets inside that block,
 * so the offsets are measured against the block element, never against the
 * range's own text. Null means "nothing markable was selected."
 */

/** What a markable selection reads as, plus where to place the popover. */
export interface BlockSelection {
	blockIndex: number;
	startOffset: number;
	endOffset: number;
	quote: string;
	/** Popover x, clamped so the popover never leaves the window. */
	x: number;
	/** Popover y, kept below the top of the window. */
	y: number;
}

function elementOf(node: Node): Element | null {
	return node.nodeType === Node.ELEMENT_NODE
		? (node as Element)
		: (node.parentElement as Element | null);
}

/**
 * The current window selection, read as a block index and offsets inside that
 * block. Null when the selection is collapsed, spans two blocks, or does not
 * sit in `article`.
 */
export function readBlockSelection(article: HTMLElement, innerWidth: number): BlockSelection | null {
	const selection = window.getSelection();
	if (!selection || selection.isCollapsed || selection.rangeCount === 0) return null;
	const range = selection.getRangeAt(0);
	const startBlock = elementOf(range.startContainer)?.closest('[data-block-index]');
	const endBlock = elementOf(range.endContainer)?.closest('[data-block-index]');
	if (!startBlock || !endBlock || startBlock !== endBlock) return null;
	if (!article.contains(startBlock)) return null;
	const blockIndex = Number(startBlock.getAttribute('data-block-index'));
	if (!Number.isInteger(blockIndex)) return null;
	const before = document.createRange();
	before.selectNodeContents(startBlock);
	before.setEnd(range.startContainer, range.startOffset);
	const through = document.createRange();
	through.selectNodeContents(startBlock);
	through.setEnd(range.endContainer, range.endOffset);
	const startOffset = before.toString().length;
	const endOffset = through.toString().length;
	if (endOffset <= startOffset) return null;
	const rect = range.getBoundingClientRect();
	return {
		blockIndex,
		startOffset,
		endOffset,
		quote: range.toString(),
		x: Math.min(innerWidth - 110, Math.max(110, rect.left + rect.width / 2)),
		y: Math.max(70, rect.top - 12)
	};
}

/** Select every character of a block, for the keyboard path (h and n). */
export function selectBlockContents(element: Element): void {
	const range = document.createRange();
	range.selectNodeContents(element);
	const selection = window.getSelection();
	selection?.removeAllRanges();
	selection?.addRange(range);
}
