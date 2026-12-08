import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import Media from '../renderers/Media.svelte';

/**
 * Media truth at the reader's image component boundary. These tests inspect server markup; they
 * do not establish that the browser loads the source, that the box was charged, or that the crop
 * is editorially good. Those need a pinned plan and a real browser.
 */
describe('a picture is not invented when a source is unavailable', () => {
  it('uses the supplied URL and alternative text for a real source', () => {
    const html = render(Media, {
      props: {
        image: { url: 'https://example.test/harbour.jpg', alt: 'The harbour at dawn' },
        ratio: 'aspect-[3/2]', aspectRatio: '3 / 2', fit: 'cover'
      }
    }).body;
    expect(html).toContain('src="https://example.test/harbour.jpg"');
    expect(html).toContain('alt="The harbour at dawn"');
    expect(html).toContain('object-cover');
    expect(html).toContain('aspect-ratio: 3 / 2');
    expect(html).not.toContain('Picture unavailable');
  });

  it('keeps an honest labelled placeholder and no image URL when no source exists', () => {
    const html = render(Media, {
      props: { image: { alt: '' }, ratio: 'aspect-[3/2]', aspectRatio: '3 / 2' }
    }).body;
    expect(html).not.toMatch(/<img\b/);
    expect(html).toContain('Picture unavailable');
    expect(html).toContain('aspect-ratio: 3 / 2');
  });

  it('does not turn an unsafe source into an image or a different photo', () => {
    const html = render(Media, {
      props: { image: { url: 'javascript:alert(1)', alt: 'A missing photo' }, ratio: 'aspect-video' }
    }).body;
    expect(html).not.toMatch(/<img\b/);
    expect(html).not.toContain('javascript:');
    expect(html).toContain('A missing photo');
  });
});
