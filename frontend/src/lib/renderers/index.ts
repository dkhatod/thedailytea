/**
 * Renderer registry, keyed by item type (docs/layout-and-rendering.md §4).
 *
 * An unknown type, such as one from a dropped-in plugin, renders through the
 * generic fallback (title, link, source, date, summary if present), so a new
 * plugin type needs no frontend rebuild. The article renderer is exactly that
 * fallback, so it doubles as the default.
 */
import type { Component } from 'svelte';
import Article from './Article.svelte';
import Photo from './Photo.svelte';
import Release from './Release.svelte';
import StatusEvent from './StatusEvent.svelte';
import Video from './Video.svelte';
import type { ItemProps } from './props';

const REGISTRY: Record<string, Component<ItemProps>> = {
	article: Article,
	video: Video,
	photo: Photo,
	release: Release,
	status_event: StatusEvent
};

export function rendererFor(type: string): Component<ItemProps> {
	return REGISTRY[type] ?? Article;
}
