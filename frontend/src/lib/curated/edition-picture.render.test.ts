import { describe, expect, it } from 'vitest';
import { render } from 'svelte/server';
import type { Palette, ReaderPrimitive } from './page-plan';
import PrimitiveView from './Primitive.svelte';

const palette: Palette = {
  stock: '#31423a',
  accent: '#e0b26a',
  accent_paper: '#876223',
  paper: '#f2eee4',
  ink: '#1b1a17',
  chalk: '#efe9db',
  soft: '#807968'
};

const EDITION = '00000000-0000-4000-8000-000000000123';
const DIGEST = 'a'.repeat(64);

function primitive(overrides: Partial<ReaderPrimitive> = {}): ReaderPrimitive {
  return {
    type: 'picture',
    role: 'picture',
    x_px: 10,
    y_px: 20,
    w_px: 300,
    h_px: 200,
    alt: 'A photograph',
    credit: 'Photo: Ana Ruiz',
    src: 'https://example.test/photo.jpg',
    picture_item_id: 'item-1',
    ...overrides
  } as ReaderPrimitive;
}

const stated = {
  w_px: 640,
  h_px: 480,
  box_px: [300, 200] as [number, number],
  state: 'stored' as const,
  digest: DIGEST,
  source_digest: DIGEST,
  transform: 'rendition-v1' as const,
  media_type: 'image/webp' as const,
  stored_px: [960, 720] as [number, number]
};

describe('edition-bound pictures render the stored route or the stated fallback', () => {
  it('renders the edition picture route instead of the remote source', () => {
    const html = render(PrimitiveView, {
      props: {
        primitive: primitive({ picture_rendition: stated }),
        palette,
        editionId: EDITION
      }
    }).body;
    expect(html).toContain(`/api/editions/${EDITION}/pictures/${DIGEST}`);
    expect(html).not.toContain('https://example.test/photo.jpg');
    expect(html).toContain('Photo: Ana Ruiz');
    expect(html).not.toContain('data-missing="true"');
  });

  it('states the missing plate and credit when no stored rendition exists', () => {
    const html = render(PrimitiveView, {
      props: {
        primitive: primitive({
          picture_rendition: {
            w_px: 640,
            h_px: 480,
            box_px: [300, 200],
            state: 'missing',
            digest: null,
            source_digest: DIGEST,
            transform: null,
            media_type: null,
            stored_px: null
          }
        }),
        palette,
        editionId: EDITION
      }
    }).body;
    expect(html).toContain('data-missing="true"');
    expect(html).toContain('data-stored-missing="true"');
    expect(html).toContain('A photograph');
    expect(html).toContain('Photo: Ana Ruiz');
    expect(html).not.toContain('<img');
    expect(html).not.toContain('https://example.test/photo.jpg');
  });

  it('states the missing plate for a ground picture whose stored rendition is missing', () => {
    const html = render(PrimitiveView, {
      props: {
        primitive: primitive({
          role: 'ground',
          picture_rendition: {
            w_px: 640,
            h_px: 480,
            box_px: [300, 200],
            state: 'missing',
            digest: null,
            source_digest: DIGEST,
            transform: null,
            media_type: null,
            stored_px: null
          }
        }),
        palette,
        editionId: EDITION
      }
    }).body;
    expect(html).toContain('data-missing="true"');
    expect(html).toContain('data-stored-missing="true"');
    expect(html).toContain('data-missing-words');
    expect(html).toContain('A photograph');
    expect(html).not.toContain('curated-ground');
    expect(html).not.toContain('https://example.test/photo.jpg');
  });

  it('keeps a plan stored before edition custody drawing its old source route', () => {
    const html = render(PrimitiveView, {
      props: {
        primitive: primitive({
          picture_rendition: { w_px: 640, h_px: 480, box_px: [300, 200] }
        }),
        palette,
        editionId: EDITION
      }
    }).body;
    expect(html).toContain('/api/pictures/item-1/600?url=');
    expect(html).not.toContain('data-stored-missing');
  });
});
