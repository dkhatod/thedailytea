/**
 * A rough height for a sheet, from its text, used to place pages in two
 * columns before the browser has measured anything (server render, no
 * JavaScript). The page then re-places itself from real heights.
 *
 * It only has to be close: the choice it informs is which of two columns is
 * shorter, so a 15% error rarely changes the answer.
 */
import { PAGE_COLUMNS, storySpans, type PlacedSection } from './plan';
import type { EditionItem } from './types';

const LINE = 23; // 15px type at 1.55 leading
const CHARS_PER_LINE = 42; // one column, about 320px

/** Characters and blocks of text a story prints (images are costed separately). */
function textOf(item: EditionItem): { chars: number; blocks: number } {
	if (!item.body) {
		const summary = item.summary ?? '';
		return { chars: summary.length, blocks: summary ? 1 : 0 };
	}
	let chars = 0;
	for (const block of item.body) {
		if (block.kind === 'list') chars += block.items.join('').length + block.items.length * 8;
		else if (block.kind !== 'image') chars += block.text.length;
	}
	return { chars, blocks: item.body.length };
}

function bodyHeight(item: EditionItem, columns: number): number {
	const { chars, blocks } = textOf(item);
	if (chars === 0) return 0;
	return Math.ceil(chars / CHARS_PER_LINE / columns) * LINE + blocks * 10;
}

function storyHeight(item: EditionItem, span: number): number {
	const wide = span >= 2;
	const titleLines = Math.ceil((item.title ?? '').length / (wide ? 32 : 20));
	const headline = titleLines * (wide ? 33 : 29);
	const image = item.image ? (wide ? 280 : 215) + (item.image.caption ? 30 : 0) : 0;
	const body = item.type === 'photo' ? 40 : bodyHeight(item, wide ? PAGE_COLUMNS : 1);
	return 24 + headline + image + body + 18;
}

function leadHeight(item: EditionItem): number {
	const banner = Math.ceil((item.title ?? '').length / 22) * 44 + 40;
	const deck = item.summary && item.body ? 80 : 0;
	const image = item.image ? 330 : 0;
	const quote = item.pullQuote ? 100 : 0;
	return banner + deck + image + quote + bodyHeight(item, PAGE_COLUMNS) + 20;
}

/** Rows of stories: a row is as tall as its tallest story. */
function gridHeight(items: EditionItem[], notices: number): number {
	const spans = storySpans(items.length + notices);
	const heights = [...items.map((item, i) => storyHeight(item, spans[i] ?? 1)), ...Array(notices).fill(210)];
	let total = 0;
	let rowTall = 0;
	let used = 0;
	heights.forEach((height, index) => {
		rowTall = Math.max(rowTall, height);
		used += spans[index] ?? 1;
		if (used >= PAGE_COLUMNS) {
			total += rowTall + 24;
			rowTall = 0;
			used = 0;
		}
	});
	return total + rowTall;
}

/** The height of a sheet carrying `section` (null: the quiet page or the back page). */
export function estimateSheetHeight(section: PlacedSection | null, first: boolean): number {
	const chrome = (first ? 250 : 130) + 72;
	if (!section) return 700;
	if (section.style === 'lead' && section.items.length > 0) {
		const [lead, ...rest] = section.items;
		return chrome + leadHeight(lead) + (rest.length > 0 ? 40 + gridHeight(rest, 0) : 0);
	}
	return chrome + gridHeight(section.items, section.notices.length) + 20;
}
