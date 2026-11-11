/**
 * TASK-DK0321: a paragraph a page break continues prints once per page, and the
 * plan is the only author of where it is cut.
 *
 * The defect these falsifiers answer: the plan stated the split in the row's
 * `part` and the adapter ignored it, so every page drew the whole paragraph and
 * the reader met it twice. The classes named before the fix were order and
 * continuity (11), broken association (10), plan not output (3), an unbound claim
 * (2), a boundary off-by-one (6) and — the failure that would be worse than the
 * bug — silent omission (9), fixing the duplicate by dropping the tail.
 *
 * The oracle is the plan's own whole text on the row. This file never reads the
 * adapter's output as its own expectation.
 */
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { editionFromPlan, pageLabel, type Plan } from './fromPlan';
import type { BodyBlock } from './types';

const first = 'A heron waits beside the quiet harbour.';
const second = 'The ferry returns before the evening rain.';
const paragraph = `${first} ${second}`;

const GRID = (columns: number, measure: number, characters: number) => ({
  columns,
  column_w: measure / columns,
  gutter: columns > 1 ? 24 : 0,
  measure_w: measure,
  characters
});

/** Two pages printing one block: the whole text on both, a piece named on each. */
function splitPlan(
  text: string,
  split: number,
  here: number,
  there: number,
  offset?: number
): Plan {
  const part = (index: number, lines: number) => ({
    index,
    of: 2,
    split_after_lines: split,
    ...(offset === undefined ? {} : { split_offset_utf16: offset }),
    lines
  });
  return {
    geometry: {
      page_w: 794,
      page_h: 1123,
      content_w: 658,
      content_h: 881,
      line_px: 27,
      font_px: 18
    },
    pages: [1, 2].map((number) => ({
      number,
      role: number === 1 ? 'reading' : 'continuation',
      item: 'story',
      grid: GRID(number === 1 ? 1 : 2, number === 1 ? 465 : 658, number === 1 ? 62 : 42),
      regions: [
        {
          role: number === 1 ? 'continuation' : 'continuation',
          continued: number > 1,
          blocks: {
            body: [
              {
                kind: 'paragraph',
                block: 0,
                text,
                part: part(number, number === 1 ? here : there)
              }
            ]
          }
        }
      ]
    }))
  };
}

describe('a continued block draws its own piece', () => {
  it('cuts at the plan line and states the plan numbers on the block', () => {
    const { edition } = editionFromPlan(splitPlan(paragraph, 1, 1, 1));
    const [head, tail] = edition.items.map((item) => item.body?.[0]);
    expect(head).toMatchObject({
      kind: 'paragraph',
      text: first,
      part: { index: 1, of: 2, splitAfterLines: 1, lines: 1 }
    });
    expect(tail).toMatchObject({
      kind: 'paragraph',
      text: second,
      part: { index: 2, of: 2, splitAfterLines: 1, lines: 1 }
    });
  });

  it('spends the plan lines, not an estimate, on a continued row', () => {
    // 2 + 4 lines stated: the first page's item takes 2 rows even though its text
    // at 62 characters a line would estimate more.
    const { edition } = editionFromPlan(splitPlan(paragraph, 2, 2, 4));
    expect(edition.items[0].placement?.lines).toBe(2);
    expect(edition.items[1].placement?.lines).toBe(4);
  });

  it('names the page’s piece in its story from the plan’s pages', () => {
    const { edition } = editionFromPlan(splitPlan(paragraph, 1, 1, 1));
    expect(edition.items[0].placement).toMatchObject({ page: pageLabel(0), part: 1, parts: 2 });
    expect(edition.items[1].placement).toMatchObject({ page: pageLabel(1), part: 2, parts: 2 });
  });

  it('loses no word at any cut the plan states', () => {
    const text = Array.from({ length: 40 }, (_, index) => `word${index}`).join(' ');
    for (let split = 1; split < 10; split += 1) {
      for (let there = 1; there < 10; there += 1) {
        const { edition } = editionFromPlan(splitPlan(text, split, split, there));
        const pieces = edition.items.map((item) => item.body?.[0]);
        const drawn = pieces.map((block) => (block?.kind === 'paragraph' ? block.text : ''));
        // Falsifier 4: the two halves join back into the whole, with the space the
        // cut stood for — no word invented, none dropped, none printed twice.
        expect(drawn.join(' '), `split ${split} + ${there}`).toBe(text);
        expect(drawn.every((piece) => piece.length > 0)).toBe(true);
      }
    }
  });

  it('draws a block whole when the plan states no piece for it', () => {
    const plan = splitPlan(paragraph, 1, 1, 1);
    const body = plan.pages[0].regions![0].blocks!.body!;
    body[0] = { kind: 'paragraph', block: 0, text: paragraph };
    const { edition } = editionFromPlan(plan);
    expect(edition.items[0].body?.[0]).toEqual({ kind: 'paragraph', text: paragraph });
  });
});

