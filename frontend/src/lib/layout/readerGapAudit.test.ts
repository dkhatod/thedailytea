import { describe, expect, it } from 'vitest';
import { mkdtempSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { spawnSync } from 'node:child_process';
import { assessPage } from '../../../scripts/reader-gap-core.mjs';

const page = {
  page: 4, plannedColumns: 2, drawnColumns: 2,
  columnLines: [35, 3], continuedOnNextPage: true, overflowPx: 0,
  // The placements and the text this page drew, as the browser measured them: a page whose
  // placements were not observed is `incomplete`, not a pass.
  regions: [{ item: 'item-00:1', allocated_px: 135, ink_px: 130 }],
  entries: [{ text: 'a headline', tag: 'h3', cls: 'story-headline', ancestors: [], rects: [[0, 0, 200, 20]] }]
};

describe('reader gap evidence', () => {
  it('names a likely gap when a two-column continuation stops after three right-column lines', () => {
    const result = assessPage(page);
    expect(result.mechanical).toBe('pass');
    expect(result.evidence).toMatchObject({ planned_columns: 2, drawn_columns: 2, column_lines: [35, 3], continued_on_next_page: true });
    expect(result.editorial).toEqual(expect.arrayContaining([
      expect.objectContaining({ code: 'column.possible-avoidable-gap', page: 4 })
    ]));
  });

  it('does not condemn an exhausted short final page', () => {
    expect(assessPage({ ...page, continuedOnNextPage: false }).editorial).toEqual([]);
  });

  it('does not flag a filled right column', () => {
    expect(assessPage({ ...page, columnLines: [35, 23] }).editorial).toEqual([]);
  });

  it('fails a genuine overflow and a grid mismatch independently', () => {
    const result = assessPage({ ...page, drawnColumns: 1, overflowPx: 12 });
    expect(result.mechanical).toBe('fail');
    expect(result.failures.map((f) => f.code)).toEqual(['reader.grid-columns', 'reader.overflow']);
  });

  it('does not turn missing browser measurements into a pass', () => {
    expect(assessPage({ ...page, overflowPx: null }).mechanical).toBe('incomplete');
  });
});

describe('reader report provenance', () => {
  it('refuses a different plan even when material and page count match', () => {
    const dir = mkdtempSync(join(tmpdir(), 'reader-provenance-'));
    try {
      const input = join(dir, 'old.json');
      const reference = join(dir, 'current.json');
      const plan = { material_sha256: 'same-material', pages: [{ number: 1, value: 1 }] };
      writeFileSync(input, JSON.stringify(plan));
      writeFileSync(reference, JSON.stringify({ ...plan, pages: [{ number: 1, value: 2 }] }));
      const result = spawnSync(process.execPath, ['scripts/reader-gap-check.mjs', input, 'a4', 'estimate', 'http://127.0.0.1:1', '--reference', reference], { encoding: 'utf8' });
      expect(result.status).toBe(2);
      const report = JSON.parse(result.stdout);
      expect(report.overall).toBe('stale');
      expect(report.pages).toEqual([]);
      expect(report.provenance.plan).toBe('mismatch');
    } finally { rmSync(dir, { recursive: true, force: true }); }
  });

  it('does not claim current defects when only the plan, not the renderer, is bound', () => {
    const dir = mkdtempSync(join(tmpdir(), 'reader-provenance-'));
    try {
      const input = join(dir, 'plan.json');
      writeFileSync(input, JSON.stringify({ material_sha256: 'same-material', pages: [{ number: 1 }] }));
      const result = spawnSync(process.execPath, ['scripts/reader-gap-check.mjs', input, 'a4', 'estimate', 'http://127.0.0.1:1', '--reference', input], { encoding: 'utf8' });
      expect(result.status).toBe(2);
      const report = JSON.parse(result.stdout);
      expect(report.overall).toBe('incomplete');
      expect(report.provenance.plan).toBe('match');
      expect(report.provenance.renderer).toBe('unverified');
      expect(report.pages).toEqual([]);
    } finally { rmSync(dir, { recursive: true, force: true }); }
  });
});
