<script lang="ts">
	/**
	 * The article reader (docs/reader-rebuild-design.md (Stories and annotations)).
	 *
	 * A distraction-free reading surface with its own palette, type and notes.
	 * It is not paper: the edition's grain and pressed ink stop at the overlay
	 * edge. Blocks are drawn here because a mark anchors to a *stored block
	 * index* (ADR-0014), so the element carrying `data-block-index` must be the
	 * block the offsets were measured against.
	 */
	import type { Snippet } from 'svelte';
	import type { BodyBlock, EditionItem } from '../layout/types';
	import Media from '../renderers/Media.svelte';
	import { adBlockIndexes } from './adFilter';
	import { axisOfDelta, feedRun, TURN_TRAVEL, type GestureRun } from './gestures';
	import { segmentBlock, type Mark } from './marks';
	import { readBlockSelection, selectBlockContents } from './selection';
	import type { ArticleFont, ArticleTheme } from './settings';

	interface Props {
		item: EditionItem;
		marks: Mark[];
		textSize: number;
		theme: ArticleTheme;
		font: ArticleFont;
		timezone: string;
		onClose: () => void;
		/** Optional host actions; the default reader remains unchanged. */
		headerTools?: Snippet<[close: () => void]>;
		backLabel?: string;
		/**
		 * The wheel run that leaves the story is the paper's own prior-page run,
		 * and its momentum tail is still in flight. The host mutes its wheel input
		 * until that tail is spent, so the same flick cannot turn a page behind
		 * the closing reader.
		 */
		onWheelBack?: () => void;
		onTextSize: (direction: -1 | 1) => void;
		onTheme: (theme: ArticleTheme) => void;
		onFont: (font: ArticleFont) => void;
		onCreate: (mark: Omit<Mark, 'id'>) => Promise<Mark | null>;
		onNote: (id: string, note: string) => Promise<void>;
		onDelete: (id: string) => Promise<void>;
	}

	let {
		item,
		marks,
		textSize,
		theme,
		font,
		timezone,
		onClose,
		headerTools,
		backLabel = 'Paper',
		onWheelBack,
		onTextSize,
		onTheme,
		onFont,
		onCreate,
		onNote,
		onDelete
	}: Props = $props();

	interface Pending {
		blockIndex: number;
		startOffset: number;
		endOffset: number;
		quote: string;
	}

	let article = $state<HTMLElement | null>(null);
	let surface = $state<HTMLElement | null>(null);
	let backButton = $state<HTMLButtonElement | null>(null);
	let noteField = $state<HTMLTextAreaElement | null>(null);
	let notesOpen = $state(false);
	let appearanceOpen = $state(false);
	let pending = $state<(Pending & { x: number; y: number }) | null>(null);
	let pendingNote = $state<Pending | null>(null);
	let noteText = $state('');
	let editingId = $state<string | null>(null);
	let editText = $state('');
	let status = $state('Selection tools are available on any passage.');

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

	function isMarkable(block: BodyBlock): boolean {
		return block.kind === 'paragraph' || block.kind === 'heading' || block.kind === 'quote';
	}

	function marksFor(index: number): Mark[] {
		return marks.filter((mark) => mark.blockIndex === index);
	}

	/**
	 * Ad and CTA blocks the paper never printed (TASK-DK0042). Hidden, never
	 * removed: the stored index is what a mark anchors to (ADR-0014), so the
	 * blocks that print keep their own `data-block-index`.
	 */
	const hidden = $derived(adBlockIndexes(item.body ?? []));

	/** A mark outlives the filter: a block the reader marked always prints. */
	function isHidden(index: number): boolean {
		return hidden.has(index) && marksFor(index).length === 0;
	}

	$effect(() => {
		const before = document.body.style.overflow;
		document.body.style.overflow = 'hidden';
		backButton?.focus();
		return () => {
			document.body.style.overflow = before;
		};
	});

	$effect(() => {
		if (pendingNote && notesOpen) noteField?.focus();
	});

	/** Read a selection as a block index and two offsets inside that block. */
	function readSelection() {
		if (!article) {
			pending = null;
			return;
		}
		pending = readBlockSelection(article, window.innerWidth);
	}

	$effect(() => {
		if (!article) return;
		const onSelectionChange = () => readSelection();
		document.addEventListener('selectionchange', onSelectionChange);
		return () => document.removeEventListener('selectionchange', onSelectionChange);
	});

	function clearSelection() {
		pending = null;
		window.getSelection()?.removeAllRanges();
	}

	async function highlightSelected() {
		const chosen = pending;
		if (!chosen) return;
		clearSelection();
		const saved = await onCreate({
			blockIndex: chosen.blockIndex,
			startOffset: chosen.startOffset,
			endOffset: chosen.endOffset,
			quote: chosen.quote,
			colour: 'amber',
			note: null
		});
		status = saved ? 'Highlighted.' : 'The highlight could not be saved.';
	}

	function noteSelected() {
		const chosen = pending;
		if (!chosen) return;
		pendingNote = {
			blockIndex: chosen.blockIndex,
			startOffset: chosen.startOffset,
			endOffset: chosen.endOffset,
			quote: chosen.quote
		};
		noteText = '';
		clearSelection();
		notesOpen = true;
	}

	async function savePendingNote() {
		const chosen = pendingNote;
		if (!chosen) return;
		const text = noteText.trim();
		if (text === '') {
			noteField?.focus();
			return;
		}
		const saved = await onCreate({
			blockIndex: chosen.blockIndex,
			startOffset: chosen.startOffset,
			endOffset: chosen.endOffset,
			quote: chosen.quote,
			colour: 'amber',
			note: text
		});
		if (!saved) {
			status = 'The note could not be saved.';
			return;
		}
		pendingNote = null;
		noteText = '';
		status = 'Note saved.';
	}

	function cancelPendingNote() {
		pendingNote = null;
		noteText = '';
	}

	function beginEdit(mark: Mark) {
		editingId = mark.id;
		editText = mark.note ?? '';
	}

	async function saveEdit(id: string) {
		const text = editText.trim();
		if (text === '') return;
		await onNote(id, text);
		editingId = null;
		editText = '';
	}

	async function remove(id: string) {
		await onDelete(id);
		status = 'Mark removed.';
	}

	/** Keyboard access must not depend on a pointer selection (§Stories). */
	function keyOnBlock(event: KeyboardEvent) {
		if (event.metaKey || event.ctrlKey || event.altKey || event.repeat) return;
		const key = event.key.toLowerCase();
		if (key !== 'h' && key !== 'n') return;
		const element = (event.target as Element | null)?.closest('[data-block-index]');
		if (!element) return;
		const blockIndex = Number(element.getAttribute('data-block-index'));
		const block = item.body?.[blockIndex];
		if (!block || !isMarkable(block)) return;
		event.preventDefault();
		selectBlockContents(element);
		readSelection();
		if (key === 'h') void highlightSelected();
		else noteSelected();
	}

	function focusable(): HTMLElement[] {
		if (!surface) return [];
		return [
			...surface.querySelectorAll<HTMLElement>(
				'button:not([disabled]), a[href], textarea, input:not([type="hidden"]), [tabindex]:not([tabindex="-1"])'
			)
		].filter((element) => element.offsetParent !== null);
	}

	function onKeydown(event: KeyboardEvent) {
		if (event.key === 'Tab') {
			const list = focusable();
			if (list.length === 0) return;
			const first = list[0];
			const last = list[list.length - 1];
			const active = document.activeElement as HTMLElement | null;
			if (event.shiftKey && (active === first || !surface?.contains(active))) {
				event.preventDefault();
				last.focus();
			} else if (!event.shiftKey && active === last) {
				event.preventDefault();
				first.focus();
			}
			return;
		}
		if (event.key === 'ArrowLeft') {
			// Left goes back to the prior page in the paper, so it goes back to
			// the paper here. A caret in a note keeps its own arrow keys.
			const target = event.target as HTMLElement | null;
			if (target && /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName)) return;
			event.preventDefault();
			backOut();
			return;
		}
		if (event.key !== 'Escape') return;
		event.preventDefault();
		if (appearanceOpen) appearanceOpen = false;
		else if (notesOpen) {
			notesOpen = false;
			pendingNote = null;
		} else closeAndPop();
	}

	/**
	 * Backing out of the reader uses the paper's own language for going back:
	 * the horizontal scroll that takes the newspaper to its prior page (dir -1)
	 * leaves the story, as do the left arrow, Esc, the back arrow and the
	 * browser's back button. The story itself never slides — reading view is
	 * meant to be still — so a vertical wheel scrolls the article as usual and
	 * only a horizontal run is read as a move.
	 */
	const QUIET_MS = 200;

	let wheelRun: GestureRun | null = null;
	let quietTimer: ReturnType<typeof setTimeout> | undefined;

	function backOut() {
		closeAndPop();
	}

	function onWheel(event: WheelEvent) {
		// A vertical wheel belongs to the story's own scrolling.
		if (Math.abs(event.deltaX) <= Math.abs(event.deltaY)) return;
		const delta = axisOfDelta(event.deltaX, event.deltaY);
		if (!delta) return;
		event.preventDefault();
		const result = feedRun(wheelRun, delta.axis, delta.dir, delta.amount, false, TURN_TRAVEL);
		wheelRun = result.run;
		// Every event in the run resets the quiet timer, so a momentum tail
		// stays part of the same run and cannot fire a second exit.
		clearTimeout(quietTimer);
		quietTimer = setTimeout(() => (wheelRun = null), QUIET_MS);
		// dir -1 is the prior page in the paper, so here it is the prior view.
		if (result.phase === 'turn' && delta.dir === -1) {
			onWheelBack?.();
			backOut();
		}
	}

	/**
	 * The browser's back button exits the reader like the back arrow. Opening
	 * pushes one history entry (preserving the router's own state); a pop
	 * consumes it and closes, while an in-app close (arrow, Esc, swipe) pops
	 * the entry itself, so the next back leaves the page instead of walking a
	 * no-op step.
	 */
	let closed = false;

	function close() {
		if (closed) return;
		closed = true;
		onClose();
	}

	function closeAndPop() {
		close();
		history.back();
	}

	function onPopstate() {
		close();
	}

	$effect(() => {
		history.pushState({ ...history.state, article: true }, '');
		window.addEventListener('popstate', onPopstate);
		return () => window.removeEventListener('popstate', onPopstate);
	});

	function blockTag(block: BodyBlock): string {
		if (block.kind === 'heading') return `h${Math.min(4, Math.max(2, block.level ?? 2))}`;
		if (block.kind === 'quote') return 'blockquote';
		return 'p';
	}

	function scrollToMark(id: string) {
		const mark = article?.querySelector(`[data-mark-id="${id}"]`);
		mark?.scrollIntoView({ behavior: 'smooth', block: 'center' });
	}
