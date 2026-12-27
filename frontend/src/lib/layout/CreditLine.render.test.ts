import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import CreditLine from './CreditLine.svelte';
import Colophon from './Colophon.svelte';
import ReaderChrome from '../reader/ReaderChrome.svelte';

describe('credit rendering', () => {
  it('renders a safe external credit link with no opener leakage and text-only fallback', () => {
    const linked = render(CreditLine, {
      props: {
        credits: [
          { text: 'Data from Example', url: 'https://example.org/data' },
          { text: 'No URL credit', url: null },
          { text: 'Unsafe credit', url: 'javascript:alert(1)' },
        ],
      },
    }).body;
    expect(linked).toContain('href="https://example.org/data"');
    expect(linked).toContain('rel="noopener noreferrer"');
    expect(linked).toContain('target="_blank"');
    expect(linked).toContain('No URL credit');
    expect(linked).not.toContain('javascript:alert');
    expect(linked).toContain('Unsafe credit');
    expect(linked).toContain('data-credit-line');
  });

  it('prints one credit no duplicate and escapes injection text', () => {
    const html = render(CreditLine, {
      props: {
        credits: [
          { text: 'Data from Example', url: 'https://example.org/data' },
          { text: 'Data from Example', url: 'https://example.org/data' },
          { text: '<script>alert(1)</script>', url: null },
        ],
      },
    }).body;
    expect(html.match(/Data from Example/g)).toHaveLength(1);
    expect(html).not.toContain('<script>alert(1)</script>');
    expect(html).toContain('&lt;script>');
  });

  it('renders nothing when there are no credits', () => {
    expect(render(CreditLine, { props: { credits: [] } }).body).not.toContain('data-credit-line');
  });

  it('shows the edition credit in the reader footer once with a safe link', () => {
    const html = render(ReaderChrome, {
      props: {
        edgeHint: null,
        edgeSide: 'left',
        flash: null,
        help: '',
        credits: [
          { text: 'Data from Example', url: 'https://example.org/data' },
          { text: 'Data from Example', url: 'https://example.org/data' },
        ],
      },
    }).body;
    expect(html.match(/Data from Example/g)).toHaveLength(1);
    expect(html).toContain('href="https://example.org/data"');
    expect(html).toContain('rel="noopener noreferrer"');
    expect(html).toContain('reader-credit');
  });

  it('shows the edition credit once in the colophon footer', () => {
    const html = render(Colophon, {
      props: {
        items: [],
        notices: [],
        composedAt: '2026-12-26T07:00:00Z',
        timezone: 'UTC',
        previous: null,
        base: '/papers/p',
        credits: [
          { text: 'Data from Example', url: 'https://example.org/data' },
          { text: 'Data from Example', url: 'https://example.org/data' },
        ],
      },
    }).body;
    expect(html.match(/Data from Example/g)).toHaveLength(1);
    expect(html).toContain('href="https://example.org/data"');
    expect(html).toContain('rel="noopener noreferrer"');
  });
});
