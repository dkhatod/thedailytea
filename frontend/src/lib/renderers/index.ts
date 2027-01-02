/**
 * Renderer choices and their generated kind defaults (docs/composition-engine.md §4).
 *
 * The kind-to-renderer table is generated from the backend kind-policy registry; an
 * unknown type renders through the fallback renderer, so a new plugin type needs no
 * frontend rebuild.
 */
import type { Component } from 'svelte';
import { KIND_FALLBACK_RENDERER, KIND_ROWS } from '../generated/kindPolicy';
import Article from './Article.svelte';
import Photo from './Photo.svelte';
import Release from './Release.svelte';
import StatusEvent from './StatusEvent.svelte';
import Video from './Video.svelte';
import type { ItemProps } from './props';

const RENDERERS: Record<string, Component<ItemProps>> = {
	article: Article,
	video: Video,
	photo: Photo,
	release: Release,
	status_event: StatusEvent
};

const RENDERER_BY_KIND: Record<string, string> = Object.fromEntries(
	KIND_ROWS.map((row) => [row.kind, row.renderer])
);

export function rendererFor(type: string): Component<ItemProps> {
	const renderer = RENDERER_BY_KIND[type] ?? KIND_FALLBACK_RENDERER;
	return RENDERERS[renderer] ?? Article;
}