/* ---- the real plans, when this checkout has them ------------------------- */

const ROOT = path.resolve(process.cwd(), '..');

function localPlan(snapshot: string, shape: string): Plan | null {
  const file = path.join(ROOT, 'harness-local', 'slice', 'out', snapshot, `plan-${shape}.json`);
  return existsSync(file) ? (JSON.parse(readFileSync(file, 'utf8')) as Plan) : null;
}

interface Piece {
  page: number;
  index: number;
  lines: number;
  split: number;
  /** The cut the row states, in UTF-16 units, or null when it states a line count only. */
  offset: number | null;
  whole: string;
}

/** Every row the plan printed as a piece of a block, by story and block. */
function piecesOf(plan: Plan): Map<string, Piece[]> {
  const found = new Map<string, Piece[]>();
  for (const page of plan.pages) {
    for (const region of page.regions ?? []) {
      for (const row of region.blocks?.body ?? []) {
        if (!row.part || typeof row.block !== 'number') continue;
        const key = `${page.item}#${row.block}`;
        found.set(key, [
          ...(found.get(key) ?? []),
          {
            page: page.number,
            index: Number(row.part.index),
            lines: Number(row.part.lines),
            split: Number(row.part.split_after_lines),
            offset: row.part.split_offset_utf16 === undefined || row.part.split_offset_utf16 === null
              ? null
              : Number(row.part.split_offset_utf16),
            whole: row.text ?? ''
          }
        ]);
      }
    }
  }
  return found;
}

/**
 * The text each piece drew, keyed as the plan keys its pieces.
 *
 * A page's pieces are paired with the page's part rows in order: the plan prints
 * them in the order it placed them, and the adapter draws a page's rows in that
 * order. A page holding the tail of one block and the head of another (page 4 of
 * `long-read` A4) is exactly the case a key of "first paragraph" would get wrong.
 */
function drawnPieces(plan: Plan, edition: ReturnType<typeof editionFromPlan>['edition']): Map<string, string> {
  const drawn = new Map<string, string>();
  plan.pages.forEach((page, index) => {
    const item = edition.items.find((entry) => entry.placement?.page === pageLabel(index));
    const rows = (page.regions ?? [])
      .flatMap((region) => region.blocks?.body ?? [])
      .filter((row) => row.part && typeof row.block === 'number');
    const blocks = (item?.body ?? []).filter(
      (block): block is Extract<BodyBlock, { kind: 'paragraph' }> =>
        block.kind === 'paragraph' && block.part !== undefined
    );
    expect(blocks.length, `${page.item} page ${page.number}: pieces drawn`).toBe(rows.length);
    rows.forEach((row, at) => {
      const block = blocks[at];
      expect(block?.part?.index, `page ${page.number}: piece order`).toBe(Number(row.part!.index));
      drawn.set(
        `${page.item}#${row.block}#${row.part!.index}`,
        block?.kind === 'paragraph' ? block.text : ''
      );
    });
  });
  return drawn;
}

