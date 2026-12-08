/**
 * Fixtures for the curated parity rig, made at test time from the committed
 * width tables — never committed, because the corpus ones carry real content.
 *
 * The measurements here restate DK0370 interface items 3–5 (`width_px`,
 * `break_lines`) so a fixture can be built without the Python package. When the
 * composer's own flow can pour a corpus plan, this file should call it instead.
 */
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
export const REPO = path.resolve(HERE, '../../..');
export const FRONTEND = path.join(REPO, 'frontend');
export const METRICS = path.join(REPO, 'backend/app/curated/typeset/metrics');
export const CORPUS = path.join(REPO, 'harness-local/corpus/real');

export const FRAME = { width_px: 794, height_px: 1123 };
const MARGIN = 74;
const COL_W = 306;
const GUTTER = 34;
const LINE = 24;

const tables = new Map();

export function table(cut) {
	let found = tables.get(cut);
	if (!found) {
		found = JSON.parse(readFileSync(path.join(METRICS, `${cut}.json`), 'utf8'));
		tables.set(cut, found);
	}
	return found;
}

/**
 * One character's advance in the calling cut's em, through the same chain the
 * product reads (`backend/app/curated/typeset/table.py:56-80`): this table, its
 * `fallback`, then the `wide` convention, which is one em for any remaining
 * codepoint. Units from a fallback em are converted, never added raw.
 */
function advanceUnits(cutId, ch, seen = []) {
	if (seen.includes(cutId)) throw new Error(`fallback loop: ${[...seen, cutId].join(' -> ')}`);
	const current = table(cutId);
	const codepoint = ch.codePointAt(0);
	if (current.advances?.[String(codepoint)] !== undefined) return current.advances[String(codepoint)];
	for (const [first, last, units] of current.ranges ?? []) {
		if (codepoint >= first && codepoint <= last) return units;
	}
	if (current.fallback) {
		return advanceUnits(current.fallback, ch, [...seen, cutId]) * current.upem / table(current.fallback).upem;
	}
	if (cutId !== 'wide') {
		return advanceUnits('wide', ch, [...seen, cutId]) * current.upem / table('wide').upem;
	}
	return current.upem;
}

/** `sum(advances) * size_px / upem`, in font units (interface item 4). */
export function widthPx(text, cut, sizePx) {
	let units = 0;
	for (const ch of text) units += advanceUnits(cut, ch);
	return (units * sizePx) / table(cut).upem;
}

const PIECE = /[^\s–—-]*[–—-]+(?=\S)|[^\s–—-]+|[–—-]+/g;

/** How many leading characters fit, mirroring curated/typeset/lines.py::_longest_prefix. */
function longestPrefix(chars, cut, sizePx, roomPx) {
	let units = 0;
	for (let index = 0; index < chars.length; index++) {
		units += advanceUnits(cut, chars[index]);
		if ((units * sizePx) / table(cut).upem > roomPx) return index;
	}
	return chars.length;
}

/**
 * First fit at spaces, hyphens and dashes; an unbreakable word is cut at the
 * measure, as curated/typeset/lines.py:177-247 does for a real edition. The
 * rig must not refuse a word the product prints.
 */
export function breakLines(text, cut, sizePx, measurePx) {
	const lines = [];
	const space = widthPx(' ', cut, sizePx);
	const drawn = (value) => widthPx(value, cut, sizePx);
	const pieces = [];
	text.trim().split(/\s+/).filter(Boolean).forEach((word, wordIndex) => {
		(word.match(PIECE) ?? []).forEach((piece, index) => {
			pieces.push({ piece, spaced: index === 0 && wordIndex > 0 });
		});
	});
	let current = '';
	let width = 0;
	for (const { piece, spaced } of pieces) {
		const gap = current && spaced ? space : 0;
		const pieceWidth = drawn(piece);
		if (width + gap + pieceWidth <= measurePx) {
			current += (gap ? ' ' : '') + piece;
			width += gap + pieceWidth;
			continue;
		}
		if (pieceWidth <= measurePx) {
			if (current) lines.push(current);
			current = piece;
			width = pieceWidth;
			continue;
		}
		let remaining = [...piece];
		while (remaining.length) {
			const gap = current && spaced ? space : 0;
			const taken = longestPrefix(remaining, cut, sizePx, measurePx - width - gap);
			if (taken === 0 && current) {
				lines.push(current);
				current = '';
				width = 0;
				continue;
			}
			if (taken === 0) throw new Error(`glyph wider than the measure: ${remaining[0]}`);
			const part = remaining.slice(0, taken).join('');
			current += (gap ? ' ' : '') + part;
			width += gap + drawn(part);
			remaining = remaining.slice(taken);
			lines.push(current);
			current = '';
			width = 0;
		}
	}
	if (current) lines.push(current);
	return lines;
}