</script>

<svelte:window onkeydown={onKeydown} />

<div
	class="article-surface"
	bind:this={surface}
	data-theme={theme}
	data-font={font}
	style="--article-size: {textSize}px"
	role="dialog"
	tabindex="-1"
	aria-modal="true"
	aria-label={item.title ?? 'Full article'}
	onscroll={() => (pending = null)}
	onkeydown={keyOnBlock}
	onwheel={onWheel}
>
	<header class="article-bar">
		<button type="button" class="back" bind:this={backButton} onclick={closeAndPop} aria-label={backLabel === 'Paper' ? 'Return to the paper' : `Return to ${backLabel.toLowerCase()}`}>
			<svg viewBox="0 0 18 18" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.5">
				<path d="M10.8 3.6 5.4 9l5.4 5.4M5.9 9H16" />
			</svg>
			<span>{backLabel}</span>
		</button>
		<span class="bar-title">{item.title ?? 'Full article'}</span>
		<span class="bar-space"></span>
		{@render headerTools?.(closeAndPop)}
		<button
			type="button"
			class="bar-button notes-toggle"
			aria-expanded={notesOpen}
			aria-controls="article-notes"
			onclick={() => {
				notesOpen = !notesOpen;
				if (!notesOpen) pendingNote = null;
				else setTimeout(() => noteField?.focus(), 0);
			}}
		>
			Notes
			<span class="count" aria-label="{marks.length} marks">{marks.length}</span>
		</button>
		<button
			type="button"
			class="bar-button aa"
			aria-expanded={appearanceOpen}
			aria-label="Reading appearance"
			title="Reading appearance"
			onclick={() => (appearanceOpen = !appearanceOpen)}
		>
			Aa
		</button>
	</header>

	{#if appearanceOpen}
		<button type="button" class="popover-scrim" tabindex="-1" aria-label="Close appearance settings" onclick={() => (appearanceOpen = false)}></button>
		<div class="appearance" role="dialog" aria-label="Reading appearance">
			<p class="caption">Background</p>
			<div class="swatches" role="group" aria-label="Reader background">
				{#each [{ value: 'light', label: 'Light' }, { value: 'sepia', label: 'Sepia' }, { value: 'night', label: 'Night' }] as option (option.value)}
					<button
						type="button"
						class="swatch {option.value}"
						aria-pressed={theme === option.value}
						aria-label={option.label}
						title={option.label}
						onclick={() => onTheme(option.value as ArticleTheme)}
					></button>
				{/each}
			</div>
			<p class="caption">Type</p>
			<div class="type-row">
				<div class="font-segmented" role="group" aria-label="Article font">
					<button type="button" aria-pressed={font === 'serif'} onclick={() => onFont('serif')}>Serif</button>
					<button type="button" aria-pressed={font === 'sans'} onclick={() => onFont('sans')}>Sans</button>
				</div>
				<div class="size-controls" role="group" aria-label="Article text size">
					<button type="button" aria-label="Smaller article text" onclick={() => onTextSize(-1)}>A−</button>
					<button type="button" aria-label="Larger article text" onclick={() => onTextSize(1)}>A+</button>
				</div>
			</div>
		</div>
	{/if}

	<div class="article-layout" class:notes-open={notesOpen}>
		<article class="reading" bind:this={article}>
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
			</p>

			<div class="body">
				{#each item.body ?? [] as block, index (index)}
					{#if isHidden(index)}
						<!-- An ad or a promo tail: the paper never printed it, and neither does the reader. -->
					{:else if isMarkable(block)}
						{@const content = 'text' in block ? block.text : ''}
						<svelte:element
							this={blockTag(block)}
							class="block {block.kind}"
							data-block-index={index}
							tabindex="0"
							aria-keyshortcuts="H N"
						>
							{#each segmentBlock(content, marksFor(index)) as segment (segment.markId ?? `${index}:${segment.text}`)}
								{#if segment.markId}
									<mark data-mark-id={segment.markId} data-colour={segment.colour}>{segment.text}</mark>
								{:else}
									{segment.text}
								{/if}
							{/each}
						</svelte:element>
					{:else if block.kind === 'list'}
						<svelte:element this={block.ordered ? 'ol' : 'ul'} class="block list">
							{#each block.items as entry (entry)}<li>{entry}</li>{/each}
						</svelte:element>
					{:else if block.kind === 'code'}
						<pre class="block code"><code>{block.text}</code></pre>
					{:else if block.kind === 'image'}
						<figure class="block media">
							<Media image={{ url: block.url, alt: block.alt ?? '' }} ratio="" />
						</figure>
					{/if}
				{/each}
			</div>

			<p class="end" aria-hidden="true">— End of article —</p>
		</article>

		{#if notesOpen}
			<aside class="notes" id="article-notes" aria-label="Highlights and notes">
				<div class="notes-head">
					<div>
						<p class="notes-kicker">Your reading</p>
						<h2>Notes <span>{marks.length}</span></h2>
					</div>
					<button type="button" class="close-notes" aria-label="Close notes" onclick={() => (notesOpen = false)}>×</button>
				</div>

				{#if pendingNote}
					<form
						class="note-form"
						onsubmit={(event) => {
							event.preventDefault();
							void savePendingNote();
						}}
					>
						<blockquote>{pendingNote.quote}</blockquote>
						<label for="new-note">Add a thought</label>
						<textarea
							id="new-note"
							bind:this={noteField}
							bind:value={noteText}
							placeholder="What would you like to remember?"
							rows="3"
						></textarea>
						<div class="note-actions">
							<button type="button" class="quiet" onclick={cancelPendingNote}>Cancel</button>
							<button type="submit" class="solid">Save note</button>
						</div>
					</form>
				{/if}

				{#if marks.length === 0 && !pendingNote}
					<div class="empty">
						<p class="empty-title">Nothing marked yet</p>
						<p>Select a passage to highlight it or add a note. Only you can see your marks.</p>
					</div>
				{/if}

				{#each marks as mark (mark.id)}
					<article class="note">
						<button type="button" class="quote" onclick={() => scrollToMark(mark.id)}>
							{mark.quote}
						</button>
						{#if mark.note && editingId !== mark.id}
							<p class="note-text">{mark.note}</p>
						{/if}
						{#if editingId === mark.id}
							<textarea bind:value={editText} rows="3" aria-label="Edit note"></textarea>
							<div class="note-actions">
								<button type="button" class="quiet" onclick={() => (editingId = null)}>Cancel</button>
								<button type="button" class="solid" onclick={() => void saveEdit(mark.id)}>Save</button>
							</div>
						{:else}
							<div class="note-actions">
								<button type="button" class="quiet" onclick={() => beginEdit(mark)}>
									{mark.note ? 'Edit note' : 'Add note'}
								</button>
								<button type="button" class="danger" onclick={() => void remove(mark.id)}>Remove</button>
							</div>
						{/if}
					</article>
				{/each}

				<p class="notes-foot">Marks are private and stay with this article version.</p>
			</aside>
		{/if}
	</div>

	{#if pending}
		<div class="selection-menu" style="left: {pending.x}px; top: {pending.y}px" role="toolbar" aria-label="Selected passage">
			<button type="button" class="mark-button" onclick={() => void highlightSelected()}>
				<span class="mark-dot" aria-hidden="true"></span>Highlight
			</button>
			<button type="button" onclick={noteSelected}>Add note</button>
		</div>
	{/if}

	<p class="sr-status" role="status" aria-live="polite">{status}</p>
</div>

<style>
	.article-surface {
		--r-bg: #fbfaf7;
		--r-fg: #211e19;
		--r-muted: #6f665a;
		--r-line: #ded7c8;
		--r-bar: rgb(251 250 247 / 0.88);
		--r-panel: #f3eee3;
		--r-note: #fffdf8;
		--r-accent: #a2702a;
		--r-mark: #f5e1a7;
		--r-mark-2: #ecd39a;
		--r-soft: rgb(33 30 25 / 0.05);
		position: fixed;
		inset: 0;
		z-index: 80;
		overflow-y: auto;
		overscroll-behavior: contain;
		background: var(--r-bg);
		color: var(--r-fg);
		font-family: 'Source Serif 4', Georgia, 'Times New Roman', serif;
		-webkit-font-smoothing: antialiased;
	}
	.article-surface[data-theme='sepia'] {
		--r-bg: #f3e7cf;
		--r-fg: #33291a;
		--r-muted: #7a6a4f;
		--r-line: #d8c6a5;
		--r-bar: rgb(243 231 207 / 0.9);
		--r-panel: #eee1c6;
		--r-note: #f8efdb;
		--r-accent: #96681f;
		--r-mark: #e9cf94;
		--r-mark-2: #dcc191;
		--r-soft: rgb(51 41 26 / 0.06);
	}
	.article-surface[data-theme='night'] {
		--r-bg: #1c1a17;
		--r-fg: #e9e0ce;
		--r-muted: #a89a82;
		--r-line: #3a352c;
		--r-bar: rgb(28 26 23 / 0.9);
		--r-panel: #23201c;
		--r-note: #282521;
		--r-accent: #d0a35a;
		--r-mark: #5a4a22;
		--r-mark-2: #4a3d1d;
		--r-soft: rgb(255 255 255 / 0.06);
	}
	.article-surface[data-font='sans'] {
		font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
	}

	.article-bar {
		position: sticky;
		top: 0;
		z-index: 6;
		display: flex;
		align-items: center;
		gap: 10px;
		min-height: 56px;
		padding: 0 max(14px, calc((100vw - 1120px) / 2));
		background: var(--r-bar);
		border-bottom: 1px solid var(--r-line);
		backdrop-filter: blur(20px) saturate(1.25);
		-webkit-backdrop-filter: blur(20px) saturate(1.25);
		font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
	}
	.back,
	.bar-button {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		height: 32px;
		padding: 0 11px;
		border: 1px solid var(--r-line);
		border-radius: 8px;
		background: transparent;
		color: var(--r-fg);
		font: 500 12px/1 system-ui, -apple-system, sans-serif;
		cursor: pointer;
		white-space: nowrap;
	}
	.back:hover,
	.bar-button:hover,
	.bar-button[aria-expanded='true'] {
		background: var(--r-soft);
	}
	.back svg {
		width: 16px;
		height: 16px;
	}
	.bar-title {
		min-width: 0;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
		color: var(--r-muted);
		font: 500 12px/1 system-ui, -apple-system, sans-serif;
	}
	.bar-space {
		flex: 1;
	}
	.count {
		display: inline-grid;
		place-items: center;
		min-width: 17px;
		height: 17px;
		padding: 0 4px;
		border-radius: 99px;
		background: var(--r-soft);
		color: var(--r-muted);
		font-size: 10px;
		font-variant-numeric: tabular-nums;
	}
	.aa {
		font-family: 'Source Serif 4', Georgia, serif;
		font-size: 14px;
	}

	.popover-scrim {
		position: fixed;
		inset: 0;
		z-index: 5;
		border: 0;
		padding: 0;
		background: transparent;
	}
	.appearance {
		position: fixed;
		z-index: 8;
		top: 66px;
		right: max(14px, calc((100vw - 1120px) / 2));
		width: 258px;
		padding: 14px;
		border-radius: 14px;
		border: 1px solid var(--r-line);
		background: var(--r-panel);
		color: var(--r-fg);
		box-shadow:
			0 20px 50px rgb(0 0 0 / 0.22),
			0 2px 6px rgb(0 0 0 / 0.1);
		font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
		backdrop-filter: blur(20px);
	}
	.caption {
		margin: 0 0 8px;
		color: var(--r-muted);
		font-size: 10px;
		font-weight: 650;
		letter-spacing: 0.12em;
		text-transform: uppercase;
	}
	.caption + .caption {
		margin-top: 15px;
	}
	.swatches {
		display: flex;
		gap: 10px;
		margin-bottom: 4px;
	}
	.swatch {
		width: 34px;
		height: 34px;
		padding: 0;
		border-radius: 50%;
		border: 1px solid var(--r-line);
		cursor: pointer;
		background-clip: padding-box;
	}
	.swatch.light {
		background: #fbfaf7;
	}
	.swatch.sepia {
		background: #f3e7cf;
	}
	.swatch.night {
		background: #1c1a17;
	}
	.swatch[aria-pressed='true'] {
		box-shadow:
			0 0 0 2px var(--r-accent),
			0 1px 4px rgb(0 0 0 / 0.2);
	}
	.type-row {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 8px;
	}
	.font-segmented,
	.size-controls {
		display: flex;
		padding: 2px;
		border-radius: 8px;
		border: 1px solid var(--r-line);
		background: var(--r-bg);
	}
	.font-segmented button,
	.size-controls button {
		height: 28px;
		padding: 0 9px;
		border: 0;
		border-radius: 6px;
		background: transparent;
		color: var(--r-muted);
		font: 500 11.5px/1 system-ui, -apple-system, sans-serif;
		cursor: pointer;
	}
	.font-segmented button[aria-pressed='true'] {
		background: var(--r-fg);
		color: var(--r-bg);
	}
	.size-controls button {
		font-family: 'Source Serif 4', Georgia, serif;
		font-size: 13px;
	}
	.size-controls button:hover {
		background: var(--r-soft);
		color: var(--r-fg);
	}

	.article-layout {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
	}
	.article-layout.notes-open {
		grid-template-columns: minmax(0, 1fr) 350px;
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
	.article-surface[data-font='sans'] h1 {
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
	.article-surface[data-theme='night'] .body mark[data-colour='sky'],
	.article-surface[data-theme='night'] .body mark[data-colour='rose'],
	.article-surface[data-theme='night'] .body mark[data-colour='sage'] {
		color: #1c1a17;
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

	.selection-menu {
		position: fixed;
		z-index: 9;
		display: flex;
		gap: 4px;
		padding: 5px;
		border-radius: 10px;
		border: 1px solid var(--r-line);
		background: var(--r-note);
		box-shadow:
			0 14px 36px rgb(20 15 10 / 0.26),
			0 2px 6px rgb(20 15 10 / 0.12);
		transform: translate(-50%, -100%);
		font-family: system-ui, -apple-system, sans-serif;
	}
	.selection-menu button {
		display: inline-flex;
		align-items: center;
		gap: 5px;
		height: 28px;
		padding: 0 9px;
		border: 0;
		border-radius: 7px;
		background: transparent;
		color: var(--r-fg);
		font: 500 12px/1 system-ui, -apple-system, sans-serif;
		cursor: pointer;
	}
	.selection-menu button:hover {
		background: var(--r-soft);
	}
	.mark-button {
		background: var(--r-mark) !important;
	}
	.mark-dot {
		width: 7px;
		height: 7px;
		border-radius: 2px;
		background: var(--r-accent);
	}

	.notes {
		position: sticky;
		top: 56px;
		align-self: start;
		height: calc(100vh - 56px);
		overflow-y: auto;
		padding: 24px 20px 40px;
		border-left: 1px solid var(--r-line);
		background: var(--r-panel);
		font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
	}
	.notes-head {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 10px;
		margin-bottom: 18px;
	}
	.notes-kicker {
		margin: 0 0 3px;
		color: var(--r-muted);
		font-size: 9.5px;
		font-weight: 650;
		letter-spacing: 0.16em;
		text-transform: uppercase;
	}
	.notes h2 {
		margin: 0;
		font-size: 20px;
		font-weight: 550;
		letter-spacing: -0.015em;
	}
	.notes h2 span {
		margin-left: 4px;
		color: var(--r-muted);
		font-size: 13px;
		font-weight: 500;
	}
	.close-notes {
		width: 28px;
		height: 28px;
		border: 0;
		border-radius: 7px;
		background: transparent;
		color: var(--r-muted);
		font-size: 20px;
		line-height: 1;
		cursor: pointer;
	}
	.close-notes:hover {
		background: var(--r-soft);
		color: var(--r-fg);
	}
	.empty {
		margin: 30px 0;
		padding: 18px;
		border-radius: 12px;
		background: var(--r-note);
		color: var(--r-muted);
		font-size: 12px;
		line-height: 1.55;
	}
	.empty-title {
		margin: 0 0 4px;
		color: var(--r-fg);
		font-size: 13px;
		font-weight: 600;
	}
	.empty p:last-child {
		margin: 0;
	}
	.note-form {
		margin-bottom: 18px;
		padding: 14px;
		border-radius: 12px;
		border: 1px solid var(--r-line);
		background: var(--r-note);
	}
	.note-form blockquote {
		margin: 0 0 12px;
		padding-left: 10px;
		border-left: 2px solid var(--r-accent);
		color: var(--r-fg);
		font-family: 'Source Serif 4', Georgia, serif;
		font-size: 14px;
		font-style: italic;
		line-height: 1.5;
	}
	.note-form label {
		display: block;
		margin-bottom: 6px;
		color: var(--r-muted);
		font-size: 11px;
		font-weight: 550;
	}
	.note-form textarea,
	.note textarea {
		display: block;
		width: 100%;
		min-height: 76px;
		margin: 0 0 10px;
		padding: 9px 10px;
		border: 1px solid var(--r-line);
		border-radius: 8px;
		background: var(--r-bg);
		color: var(--r-fg);
		font: 13px/1.5 system-ui, -apple-system, sans-serif;
		resize: vertical;
	}
	.note {
		margin: 0 0 10px;
		padding: 12px;
		border-radius: 12px;
		border-left: 3px solid var(--r-accent);
		background: var(--r-note);
	}
	.quote {
		display: block;
		width: 100%;
		margin: 0 0 7px;
		padding: 0;
		border: 0;
		background: none;
		color: var(--r-fg);
		font: italic 14px/1.45 'Source Serif 4', Georgia, serif;
		text-align: left;
		cursor: pointer;
	}
	.quote:hover {
		text-decoration: underline;
		text-underline-offset: 2px;
	}
	.note-text {
		margin: 0 0 9px;
		color: var(--r-fg);
		font-size: 12.5px;
		line-height: 1.5;
	}
	.note-actions {
		display: flex;
		justify-content: flex-end;
		gap: 6px;
	}
	.note-actions button {
		height: 27px;
		padding: 0 9px;
		border-radius: 7px;
		font: 500 11px/1 system-ui, -apple-system, sans-serif;
		cursor: pointer;
	}
	.note-actions .quiet {
		border: 1px solid var(--r-line);
		background: transparent;
		color: var(--r-fg);
	}
	.note-actions .quiet:hover {
		background: var(--r-soft);
	}
	.note-actions .solid {
		border: 1px solid transparent;
		background: var(--r-fg);
		color: var(--r-bg);
	}
	.note-actions .danger {
		border: 1px solid transparent;
		background: transparent;
		color: #b4573f;
	}
	.note-actions .danger:hover {
		background: rgb(180 87 63 / 0.1);
	}
	.notes-foot {
		margin: 22px 0 0;
		padding-top: 12px;
		border-top: 1px solid var(--r-line);
		color: var(--r-muted);
		font-size: 9.5px;
		line-height: 1.45;
	}
	.sr-status {
		position: absolute;
		width: 1px;
		height: 1px;
		overflow: hidden;
		clip-path: inset(50%);
	}
	.article-surface :focus-visible {
		outline: 2px solid var(--r-accent);
		outline-offset: 3px;
	}
	@media (max-width: 1000px) {
		.article-layout.notes-open {
			grid-template-columns: minmax(0, 1fr);
		}
		.notes {
			position: fixed;
			z-index: 5;
			top: auto;
			left: 0;
			right: 0;
			bottom: 0;
			height: auto;
			max-height: 62vh;
			padding: 18px 18px 28px;
			border-left: 0;
			border-top: 1px solid var(--r-line);
			border-radius: 18px 18px 0 0;
			box-shadow: 0 -16px 44px rgb(20 15 10 / 0.2);
		}
		.notes::before {
			content: '';
			display: block;
			width: 36px;
			height: 4px;
			margin: -6px auto 14px;
			border-radius: 99px;
			background: var(--r-line);
		}
	}
	@media (max-width: 640px) {
		.article-bar {
			min-height: 52px;
			padding: 0 10px;
			gap: 6px;
		}
		.bar-title {
			display: none;
		}
		.back,
		.bar-button {
			padding: 0 9px;
		}
		.reading {
			padding: 38px 20px 120px;
		}
		h1 {
			font-size: 2rem;
		}
		.body {
			font-size: calc(var(--article-size, 19px) - 1px);
		}
		.appearance {
			right: 10px;
			width: min(258px, calc(100vw - 20px));
		}
	}
	@media (prefers-reduced-motion: reduce) {
		.quote {
			scroll-behavior: auto;
		}
	}
</style>
