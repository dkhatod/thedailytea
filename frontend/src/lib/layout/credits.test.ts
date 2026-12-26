import { describe, expect, it } from 'vitest';
import {
  creditsFromFrozenSources,
  safeCreditUrl,
} from './credits';
import { toEdition } from './adapt';
import type { components } from '../api/generated/client';
import { readCreditConfig } from '../server/creditConfig';

type EditionDetailResponse = components['schemas']['EditionDetailResponse'];

const FROZEN = {
  alpha: {
    name: 'Alpha',
    credit: { text: 'Data from Example', url: 'https://example.org/data' },
  },
  beta: {
    name: 'Beta',
    credit: { text: 'Data from Example', url: 'https://example.org/data' },
  },
  plain: { name: 'Plain' },
};

describe('generic credit metadata', () => {
  it('accepts only safe absolute http(s) credit URLs', () => {
    expect(safeCreditUrl('https://example.org/data')).toBe('https://example.org/data');
    expect(safeCreditUrl('http://example.org/data')).toBe('http://example.org/data');
    for (const bad of [
      'javascript:alert(1)',
      'data:text/html,x',
      'file:///tmp/x',
      '/relative',
      'https://user:pw@example.org/',
      'https://example.org/ bad',
      '',
      null,
    ]) {
      expect(safeCreditUrl(bad)).toBeNull();
    }
  });

  it('reads credit text with optional URL, dedupes one credit, and keeps text fallbacks', () => {
    const credits = creditsFromFrozenSources({
      ...FROZEN,
      bare: { name: 'Bare', credit: { text: 'Bare credit' } },
      unsafe: { name: 'Unsafe', credit: { text: 'Unsafe credit', url: 'javascript:alert(1)' } },
      blank: { name: 'Blank', credit: { text: '   ' } },
    });
    expect(credits).toEqual([
      { text: 'Data from Example', url: 'https://example.org/data' },
      { text: 'Bare credit', url: null },
      { text: 'Unsafe credit', url: null },
    ]);
  });

  it('renders credit metadata data-only through the edition adapter', () => {
    const detail = {
      id: 'e',
      paper_id: 'p',
      number: 1,
      composed_at: '2026-12-26T07:00:00Z',
      status: 'ready',
      frozen_layout: { schema: 3, name: 'x', sections: [] },
      frozen_sources: FROZEN,
      cut_window_count: 0,
      cut_seen_count: 0,
      items: [
        {
          section_key: 'front',
          position: 0,
          title: 'A story',
          url: 'https://alpha.example/a',
          reasons: [{ kind: 'signal', code: 'matched_feed', params: { alias: 'alpha' } }],
        },
      ],
    } as unknown as EditionDetailResponse;

    const shown = toEdition(detail);
    expect(shown.credits).toEqual([
      { text: 'Data from Example', url: 'https://example.org/data' },
    ]);
    expect(shown.items[0].credit).toEqual({
      text: 'Data from Example',
      url: 'https://example.org/data',
    });

    const footerOnly = toEdition(detail, { creditPlacement: 'footer' });
    expect(footerOnly.credits).toHaveLength(1);
    expect(footerOnly.items[0].credit).toBeUndefined();

    const hidden = toEdition(detail, { creditDisplay: 'hide' });
    expect(hidden.credits).toEqual([]);
    expect(hidden.items[0].credit).toBeUndefined();
  });

  it('defaults on when operator credit config is unset and never hides without acknowledgement', () => {
    const previous = {
      display: process.env.CREDIT_DISPLAY,
      placement: process.env.CREDIT_PLACEMENT,
      ack: process.env.CREDIT_OPTOUT_ACKNOWLEDGED,
    };
    try {
      delete process.env.CREDIT_DISPLAY;
      delete process.env.CREDIT_PLACEMENT;
      delete process.env.CREDIT_OPTOUT_ACKNOWLEDGED;
      expect(readCreditConfig()).toEqual({ display: 'show', placement: 'all' });

      process.env.CREDIT_DISPLAY = 'hide';
      expect(readCreditConfig()).toEqual({ display: 'show', placement: 'all' });

      process.env.CREDIT_OPTOUT_ACKNOWLEDGED = 'true';
      process.env.CREDIT_PLACEMENT = 'footer';
      expect(readCreditConfig()).toEqual({ display: 'hide', placement: 'footer' });
    } finally {
      for (const [key, value] of [
        ['CREDIT_DISPLAY', previous.display],
        ['CREDIT_PLACEMENT', previous.placement],
        ['CREDIT_OPTOUT_ACKNOWLEDGED', previous.ack],
      ] as const) {
        if (value === undefined) delete process.env[key];
        else process.env[key] = value;
      }
    }
  });
});