/** The cut a table is wrongly measured from: its neighbour (a real wrong cut). */
const WRONG_CUT = {
	'fraunces-600-opsz44': 'fraunces-600-opsz96',
	'fraunces-600-opsz96': 'fraunces-600-opsz44',
	'fraunces-400-opsz44': 'fraunces-600-opsz44',
	'newsreader-400-opsz16': 'newsreader-400i-opsz16',
	'newsreader-400i-opsz16': 'newsreader-400-opsz16',
	'newsreader-600-opsz16': 'newsreader-400-opsz16'
};

/**
 * The negative control: the same plan, its text drawn exactly as written, but
 * each line's stored width taken from the neighbouring cut's table. A rig that
 * cannot fail must not pass this.
 */
export function controlFixture(plan) {
	const copy = structuredClone(plan);
	let changed = 0;
	for (const page of copy.pages) {
		for (const primitive of page.primitives) {
			if (primitive.type !== 'text' || !primitive.cut) continue;
			const wrong = WRONG_CUT[primitive.cut];
			if (!wrong) continue;
			for (const line of primitive.lines) {
				const width = widthPx(line.text, wrong, primitive.size_px);
				if (Math.abs(width - line.width_px) >= 1) changed += 1;
				line.width_px = Math.ceil(width);
			}
		}
	}
	return { plan: copy, changed };
}

/** The 200 longest paragraphs the capture rules would keep, poured into a page plan. */
export function corpusFixture(limit = 200) {
	const cut = 'newsreader-400-opsz16';
	const size = 15;
	const files = readdirSync(CORPUS).filter((name) => name.endsWith('.json'));
	const paragraphs = [];
	const exclusions = { ufffd_paragraphs: 0, ufffd_chars: 0 };
	for (const name of files) {
		const edition = JSON.parse(readFileSync(path.join(CORPUS, name), 'utf8'));
		for (const item of edition.items ?? []) {
			for (const block of item.payload?.body ?? []) {
				if (block.kind !== 'paragraph' || typeof block.text !== 'string') continue;
				const text = block.text.replace(/\s+/g, ' ').trim();
				// DK0462 refuses a file served at an article link before decode. A stored
				// item from before that fix still carries its decoded PDF as paragraphs:
				// exclude that copy, and say how much, rather than inventing an advance
				// for U+FFFD. Other glyphs and long words are the product's to measure.
				const bad = text ? [...text].filter((ch) => ch === '\uFFFD').length : 0;
				if (bad) {
					exclusions.ufffd_paragraphs += 1;
					exclusions.ufffd_chars += bad;
				} else if (text) paragraphs.push(text);
			}
		}
	}
	paragraphs.sort((a, b) => b.length - a.length);
	const chosen = paragraphs.slice(0, limit);

	const columns = [MARGIN, MARGIN + COL_W + GUTTER];
	const top = MARGIN;
	const foot = FRAME.height_px - MARGIN - LINE;

	const pages = [];
	let primitives = [];
	let column = 0;
	let y = top;
	const flush = () => {
		pages.push({
			n: pages.length + 1,
			role: 'body',
			stock: false,
			slack_px: foot - top,
			primitives,
			fit: []
		});
		primitives = [];
	};
	for (const [index, paragraph] of chosen.entries()) {
		const lines = breakLines(paragraph, cut, size, COL_W);
		const height = lines.length * LINE;
		if (y + height > foot) {
			if (column + 1 < columns.length) {
				column += 1;
				y = top;
			} else {
				flush();
				column = 0;
				y = top;
			}
		}
		primitives.push({
			type: 'text',
			x_px: columns[column],
			y_px: y,
			w_px: COL_W,
			h_px: height,
			role: 'body',
			cut,
			size_px: size,
			line_px: LINE,
			lines: lines.map((line) => ({ text: line, width_px: Math.ceil(widthPx(line, cut, size)) })),
			item_id: `corpus-${index}`,
			block_index: index
		});
		y += height + LINE / 2;
	}
	if (primitives.length) flush();

	return {
		plan: {
			schema_version: '1',
			edition_id: 'parity-corpus',
			frame_id: 'a4',
			provenance: {
				engine: 'parity rig corpus fixture',
				engine_version: '1c',
				style_name: 'magazine',
				style_version: '1',
				contract_versions: { page_plan: '1' }
			},
			palette: {
				stock: '#ffffff',
				accent: '#000000',
				paper: '#ffffff',
				ink: '#000000',
				chalk: '#000000',
				soft: '#b9b3a5'
			},
			pages
		},
		paragraphs: chosen.length,
		available: paragraphs.length,
		exclusions
	};
}

export function writeJson(outPath, value) {
	writeFileSync(outPath, `${JSON.stringify(value, null, '\t')}\n`);
}
