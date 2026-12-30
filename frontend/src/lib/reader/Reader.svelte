<script lang="ts">
	/**
	 * The reader (docs/reader.md).
	 *
	 * One camera over the frozen page grid. The server-rendered edition below is
	 * the base layer: it is what a reader gets with JavaScript off, in print and
	 * in a screen reader. The camera replaces it only once it can measure, so the
	 * paper never depends on this script.
	 *
	 * This component is the view: it owns the DOM, the lifecycle and the event
	 * wiring. The state and the commands it calls live in `state.svelte.ts`,
	 * `commands/` and `input.ts`.
	 */
	import { onMount, setContext, untrack } from 'svelte';
	import { replaceState } from '$app/navigation';
	import { warmRoute } from '../nav/preload';
	import type { EditionPageData } from '../layout/types';
	import { stampHeaderOf } from '../layout/editionStamp';
	import { labHref } from '../layout/replayLab';
	import EditionPage from '../layout/EditionPage.svelte';
	import ReaderModalArticle from './ReaderModalArticle.svelte';
	import FrameNotice from './FrameNotice.svelte';
	import ReaderPrint from './ReaderPrint.svelte';
	import ReaderFallback from './ReaderFallback.svelte';
	import { readReadingContext, writeReadingContext } from '../notes/readingContext';
	import { loadSource } from '../api/itemVersions';
	import { planKeyOfPage } from '../curated/reader';
	import { PRINTED_PASSAGE_CONTEXT, resolvePrintedPassage, type PassageTarget } from './printedPassage';
	import { PAPER_TONE_CONTEXT } from './paperTone';
	import MagazineBook from './MagazineBook.svelte';
	import SheetGallery from './SheetGallery.svelte';
	import ReaderBar from './ReaderBar.svelte';
	import ReaderSettingsPanel from './ReaderSettings.svelte';
	import ReaderChrome from './ReaderChrome.svelte';
	import ReaderHero from './ReaderHero.svelte';
	import PageSlide from './PageSlide.svelte';
	import { ReaderState } from './state.svelte';
	import ReadMeasure from './ReadMeasure.svelte';
	import type { ReaderPrefsPayload } from './settings';
	import { clampCamera, isMagnified } from './camera';
	import { land, openAtDefault, setCamera } from './commands/camera';
	import {
		cancelPreview,
		chooseMode,
		jumpTo,
		onGallery,
		openFromCover,
		returnJump,
		toggleZoomAt,
		zoom
	} from './commands/navigate';
	import { onArticleClick, onKey, onPointerDown, onPointerMove, onPointerUp, onWheel } from './input';
	interface Props {
		data: EditionPageData;
		prefs?: ReaderPrefsPayload | null;
	}

	let { data, prefs = null }: Props = $props();

	const reader = untrack(() => new ReaderState(data, prefs));
	setContext(PRINTED_PASSAGE_CONTEXT, () => reader.printedPassage);
	setContext(PAPER_TONE_CONTEXT, () => reader.view.paper);
	let measureHost = $state<HTMLDivElement | null>(null);
	const readyKeys = $derived(
		reader.mode === 'newspaper' && reader.stop === 'group'
			? reader.desk.groups
					.slice(Math.max(0, reader.gi - 1), reader.gi + 2)
					.flatMap((group) => group.keys)
			: []
	);
	const narrowOverview = $derived(
		reader.narrow && reader.stop === 'shelf' && reader.mode !== 'magazine'
	);


	const notebookHref = '/notes';

	onMount(() => {
		const media = window.matchMedia('(prefers-reduced-motion: reduce)');
		const onSystemMotion = (event: MediaQueryListEvent) => (reader.systemStill = event.matches);
		media.addEventListener('change', onSystemMotion);
		reader.load(media, measureHost?.clientWidth ?? 0);
		const url = new URL(location.href);
		if (url.searchParams.get('resumeReading') === '1') {
			url.searchParams.delete('resumeReading');
			void replaceState(url, history.state);
			try {
				const context = readReadingContext(sessionStorage);
				const item = context?.path === location.pathname
					? reader.edition.items.find((entry) => entry.itemVersionId === context.versionId && entry.itemId === context.itemId)
					: undefined;
				if (context && item && item.itemVersionId) {
					if (!context.passage || context.versionId !== item.itemVersionId) {
						void reader.openArticle(item);
					} else {
						const target: PassageTarget = {
							versionId: context.versionId,
							blockIndex: context.passage.blockIndex,
							startOffset: context.passage.startOffset,
							endOffset: context.passage.endOffset
						};
						void (async () => {
							await reader.planRead;
							let body = item.body;
							if (!body?.length) {
								const loaded = await loadSource({ kind: 'version', id: item.itemVersionId!, title: item.title ?? 'Saved article' });
								if (loaded && loaded.id === item.itemVersionId) body = loaded.item.body;
							}
							const resolved = resolvePrintedPassage(reader.plan, reader.edition.items, target, body);
							if (resolved.status === 'exact') {
								reader.printedPassage = resolved;
								jumpTo(reader, planKeyOfPage(resolved.pageN), true);
								reader.flash('Kept passage');
							} else {
								const opening = reader.openArticle(item);
								reader.returnNotice = "The printed location isn't available in this edition. Opened the exact article.";
								reader.returnPassage = target;
								await opening;
							}
						})();
					}
				}
			} catch {}
		}
		warmRoute(notebookHref);
		return () => {
			media.removeEventListener('change', onSystemMotion);
			reader.stopMotion();
			reader.cancelFrameRequests();
		};
	});

	$effect(() => {
		const passage = reader.printedPassage;
		if (!passage || !reader.host) return;
		const key = planKeyOfPage(passage.pageN);
		let tries = 0;
		const focus = () => {
			if (reader.printedPassage !== passage) return;
			const target = reader.host?.querySelector<HTMLElement>(`.curated-sheet[data-sheet="${key}"] .printed-passage`);
			if (target) {
				target.focus({ preventScroll: true });
				return;
			}
			if (tries++ < 8) requestAnimationFrame(focus);
		};
		requestAnimationFrame(focus);
	});

	$effect(() => {
		void reader.gi;
		void reader.cover;
		void reader.stop;
		reader.remember();
	});

	$effect(() => {
		const width = reader.viewport.w;
		const height = reader.viewport.h;
		if (width === 0 || height === 0) return;
		if (!reader.mounted || reader.pages.length === 0 || reader.grid === null) return;
		untrackReader(() => {
			if (!reader.interacted) {
				openAtDefault(reader);
				return;
			}
			if (reader.flip) return;
			if (isMagnified(reader.cam, reader.frameCurrent())) {
				setCamera(
					reader,
					clampCamera(reader.cam, reader.currentBox(), reader.viewport, { x: 24, y: 24 }),
					false
				);
			} else {
				land(reader, false);
			}
		});
	});

	$effect(() => {
		void reader.plan;
		const host = reader.host;
		if (!host) return;
		untrackReader(() => {
			if (reader.mounted && reader.pages.length > 0) land(reader, reader.interacted, 1, true);
		});
	});

	$effect(() => {
		void reader.mode;
		untrackReader(() => {
			reader.edgeIntent = null;
			reader.edgeHint = null;
			reader.pull = { x: 0, y: 0 };
			reader.wheelRun = null;
		});
	});

	function untrackReader(run: () => void) {
		untrack(run);
	}