describe('every continued block of a plan', () => {
  for (const [snapshot, shape] of [
    ['long-read', 'a4'],
    ['long-read', 'phone'],
    ['image-heavy', 'a4'],
    ['image-heavy', 'phone']
  ] as const) {
    it(`${snapshot} ${shape}: the lines add up, no page draws them all, no word is lost`, () => {
      const plan = localPlan(snapshot, shape);
      if (!plan) {
        expect(true).toBe(true); // no material in this checkout
        return;
      }
      const blocks = piecesOf(plan);
      expect(blocks.size, `${snapshot} ${shape}: the plan continues something`).toBeGreaterThan(0);
      const { edition } = editionFromPlan(plan);
      const drawn = drawnPieces(plan, edition);
      for (const [key, halfSet] of blocks) {
        const halves = [...halfSet].sort((a, b) => a.index - b.index);
        const total =
          halves[0].split + halves.filter((piece) => piece.index > 1).reduce((sum, piece) => sum + piece.lines, 0);
        const where = `${snapshot} ${shape} ${key}`;
        // Falsifier 1: the lines across the block's pages are the block's whole line
        // count, every page holds some, and no page holds all of them.
        expect(halves.reduce((sum, piece) => sum + piece.lines, 0), `${where}: lines`).toBe(total);
        expect(halves.length, `${where}: pages`).toBeGreaterThan(1);
        expect(halves.every((piece) => piece.lines > 0), `${where}: a page holds nothing`).toBe(true);
        expect(halves.some((piece) => piece.lines >= total), `${where}: a page draws all`).toBe(false);
        // Both rows state the source text: the oracle for the join, not the adapter.
        expect(new Set(halves.map((piece) => piece.whole)).size, `${where}: one source text`).toBe(1);
        const whole = halves[0].whole;
        const texts = halves.map((piece) => drawn.get(`${key}#${piece.index}`) ?? '');
        // Where the plan states the cut in characters, that is the cut the adapter used:
        // the head is exactly the text before it and the tail exactly the text after it.
        for (const piece of halves) {
          const offset = piece.offset;
          if (offset === null) continue;
          const head = drawn.get(`${key}#1`) ?? '';
          const tail = drawn.get(`${key}#2`) ?? '';
          expect(head, `${where}: head at the stated offset`).toBe(whole.slice(0, offset).trim());
          expect(tail, `${where}: tail at the stated offset`).toBe(whole.slice(offset).trim());
        }
        // Falsifier 4: no word printed twice, none dropped.
        expect(texts.every((text) => text.length > 0), `${where}: a piece drew nothing`).toBe(true);
        expect(whole.startsWith(texts[0]), `${where}: the first piece opens the block`).toBe(true);
        expect(texts.join(' '), `${where}: the halves join into the source`).toBe(whole);
      }
    });
  }
});

/**
 * The cut the plan states, used exactly. `split_offset_utf16` is what ADR-0082
 * alternative C publishes: an index into the block's text in UTF-16 units, which
 * is what a browser string indexes with, so the drawing cuts where the plan cut
 * and stops inferring a proportion from a line count.
 */
