<script lang="ts">
	/**
	 * The reading column: the kicker, the headline, the provenance line, and the
	 * article's own blocks, each one carrying the stored index a mark anchors to
	 * (ADR-0014). Blocks are drawn here because the element that holds
	 * `data-block-index` must be the block the offsets were measured against.
	 *
	 * Measurement stays outside: this draws the story and reports the two things
	 * a reader can do to a commented passage — open its comment, or go to it.
	 */
	import type { BodyBlock, EditionItem } from '../layout/types';
	import Media from '../renderers/Media.svelte';
	import CreditLine from '../layout/CreditLine.svelte';
	import WhyHere from '../layout/WhyHere.svelte';
	import { adBlockIndexes } from './adFilter';
	import { isMarkable, segmentBlock, segmentItems, type Mark } from './marks';
	import type { ArticleFont, ArticleTheme } from './settings';
	interface Props {
		item: EditionItem;
		marks: Mark[];
		timezone: string;
		theme: ArticleTheme;
		font: ArticleFont;
		intensity: 'quiet' | 'balanced' | 'visible';
		annotationStudy?: boolean;
		anchoredPresentation: boolean;
		navigationReady?: boolean;
		flashId: string | null;
		element?: HTMLElement | null;
		onOpenComment: (id: string) => void;
		onScrollToComment: (id: string) => void;
	}

	let {
		item,
		marks,
		timezone,
		theme,
		font,
		intensity,
		annotationStudy = false,
		anchoredPresentation,
		navigationReady = true,
		flashId,
		element = $bindable(null),
		onOpenComment,
		onScrollToComment
	}: Props = $props();

	const kicker = $derived(
		[item.sectionKey, item.platform].filter((part): part is string => !!part && part.length > 0).join(' · ')
	);
	const published = $derived(formatDate(item.publishedAt, timezone));
	const hasSourceLink = $derived(!!item.url && /^https?:\/\//i.test(item.url));

	function formatDate(iso: string | null, zone: string): string {
		if (!iso) return '';
		try {
			return new Intl.DateTimeFormat('en-US', {
				timeZone: zone,
				month: 'long',
				day: 'numeric',
				year: 'numeric'
			}).format(new Date(iso));
		} catch {
			return '';
		}
	}

	function marksFor(index: number): Mark[] {
		return marks.filter((mark) => mark.blockIndex === index);
	}

	const hidden = $derived(adBlockIndexes(item.body ?? []));

	function isHidden(index: number): boolean {
		return hidden.has(index) && marksFor(index).length === 0;
	}

	function blockTag(block: BodyBlock): string {
		if (block.kind === 'heading') return `h${Math.min(4, Math.max(2, block.level ?? 2))}`;
		if (block.kind === 'quote') return 'blockquote';
		return 'p';
	}
</script>

	<article class="reading" data-annotation-study={annotationStudy} data-mark-intensity={intensity}
		data-theme={theme} data-font={font} bind:this={element}>
		{#if kicker}
			<p class="kicker">{kicker}</p>
		{/if}
		<h1>{item.title ?? 'Untitled'}</h1>
		<p class="meta">
			<span>{item.source}</span>
			{#if item.byline}<span>{item.byline}</span>{/if}
			{#if published}<span>{published}</span>{/if}
			{#if hasSourceLink}
				<a href={item.url} target="_blank" rel="noreferrer noopener">Read at source ↗</a>
			{/if}
			<span class="why-meta"><WhyHere {item} /></span>
		</p>
		{#if item.credit}
			<div class="item-credit"><CreditLine credits={[item.credit]} compact /></div>
		{/if}

		<div class="body">
			{#each item.body ?? [] as block, index (index)}
				{#if !isHidden(index)}
				{#if isMarkable(block)}
					{@const content = 'text' in block ? block.text : ''}
					<svelte:element
						this={blockTag(block)}
						class="block {block.kind}"
						data-block-index={index}
						tabindex="0"
						aria-keyshortcuts="H N"
					>
						{#each segmentBlock(content, marksFor(index)) as segment, run (run)}
							{#if segment.markId}
								{#if anchoredPresentation && marks.find((mark) => mark.id === segment.markId)?.note}
									<mark data-mark-id={segment.markId} class:flash={flashId === segment.markId} data-colour={segment.colour} data-commented="true"><span
										class="comment-indicator" role="button" tabindex={navigationReady ? 0 : -1} aria-disabled={!navigationReady} aria-label="Open comment" title="Open comment"
										onclick={() => onOpenComment(segment.markId!)}
										onkeydown={(event) => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); onScrollToComment(segment.markId!); } }}
									>{segment.text}</span></mark>
								{:else}
									<mark data-mark-id={segment.markId} class:flash={flashId === segment.markId} data-colour={segment.colour}>{segment.text}</mark>
								{/if}
							{:else}
								{segment.text}
							{/if}
						{/each}
					</svelte:element>
				{:else if block.kind === 'list'}
					{@const listMarks = marksFor(index)}
					{#if listMarks.length}
						{@const itemSegments = segmentItems(block.items, listMarks)}
						<svelte:element this={block.ordered ? 'ol' : 'ul'} class="block list" data-block-index={index} tabindex="0">
							{#each block.items as entry, itemIndex (itemIndex)}<li>{#each itemSegments[itemIndex] as segment, run (run)}{#if segment.markId}<mark data-mark-id={segment.markId} class:flash={flashId === segment.markId} data-colour={segment.colour} tabindex="-1">{segment.text}</mark>{:else}{segment.text}{/if}{/each}</li>{/each}
						</svelte:element>
					{:else}
						<svelte:element this={block.ordered ? 'ol' : 'ul'} class="block list">
							{#each block.items as entry (entry)}<li>{entry}</li>{/each}
						</svelte:element>
					{/if}
				{:else if block.kind === 'code'}
					<pre class="block code"><code>{block.text}</code></pre>
				{:else if block.kind === 'image'}
					<figure class="block media">
						<Media image={{ url: block.url, alt: block.alt ?? '' }} ratio="" />
					</figure>
				{/if}
				{/if}
			{/each}
		</div>

		<p class="end" aria-hidden="true">— End of article —</p>
	</article>

<style>
	.reading[data-annotation-study='true'] mark[data-colour='comment'] { background: transparent; }
	.comment-indicator[aria-disabled='true'] { cursor: progress; }
	.comment-indicator {
		cursor: pointer;
	}

	.reading {
		width: min(720px, 100%);
		margin-inline: auto;
		padding: 58px 28px 150px;
	}
	.kicker {
		margin: 0 0 14px;
		color: var(--r-accent);
		font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
		font-size: 10.5px;
		font-weight: 700;
		letter-spacing: 0.19em;
		text-transform: uppercase;
	}
	h1 {
		margin: 0 0 18px;
		font-family: 'Source Serif 4', Georgia, 'Times New Roman', serif;
		font-size: clamp(2.15rem, 4.4vw, 3.35rem);
		font-weight: 600;
		line-height: 1.08;
		letter-spacing: -0.025em;
	}
	.reading[data-font='sans'] h1 {
		font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
		font-weight: 700;
		letter-spacing: -0.03em;
	}
	.meta {
		display: flex;
		flex-wrap: wrap;
		gap: 6px 0;
		margin: 0 0 34px;
		padding-bottom: 22px;
		border-bottom: 1px solid var(--r-line);
		color: var(--r-muted);
		font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
		font-size: 11.5px;
		line-height: 1.5;
	}
	.meta span + span::before {
		content: '·';
		margin: 0 7px;
		color: var(--r-muted);
		opacity: 0.65;
	}
	.meta a {
		color: var(--r-accent);
		text-decoration: none;
		margin-left: 2px;
	}
	.meta a:hover {
		text-decoration: underline;
		text-underline-offset: 2px;
	}
	.body {
		font-size: var(--article-size, 19px);
		line-height: 1.78;
	}
	.block {
		margin: 0 0 1.15em;
	}
	.block:focus-visible {
		outline: 2px solid var(--r-accent);
		outline-offset: 5px;
		border-radius: 2px;
	}
	p.block {
		hyphens: auto;
		text-wrap: pretty;
	}
	p.block:first-of-type {
		font-size: 1.055em;
		line-height: 1.72;
	}
	h2.block,
	h3.block {
		margin: 1.8em 0 0.55em;
		font-family: 'Source Serif 4', Georgia, serif;
		font-size: 1.42em;
		font-weight: 600;
		line-height: 1.2;
		letter-spacing: -0.012em;
	}
	blockquote.block {
		margin: 1.6em 0;
		padding: 0.1em 0 0.1em 1.15em;
		border-left: 2px solid var(--r-accent);
		color: var(--r-fg);
		font-size: 1.18em;
		font-style: italic;
		line-height: 1.55;
	}
	.list {
		padding-left: 1.25em;
	}
	.list li {
		margin: 0.35em 0;
	}
	.code {
		overflow-x: auto;
		padding: 14px 16px;
		border-radius: 8px;
		background: var(--r-soft);
		font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
		font-size: 0.78em;
		line-height: 1.55;
		white-space: pre-wrap;
	}
	.media {
		margin: 1.7em 0;
	}
	.media :global(img),
	.media :global([role='img']) {
		border-radius: 8px;
	}
	.body mark {
		background: var(--r-mark);
		color: inherit;
		box-shadow: 0 0 0 2px var(--r-mark);
		border-radius: 2px;
		-webkit-box-decoration-break: clone;
		box-decoration-break: clone;
	}
	.body mark[data-colour='amber'] {
		background: var(--r-mark);
		box-shadow: 0 0 0 2px var(--r-mark);
	}
	.body mark[data-colour='sky'] {
		background: #b8dcf2;
		box-shadow: 0 0 0 2px #b8dcf2;
	}
	.body mark[data-colour='rose'] {
		background: #f3bfc9;
		box-shadow: 0 0 0 2px #f3bfc9;
	}
	.body mark[data-colour='sage'] {
		background: #cfe0bd;
		box-shadow: 0 0 0 2px #cfe0bd;
	}
	.reading[data-theme='night'] .body mark[data-colour='amber'] {
		background: #574721;
		box-shadow: 0 0 0 2px #574721;
	}
	.reading[data-theme='night'] .body mark[data-colour='sky'] {
		background: #284557;
		box-shadow: 0 0 0 2px #284557;
	}
	.reading[data-theme='night'] .body mark[data-colour='rose'] {
		background: #583843;
		box-shadow: 0 0 0 2px #583843;
	}
	.reading[data-theme='night'] .body mark[data-colour='sage'] {
		background: #29472c;
		box-shadow: 0 0 0 2px #29472c;
	}
	.reading .body mark[data-colour='comment'],
	.reading .body mark[data-colour='comment']:hover {
		background-color: transparent;
		background-image: radial-gradient(circle, #b08a72 1.05px, transparent 1.2px);
		background-size: 5px 5px;
		background-position: 0 100%;
		background-repeat: repeat-x;
		box-shadow: none;
		text-decoration: none;
	}
	.reading[data-theme='night'] .body mark[data-colour='comment'] {
		background-image: radial-gradient(circle, #d2a878 1.05px, transparent 1.2px);
	}
	.reading[data-mark-intensity='quiet'] .body mark[data-colour='amber'] {
		background-color: color-mix(in srgb, #f5e1a7 48%, transparent);
		box-shadow: none;
	}
	.reading[data-mark-intensity='quiet'] .body mark[data-colour='sky'] {
		background-color: color-mix(in srgb, #b8dcf2 48%, transparent);
		box-shadow: none;
	}
	.reading[data-mark-intensity='quiet'] .body mark[data-colour='sage'] {
		background-color: color-mix(in srgb, #cfe0bd 48%, transparent);
		box-shadow: none;
	}
	.reading[data-mark-intensity='quiet'] .body mark[data-colour='rose'] {
		background-color: color-mix(in srgb, #f3bfc9 48%, transparent);
		box-shadow: none;
	}
	.reading[data-theme='night'][data-mark-intensity='quiet'] .body mark[data-colour='amber'],
	.reading[data-theme='night'][data-mark-intensity='quiet'] .body mark[data-colour='sky'],
	.reading[data-theme='night'][data-mark-intensity='quiet'] .body mark[data-colour='rose'],
	.reading[data-theme='night'][data-mark-intensity='quiet'] .body mark[data-colour='sage'] {
		color: #1c1a17;
	}
	.reading[data-mark-intensity='balanced'] .body mark:not([data-colour='comment']) {
		box-shadow: none;
	}
	.reading[data-mark-intensity] .body mark[data-commented='true'],
	.reading[data-mark-intensity] .body mark[data-commented='true']:hover {
		background-color: transparent;
		background-image: radial-gradient(circle, #b08a72 1.05px, transparent 1.2px);
		background-size: 5px 5px;
		background-position: 0 100%;
		background-repeat: repeat-x;
		box-shadow: none;
		cursor: pointer;
	}
	.reading[data-theme='night'][data-mark-intensity] .body mark[data-commented='true'] {
		background-image: radial-gradient(circle, #d2a878 1.05px, transparent 1.2px);
	}
	.end {
		margin: 3.5em 0 0;
		color: var(--r-muted);
		font-family: system-ui, -apple-system, sans-serif;
		font-size: 10px;
		letter-spacing: 0.2em;
		text-align: center;
		text-transform: uppercase;
	}

	.reading mark.flash { animation: mark-flash 1200ms ease-out; }
	@keyframes mark-flash {
		0% { box-shadow: 0 0 0 0 rgba(133, 91, 32, 0.55); }
		35% { box-shadow: 0 0 0 5px rgba(133, 91, 32, 0.28); }
		100% { box-shadow: 0 0 0 0 rgba(133, 91, 32, 0); }
	}
	@media (prefers-reduced-motion: reduce) {
		.reading mark.flash { animation: none; outline: 2px solid rgba(133, 91, 32, 0.55); outline-offset: 2px; }
	}

	@media (max-width: 640px) {
		.reading {
			padding: 38px 20px 120px;
		}
		h1 {
			font-size: 2rem;
		}
		.body {
			font-size: calc(var(--article-size, 19px) - 1px);
		}
	}
	@media (max-width: 640px), (pointer: coarse) {
		.meta a {
			display: inline-flex;
			align-items: center;
			min-height: 44px;
		}
	}
</style>