</script>

<svelte:window onkeydown={(event) => onKey(reader, event)} />
<div class="measure-host" bind:this={measureHost} aria-hidden="true"></div>
<FrameNotice notice={reader.openItem ? null : (reader.frameNotice ?? reader.printNotice)} pending={!!reader.pendingFrame}
 onSwitch={() => { reader.switchFrameFromStart(); land(reader, false); }}
 onRetry={() => void reader.selectFrame(measureHost?.clientWidth ?? 0, true)} />

{#if reader.openItem}
 <ReaderModalArticle {reader} {notebookHref} />
{:else if !reader.mounted || reader.plan === null}
	<ReaderFallback {data} />
{:else if reader.pages.length === 0}
	<div class="empty-edition"><EditionPage {...data} /></div>
{:else}
	<div
		class="reader-surface"
		data-paper={reader.view.paper}
		data-mode={reader.mode}
		data-motion={reader.reduced ? 'reduce' : 'full'}
		style={reader.style}
	>
		<div class="bar-host" bind:clientHeight={reader.barHeight}>
			<ReaderBar
				paperName={reader.edition.paperName}
				mode={reader.mode}
				rangeLabel={reader.rangeLabel}
				pageKeys={reader.pages.map((page) => page.key)}
				activeKeys={reader.activeKeys}
				scaleLabel={reader.scaleLabel}
				canZoomOut={reader.canZoomOut()}
				canZoomIn={reader.canZoomIn()}
				galleryOpen={reader.gallery}
				settingsOpen={reader.settingsOpen}
				returnLabel={reader.returnTo?.label ?? null}
				onMode={(mode) => void chooseMode(reader, mode)}
				onJump={(key) => jumpTo(reader, key)}
				onGallery={() => onGallery(reader)}
				onZoom={(direction) => zoom(reader, direction)}
				onSettings={() => (reader.settingsOpen = !reader.settingsOpen)}
				notebookHref={notebookHref}
				onNotebook={() => { try { writeReadingContext(sessionStorage, { path: location.pathname, itemId: '', versionId: '' }); } catch { /* Storage is optional. */ } }}
				onReturn={() => returnJump(reader)}
			/>
		</div>

		<ReaderSettingsPanel
			settings={reader.settings}
			view={reader.view}
			isDefault={reader.isDefault}
			open={reader.settingsOpen}
			saveState={reader.saveState}
			onPaper={(paper) => reader.setPaper(paper)}
			onDefaultZoom={(zoomLevel) => reader.setDefaultZoom(zoomLevel)}
			onMotion={(motion) => reader.setMotion(motion)}
			onSave={() => void reader.saveDefault()}
			onReset={() => {
				reader.settings = { ...reader.saved };
				reader.stop = 'group';
				reader.cover = false;
				reader.gi = Math.min(reader.gi, Math.max(0, reader.desk.groups.length - 1));
				land(reader, false);
			}}
			onClose={() => reader.closeSettings()}
		/>

		<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions (delegated clicks come from native article buttons) -->
		<div
			class="stage"
			bind:this={reader.host}
			inert={narrowOverview}
			aria-hidden={narrowOverview ? 'true' : undefined}
			style="top: {reader.barHeight}px;"
			onclick={(event) => onArticleClick(reader, event)}
			onpointerdown={(event) => onPointerDown(reader, event)}
			onpointermove={(event) => onPointerMove(reader, event)}
			onpointerup={(event) => onPointerUp(reader, event)}
			onpointercancel={() => {
				reader.drag = null;
				if (reader.flipPreview === 'drag') cancelPreview(reader);
				reader.clearPull();
			}}
			onwheel={(event) => onWheel(reader, event)}
			ondblclick={(event) => {
				event.preventDefault();
				const rect = reader.host?.getBoundingClientRect();
				toggleZoomAt(
					reader,
					event.clientX - (rect?.left ?? 0),
					event.clientY - (rect?.top ?? 0)
				);
			}}
			role="application"
			aria-label="The paper"
			tabindex="-1"
		>
			<div
				class="world"
				class:is-sliding={reader.slide !== null}
				class:smooth={reader.animating || reader.pullSettling}
				class:is-zoom={reader.zoomMove}
				class:is-veiled={reader.hero !== null}
				style="transform: translate3d({reader.cam.x + reader.pull.x}px, {reader.cam.y +
					reader.pull.y}px, 0) scale({reader.cam.s});
					--motion-zoom: {reader.zoomMs}ms;"
			>
				{#if reader.mode === 'magazine'}
					<MagazineBook
						flip={reader.flip}
						cover={reader.cover}
						narrow={reader.narrow}
						pageSize={reader.pageSize}
						book={reader.spreadBox(reader.cover ? 0 : reader.gi)}
						spread={reader.cover ? [null, null] : reader.spreadPages(reader.gi)}
						edition={reader.edition}
						pages={reader.pages}
						grid={reader.gridBox}
						targetKey={reader.targetKey}
						onOpen={(index, el) => openFromCover(reader, index, el)}
					/>
				{:else}
					<SheetGallery
						sheets={reader.desk.sheets}
						pages={reader.pages}
						pageIndex={(key) => reader.pageIndexOf(key)}
						edition={reader.edition}
						grid={reader.gridBox}
						focus={reader.mode === 'newspaper' && reader.stop === 'group'}
						activeKeys={reader.activeKeys}
						{readyKeys}
						gallery={reader.stop === 'shelf'}
						glide={reader.glide}
						labelVisible={reader.stop === 'shelf'}
						labelScale={reader.stop === 'shelf' ? Math.min(2.4, 1 / reader.cam.s) : 1}
						targetKey={reader.targetKey}
						sectionTitles={reader.sectionTitles}
					/>
				{/if}
			</div>

			{#if reader.slide}
				<PageSlide
					slide={reader.slide}
					sheets={reader.desk.sheets}
					pages={reader.pages}
					pageIndex={(key) => reader.pageIndexOf(key)}
					edition={reader.edition}
					grid={reader.gridBox}
					sectionTitles={reader.sectionTitles}
				/>
			{/if}

			{#if reader.hero}
				<ReaderHero
					flight={reader.hero}
					pages={reader.pages}
					edition={reader.edition}
					pageSize={reader.pageSize}
					grid={reader.gridBox}
					narrow={reader.narrow}
					sectionOf={(page) => reader.sectionOf(page)}
				/>
			{/if}
		</div>

		{#if narrowOverview}
			<nav class="narrow-overview" aria-label="All pages" style="top: {reader.barHeight}px;">
				<ol>
					{#each reader.pages as page (page.key)}
						{@const section = reader.sectionOf(page)}
						<li>
							<button
								type="button"
								class:is-current={reader.activeKeys.includes(page.key)}
								aria-current={reader.activeKeys.includes(page.key) ? 'page' : undefined}
								aria-label={`Open page ${page.key}${section ? `, ${section}` : ''}`}
								onclick={() => {
									jumpTo(reader, page.key);
									requestAnimationFrame(() => reader.host?.focus({ preventScroll: true }));
								}}
							>
								<span class="page-key">{page.key}</span>
								<span class="page-title">{section || 'Page'}</span>
							</button>
						</li>
					{/each}
				</ol>
			</nav>
		{/if}
	</div>

	<ReaderChrome
		edgeHint={reader.edgeHint}
		edgeSide={reader.edgeIntent?.dir === -1 ? 'left' : 'right'}
		flash={reader.flashMessage}
		help={reader.helpText}
		credits={reader.edition.credits ?? []}
		stamp={data.editionStamp ?? null}
		header={stampHeaderOf(data.edition)}
		replayHref={labHref(data.slug, data.edition.number)}
	/>
{/if}
<ReaderPrint data={reader.source} printPlan={reader.printPlan} />
<ReadMeasure {reader} host={measureHost} />

<style>
 .measure-host { position: fixed; inset: 0; visibility: hidden; pointer-events: none; }
	.reader-surface {
		position: fixed;
		inset: 0;
		z-index: 40;
		overflow: hidden;
		background: var(--reader-desk);
		color: var(--paper);
		user-select: none;
		font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
	}
	.bar-host {
		position: fixed;
		top: 0;
		left: 0;
		right: 0;
		z-index: 45;
	}
	.stage {
		position: absolute;
		left: 0;
		right: 0;
		bottom: 0;
		overflow: hidden;
		touch-action: none;
		cursor: grab;
		background:
			radial-gradient(120% 90% at 50% 0%, rgb(255 255 255 / 0.035), transparent 62%),
			var(--reader-desk);
	}
	.stage:active {
		cursor: grabbing;
	}
	.reader-surface[data-mode='magazine'] .stage {
		view-transition-name: magazine;
	}
	:global(html[data-vt-magazine] .magazine-book > .book-page.left) {
		view-transition-name: magazine-under;
	}
	:global(html[data-vt-magazine] .magazine-book > .book-page.right) {
		view-transition-name: magazine-leaf;
	}
	:global(html:is([data-vt-magazine='close-back'], [data-vt-magazine='open-forward']) .magazine-book:not(.is-cover):not(.is-single) > .book-page.left) {
		view-transition-name: magazine-leaf;
	}
	:global(html:is([data-vt-magazine='close-back'], [data-vt-magazine='open-forward']) .magazine-book:not(.is-cover):not(.is-single) > .book-page.right) {
		view-transition-name: magazine-under;
	}
	:global(html[data-vt-magazine='close-forward'] .magazine-book:not(.is-cover)) {
		view-transition-name: magazine-finished;
	}
	:global(html[data-vt-magazine='close-forward'] .magazine-book:not(.is-cover) > .book-page) {
		view-transition-name: none;
	}
	:global(html[data-vt-magazine] .book-spine) {
		visibility: hidden;
	}
	:global(html[data-vt-cover-zoom]::view-transition-group(*)) { z-index: 2; }
	:global(html[data-vt-cover-zoom]::view-transition-group(root)) { z-index: 0; }
	:global(::view-transition-group(magazine)) { z-index: 1; }
	:global(html[data-vt-cover-zoom]::view-transition-group(magazine)) { z-index: 1; }
	:global(html[data-vt-cover-zoom]:not([data-vt-reduce])::view-transition-old(*)) {
		animation-duration: calc(var(--vt-fade, 240ms) / 2);
	}
	:global(html[data-vt-cover-zoom]:not([data-vt-reduce])::view-transition-new(*)) {
		animation: none;
	}
	:global(::view-transition-group(magazine-under)) { z-index: 2; }
	:global(::view-transition-group(magazine-leaf)) { z-index: 3; }
	:global(::view-transition-group(magazine-finished)) { z-index: 4; }
	:global(html[data-vt-magazine]::view-transition-group(magazine-leaf)),
	:global(html[data-vt-magazine]::view-transition-group(magazine-under)) {
		width: var(--vt-paper-width);
		height: var(--vt-paper-height);
		transform-origin: 0 0;
		animation: none;
	}
	:global(::view-transition-old(magazine-finished)),
	:global(::view-transition-new(magazine-finished)) {
		animation: none;
	}
	:global(::view-transition-old(magazine-leaf)),
	:global(::view-transition-new(magazine-leaf)) {
		backface-visibility: hidden;
		animation: none;
	}
	:global(::view-transition) {
		pointer-events: none;
	}
	:global(::view-transition-group(magazine)),
	:global(::view-transition-old(magazine)),
	:global(::view-transition-new(magazine)) {
		animation: none;
	}
	:global(html[data-vt-magazine]::view-transition-old(root)) {
		display: none;
	}
	:global(html[data-vt-magazine]::view-transition-new(root)) {
		animation: none;
	}
	:global(::view-transition-old(*)),
	:global(::view-transition-new(*)) {
		mix-blend-mode: normal;
	}
	:global(::view-transition-group(*)) {
		animation-duration: var(--vt-duration, var(--motion-zoom));
		animation-timing-function: var(--vt-ease, var(--motion-zoom-ease));
	}
	:global(::view-transition-old(*)),
	:global(::view-transition-new(*)) {
		animation-duration: var(--vt-duration, var(--motion-zoom));
		animation-timing-function: var(--vt-ease, var(--motion-zoom-ease));
	}
	:global(html[data-vt-reduce]::view-transition-group(*)) {
		animation: none;
	}
	:global(html[data-vt-reduce]::view-transition-old(*)),
	:global(html[data-vt-reduce]::view-transition-new(*)) {
		animation-duration: var(--vt-fade, 240ms);
	}
	.narrow-overview {
		position: fixed;
		left: 0;
		right: 0;
		bottom: 0;
		z-index: 46;
		overflow-y: auto;
		overscroll-behavior: contain;
		touch-action: pan-y;
		padding: 12px 12px 24px;
		background: var(--reader-desk);
		color: #f4ecd9;
		font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
	}
	.narrow-overview ol {
		display: grid;
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 10px;
		max-width: 560px;
		margin: 0 auto;
		padding: 0;
		list-style: none;
	}
	.narrow-overview button {
		display: flex;
		flex-direction: column;
		align-items: flex-start;
		justify-content: center;
		gap: 4px;
		width: 100%;
		min-height: 64px;
		padding: 10px 12px;
		border: 1px solid rgb(244 236 217 / 0.16);
		border-radius: 10px;
		background: rgb(255 255 255 / 0.05);
		color: #f4ecd9;
		font-family: inherit;
		text-align: left;
		cursor: pointer;
	}
	.narrow-overview button:hover {
		background: rgb(244 236 217 / 0.12);
	}
	.narrow-overview button.is-current {
		border-color: #e3b978;
		background: rgb(227 185 120 / 0.16);
	}
	.narrow-overview button:focus-visible {
		outline: 2px solid #e3b978;
		outline-offset: 2px;
	}
	.narrow-overview .page-key {
		font-size: 18px;
		font-weight: 700;
		letter-spacing: 0.04em;
	}
	.narrow-overview .page-title {
		color: rgb(244 236 217 / 0.66);
		font-size: 12px;
	}
	.world {
		position: absolute;
		top: 0;
		left: 0;
		transform-origin: 0 0;
		will-change: transform;
		--camera-duration: var(--motion-move);
		--camera-ease: var(--motion-ease);
	}
	.world.smooth {
		transition: transform var(--camera-duration) var(--camera-ease);
	}
	.world.is-zoom {
		--camera-duration: var(--motion-zoom);
		--camera-ease: var(--motion-zoom-ease);
	}
	.world.is-sliding {
		visibility: hidden;
	}
	.world.is-veiled {
		visibility: hidden;
	}
	@media print {
		.reader-surface, .empty-edition {
			display: none !important;
		}
	}
</style>
