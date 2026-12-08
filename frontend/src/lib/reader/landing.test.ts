import { describe, expect, it } from 'vitest';
import type { EditionItem } from '../layout/types';
import { landingOf } from './landing';

const story = (openAt: EditionItem['openAt'], url: string | null = 'https://example.com/story'): EditionItem => ({
  sectionKey: 'news', position: 0, type: 'article', title: 'Story', url,
  publishedAt: null, source: 'Source', reasons: [], openAt
});

describe('story destination', () => {
  it('honours a source-declared destination for any article source', () => {
    expect(landingOf(story('source'))).toEqual({ kind: 'external', url: 'https://example.com/story' });
    expect(landingOf({ ...story('source', 'https://another.example/story'), source: 'Another source' }))
      .toEqual({ kind: 'external', url: 'https://another.example/story' });
  });
  it('keeps media on its platform', () => {
    expect(landingOf({ ...story('reader'), type: 'video' })).toEqual({ kind: 'external', url: 'https://example.com/story' });
    expect(landingOf({ ...story('reader'), type: 'audio' })).toEqual({ kind: 'external', url: 'https://example.com/story' });
  });
  it('uses the reader for a story without a usable source URL', () => {
    expect(landingOf(story('source', null))).toEqual({ kind: 'reader' });
    expect(landingOf(story('source', 'javascript:alert(1)'))).toEqual({ kind: 'reader' });
    expect(landingOf(story('reader'))).toEqual({ kind: 'reader' });
  });
});
