<script lang="ts">
	/**
	 * The reader (docs/reader-rebuild-design.md).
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
	import { onMount, untrack } from 'svelte';
	import { replaceState } from '$app/navigation';
	import { warmRoute } from '../nav/preload';
	import type { EditionPageData } from '../layout/types';
	import EditionPage from '../layout/EditionPage.svelte';
	import ReaderModalArticle from './ReaderModalArticle.svelte';
	import FrameNotice from './FrameNotice.svelte';
	import ReaderPrint from './ReaderPrint.svelte';
	import ReaderFallback from './ReaderFallback.svelte';
	import { readReadingContext, writeReadingContext } from '../notes/readingContext';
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
		followPage,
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
		/** The reader's saved settings from the database, when the read succeeded. */
		prefs?: ReaderPrefsPayload | null;
	}

	let { data, prefs = null }: Props = $props();

	// The payload is fixed for the life of the reader: one edition, one visit.
	const reader = untrack(() => new ReaderState(data, prefs));
	let measureHost: HTMLDivElement;
	const readyKeys = $derived(
		reader.mode === 'newspaper' && reader.stop === 'group'
			? reader.desk.groups
					.slice(Math.max(0, reader.gi - 1), reader.gi + 2)
					.flatMap((group) => group.keys)
			: []
	);

	// ---- lifecycle ----------------------------------------------------------

	/** The one place the notebook route is named. */
	const notebookHref = '/notes';

	onMount(() => {
		// The system's stillness preference is live: a reader who turns Reduce
		// Motion on in the OS should not have to reload the paper.
		const media = window.matchMedia('(prefers-reduced-motion: reduce)');
		const onSystemMotion = (event: MediaQueryListEvent) => (reader.systemStill = event.matches);
		media.addEventListener('change', onSystemMotion);
		reader.load(media, measureHost.clientWidth);
		try {
			const context = readReadingContext(sessionStorage);
			const url = new URL(location.href);
			if (url.searchParams.get('resumeReading') === '1') {
				if (context?.path === location.pathname) {
					const item = reader.edition.items.find((entry) => entry.itemVersionId === context.versionId && entry.itemId === context.itemId);
					if (item) void reader.openArticle(item);
				}
				// The return from the notebook is spent once it is read. Keep the edition's
				// address clean, or every reload of the paper reopens the article.
				url.searchParams.delete('resumeReading');
				void replaceState(url, history.state);
			}
		} catch { /* Storage is optional; return to the edition instead. */ }
		// The notebook is one click away and has its own route load; fetch its code
		// and data now so the switch is a paint, not a round trip.
		warmRoute(notebookHref);
		return () => {
			media.removeEventListener('change', onSystemMotion);
			reader.stopMotion();
			reader.cancelFrameRequests();
		};
	});

	// Remember the page as the reader moves, so the next visit resumes here.
	$effect(() => {
		void reader.gi;
		void reader.cover;
		void reader.stop;
		reader.remember();
	});

	$effect(() => {
		const element = measureHost;
		const bar = reader.barHeight;
		if (!element) return;
		const measure = () => {
			const page = reader.currentPageIndex();
			const w = element.clientWidth;
			// The bar is part of this effect: its height can change without a
			// window resize, and the camera frames the stage, not the whole screen.
			const h = element.clientHeight - bar;
			// The observer also fires when our box did not change. A fresh viewport
			// re-runs the fit effect, re-arms the move timer and leaves the world
			// smooth forever, so only a real change is a measurement.
			if (reader.viewport.w !== w || reader.viewport.h !== h) {
				reader.viewport = { w, h };
			}
			if (reader.mounted) {
				reader.gi = reader.groupFor(page);
				void reader.selectFrame(w);
			}
		};
		measure();
		const observer = new ResizeObserver(measure);
		observer.observe(element);
		return () => observer.disconnect();
	});

	// Fit on the first measurement and on a resize, never over a reader's zoom.
	$effect(() => {
		const width = reader.viewport.w;
		const height = reader.viewport.h;
		if (width === 0 || height === 0) return;
		if (!reader.mounted || reader.pages.length === 0 || reader.grid === null) return;
		// Read the rest untracked: only a measurement should re-fit, not every
		// camera or rung change the reader makes while it reads.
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

	// A replacement plan has different sheet coordinates. Recenter its current
	// story without discarding a zoom the reader already chose.
	$effect(() => {
		void reader.plan;
		const host = reader.host;
		if (!host) return;
		untrackReader(() => {
			if (reader.mounted && reader.pages.length > 0) land(reader, reader.interacted, 1, true);
		});
	});

	// Clear a queued turn and any transient input state when the mode changes.
	$effect(() => {
		void reader.mode;
		untrackReader(() => {
			reader.edgeIntent = null;
			reader.edgeHint = null;
			reader.pull = { x: 0, y: 0 };
			reader.wheelRun = null;
		});
	});

	/**
	 * Run a block without tracking the state it reads. An `$effect` in a
	 * component tracks every `$state` read inside it, and these two effects
	 * must fire on their own trigger only.
	 */
	function untrackReader(run: () => void) {
		untrack(run);
	}
</script>

<svelte:window onkeydown={(event) => onKey(reader, event)} />
<div class="measure-host" bind:this={measureHost} aria-hidden="true"></div>
<FrameNotice notice={reader.openItem ? null : (reader.frameNotice ?? reader.printNotice)} pending={!!reader.pendingFrame}
 onSwitch={() => { reader.switchFrameFromStart(); land(reader, false); }}
 onRetry={() => void reader.selectFrame(measureHost.clientWidth, true)} />

{#if reader.openItem}
 <ReaderModalArticle {reader} {notebookHref} />
{:else if reader.mounted && reader.pages.length === 0}
	<!-- An edition composed before schema 3 has no pages to lay out: the
	     reading-order edition is the only honest presentation. -->
	<div class="empty-edition"><EditionPage {...data} /></div>
{:else if !reader.mounted || (reader.grid === null && reader.plan === null)}
	<ReaderFallback {data} />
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
			onClose={() => (reader.settingsOpen = false)}
		/>

		<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions (delegated clicks come from native article buttons) -->
		<div
			class="stage"
			bind:this={reader.host}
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
						onFollow={(key) => followPage(reader, key)}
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
						onFollow={(key) => followPage(reader, key)}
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
					onFollow={(key) => followPage(reader, key)}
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
					onFollow={(key) => followPage(reader, key)}
				/>
			{/if}
		</div>
	</div>

	<!-- Where you are, what just happened, how to move, and the print output. -->
	<ReaderChrome
		edgeHint={reader.edgeHint}
		edgeSide={reader.edgeIntent?.dir === -1 ? 'left' : 'right'}
		flash={reader.flashMessage}
		help={reader.helpText}
	/>
{/if}
<ReaderPrint data={reader.source} printPlan={reader.printPlan} />
<!-- What the reader's own visit writes: the page dwell and "Not this one" in the paper. -->
<ReadMeasure {reader} />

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
	/* A turning cover is a frozen leaf, not a stage full of live thumbnails.
	   Its explicit geometry holds at the spine until the cover is fully shut;
	   only the second beat moves it into the middle. */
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
	/* The final spread leaves as one object, uncovering a separate cover.
	   Its pages must stay inside the book snapshot, not become sibling images. */
	:global(html[data-vt-magazine='close-forward'] .magazine-book:not(.is-cover)) {
		view-transition-name: magazine-finished;
	}
	:global(html[data-vt-magazine='close-forward'] .magazine-book:not(.is-cover) > .book-page) {
		view-transition-name: none;
	}
	:global(html[data-vt-magazine] .book-spine) {
		visibility: hidden;
	}
	/* Snapshot groups are siblings, not the book's original stacking tree.
	   Keep the hinged cover above the page beneath it throughout the turn. */
	/* Cover zoom's sheet images are siblings of the desk snapshot too. A
	   default auto layer puts every moving page behind the opaque desk. */
	:global(html[data-vt-cover-zoom]::view-transition-group(*)) { z-index: 2; }
	:global(html[data-vt-cover-zoom]::view-transition-group(root)) { z-index: 0; }
	:global(::view-transition-group(magazine)) { z-index: 1; }
	:global(html[data-vt-cover-zoom]::view-transition-group(magazine)) { z-index: 1; }
	/* Hand the low-resolution miniature to its crisp reading image early;
	   a full-flight crossfade doubles the type while the page grows. Geometry
	   still takes 600 ms. Reduced motion keeps its existing 240 ms dissolve. */
	:global(html[data-vt-cover-zoom]:not([data-vt-reduce])::view-transition-old(*)) {
		animation-duration: calc(var(--vt-fade, 240ms) / 2);
	}
	:global(html[data-vt-cover-zoom]:not([data-vt-reduce])::view-transition-new(*)) {
		animation: none;
	}
	:global(::view-transition-group(magazine-under)) { z-index: 2; }
	:global(::view-transition-group(magazine-leaf)) { z-index: 3; }
	:global(::view-transition-group(magazine-finished)) { z-index: 4; }
	/* Boundary paper is a fixed-size image. Native group geometry animates
	   width/height through layout; the owned scene uses transforms only. */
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
	/* The toolbar stays live; input can interrupt the snapshots. */
	:global(::view-transition) {
		pointer-events: none;
	}
	:global(::view-transition-group(magazine)),
	:global(::view-transition-old(magazine)),
	:global(::view-transition-new(magazine)) {
		animation: none;
	}
	/* The magazine scene shows the destination immediately; the gallery must
	   not, or the finished contact sheet flashes before the pages arrive. */
	:global(html[data-vt-magazine]::view-transition-old(root)) {
		display: none;
	}
	:global(html[data-vt-magazine]::view-transition-new(root)) {
		animation: none;
	}
	/* The default crossfade blends with plus-lighter, which brightens two
	   opaque paper sheets into a white flash. Keep the dissolve neutral. */
	:global(::view-transition-old(*)),
	:global(::view-transition-new(*)) {
		mix-blend-mode: normal;
	}
	/* Every sheet is named (SheetGallery), so Gecko snapshots each page where
	   it is and morphs it into its gallery slot: the Chrome move, on images.
	   The duration and curve come from the command that starts the scene. */
	:global(::view-transition-group(*)) {
		animation-duration: var(--vt-duration, var(--motion-zoom));
		animation-timing-function: var(--vt-ease, var(--motion-zoom-ease));
	}
	:global(::view-transition-old(*)),
	:global(::view-transition-new(*)) {
		animation-duration: var(--vt-duration, var(--motion-zoom));
		animation-timing-function: var(--vt-ease, var(--motion-zoom-ease));
	}
	/* Reduced motion: the pages arrive, only the dissolve moves. */
	:global(html[data-vt-reduce]::view-transition-group(*)) {
		animation: none;
	}
	:global(html[data-vt-reduce]::view-transition-old(*)),
	:global(html[data-vt-reduce]::view-transition-new(*)) {
		/* These pseudo-elements inherit from the document, where the reader's
		   --motion-* family does not exist. Read the beat the command sets. */
		animation-duration: var(--vt-fade, 240ms);
	}
	.world {
		position: absolute;
		top: 0;
		left: 0;
		transform-origin: 0 0;
		will-change: transform;
		/* The camera and its sheets consume one timing contract, including
		   pinch-driven gallery reflows. */
		--camera-duration: var(--motion-move);
		--camera-ease: var(--motion-ease);
	}
	.world.smooth {
		transition: transform var(--camera-duration) var(--camera-ease);
	}
	/* A pinch answers on its own beat: short for a zoom out, longer for the
	   long throw that opens a thumbnail into a page, and softer at the start
	   because the camera is travelling rather than swapping a page. */
	.world.is-zoom {
		--camera-duration: var(--motion-zoom);
		--camera-ease: var(--motion-zoom-ease);
	}
	.world.is-sliding {
		visibility: hidden;
	}
	/* The cover flight lands here: the world is hidden while the joined spread
	   flies to it, then the real sheets take over in the same frame. */
	.world.is-veiled {
		visibility: hidden;
	}
	@media print {
		/* The screen reader is chrome; ReaderChrome prints the edition itself. */
		.reader-surface, .empty-edition {
			display: none !important;
		}
	}
</style>