describe('a cut the plan places exactly', () => {
  const text = 'Events like this exist mostly because marketing departments need one. The rest of the paragraph runs on.';
  const at = text.indexOf('The rest');

  it('cuts at the stated offset, and the pieces join byte for byte', () => {
    const { edition } = editionFromPlan(splitPlan(text, 1, 1, 1, at));
    const [head, tail] = edition.items.map((item) => item.body?.[0]);
    expect(head?.kind === 'paragraph' ? head.text : '').toBe(text.slice(0, at).trim());
    expect(tail?.kind === 'paragraph' ? tail.text : '').toBe(text.slice(at).trim());
    expect(head?.kind === 'paragraph' ? head.part?.splitOffsetUtf16 : null).toBe(at);
    // The space the cut stood for is the only character either piece drops.
    expect(`${head?.kind === 'paragraph' ? head.text : ''} ${tail?.kind === 'paragraph' ? tail.text : ''}`).toBe(text);
  });

  it('counts the offset in UTF-16 units, not code points', () => {
    // An emoji is two UTF-16 units and one code point: a renderer indexing its string
    // meets the cut in UTF-16, so the plan states it there.
    const withEmoji = 'Happy 🎉 days arrive before the rain does. Then the evening falls.';
    const cut = withEmoji.indexOf('Then the');
    // The emoji is two UTF-16 units, so an offset counted in code points would fall
    // one unit short of the word it names.
    expect(withEmoji.slice(0, cut).length).toBe('Happy 🎉 days arrive before the rain does. '.length);
    expect([...withEmoji.slice(0, cut)].length).toBe(cut - 1);
    const { edition } = editionFromPlan(splitPlan(withEmoji, 1, 1, 1, cut));
    const [head, tail] = edition.items.map((item) => item.body?.[0]);
    const headText = head?.kind === 'paragraph' ? head.text : '';
    const tailText = tail?.kind === 'paragraph' ? tail.text : '';
    expect(headText).toBe(withEmoji.slice(0, cut).trim());
    expect(tailText).toBe(withEmoji.slice(cut).trim());
    expect(`${headText} ${tailText}`).toBe(withEmoji);
  });

  it('will not cut inside one written character, and loses no bytes doing it', () => {
    // The case an offset cannot express: the plan's cut falls between `e` and its
    // combining acute (U+0301). The drawing moves back to the start of the letter, so
    // the accent keeps its base and the pieces are exact slices of the source. The
    // space between the pieces is the one the cut replaced — no character is lost,
    // and nothing is rounded to make the join look tidy.
    const combining = 'A cafe\u0301 opens beside the harbour while the ferries wait.';
    const inside = combining.indexOf('\u0301');
    const { edition } = editionFromPlan(splitPlan(combining, 1, 1, 1, inside));
    const [head, tail] = edition.items.map((item) => item.body?.[0]);
    const headText = head?.kind === 'paragraph' ? head.text : '';
    const tailText = tail?.kind === 'paragraph' ? tail.text : '';
    expect(headText).toBe(combining.slice(0, inside - 1).trim());
    expect(tailText).toBe(combining.slice(inside - 1).trim());
    expect(headText.startsWith('A caf')).toBe(true);
    expect(tailText.startsWith('e\u0301')).toBe(true);
    expect(combining.length - headText.length - tailText.length).toBeLessThanOrEqual(1);
  });

  it('will not cut between the halves of a surrogate pair', () => {
    const pair = 'Rain 🎉 falls on the harbour and the ferries keep their times.';
    const mid = pair.indexOf('🎉') + 1; // between the two UTF-16 units of the emoji
    const { edition } = editionFromPlan(splitPlan(pair, 1, 1, 1, mid));
    const [head, tail] = edition.items.map((item) => item.body?.[0]);
    const headText = head?.kind === 'paragraph' ? head.text : '';
    const tailText = tail?.kind === 'paragraph' ? tail.text : '';
    expect(headText).toBe(pair.slice(0, mid - 1).trim());
    expect(tailText).toBe(pair.slice(mid - 1).trim());
    expect(`${headText} ${tailText}`).toBe(pair);
  });

  it('joins byte for byte at every word boundary the plan could state', () => {
    const many = Array.from({ length: 30 }, (_, index) => `word${index}`).join(' ');
    const bounds = [...many.matchAll(/word\d+/g)].map((match) => match.index ?? 0).slice(1);
    for (const offset of bounds) {
      const { edition } = editionFromPlan(splitPlan(many, 1, 1, 1, offset));
      const [head, tail] = edition.items.map((item) => item.body?.[0]);
      const headText = head?.kind === 'paragraph' ? head.text : '';
      const tailText = tail?.kind === 'paragraph' ? tail.text : '';
      expect(headText, `offset ${offset}`).toBe(many.slice(0, offset).trim());
      expect(tailText, `offset ${offset}`).toBe(many.slice(offset).trim());
      expect(`${headText} ${tailText}`, `offset ${offset}`).toBe(many);
    }
  });
});
