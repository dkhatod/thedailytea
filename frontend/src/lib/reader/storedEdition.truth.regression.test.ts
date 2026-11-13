import { readFileSync } from 'node:fs';
import path from 'node:path';
import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import type { EditionDetailDto } from '../api/editions';
import { toEdition } from '../layout/adapt';
import { placedPages } from '../layout/page';
import PlacedSheet from './PlacedSheet.svelte';

/**
 * A stored-edition boundary test using the real backend-generated DTO fixture. This renders the
 * product component, but it is server markup, not evidence of fit or a live archive reopen.
 */
const source = JSON.parse(
  readFileSync(path.join(process.cwd(), 'src/lib/layout/fixtures/edition-shared-page.json'), 'utf8')
) as EditionDetailDto;

function paint(dto: EditionDetailDto, label: string): string {
  const edition = toEdition(dto);
  const page = placedPages(edition).find((candidate) => candidate.key === label);
  expect(page, `${label} is present in the stored edition`).toBeDefined();
  return render(PlacedSheet, {
    props: { page: page!, edition, width: 794, height: 1123, x: 0, y: 0 }
  }).body;
}

describe('stored continuations stay honest', () => {
  it('prints the continuation and does not invent an Untitled headline', () => {
    const html = paint(source, 'A2');
    expect(html).toContain('beta 0');
    expect(html).not.toMatch(/>\s*Untitled\s*</i);
    expect(html).not.toContain('alpha 00 marker');
  });

  it('does not promote an empty continuation title into an invented headline', () => {
    const copy = structuredClone(source);
    const continued = copy.items.find((item) => item.page === 'A2' && item.part === 2);
    expect(continued, 'the fixture includes the continuation').toBeDefined();
    continued!.title = '';
    const html = paint(copy, 'A2');
    expect(html).toContain('beta 0');
    expect(html).not.toMatch(/>\s*Untitled\s*</i);
  });
});
