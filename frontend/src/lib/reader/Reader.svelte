<script lang="ts">
	/**
	 * The reader (docs/reader-design.md).
	 *
	 * One camera over the frozen page grid. The server-rendered edition below is
	 * the base layer: it is what a reader gets with JavaScript off, in print, and
	 * in a screen reader. The camera replaces it only once it can measure, so the
	 * paper never depends on this script.
	 */
	import { onMount, untrack } from 'svelte';
	import type { EditionItem, EditionPageData } from '../layout/types';
	import { pageBox, placedPages } from '../layout/page';
	import EditionPage from '../layout/EditionPage.svelte';
	import ArticleReader from './ArticleReader.svelte';
	import PlacedSheet from './PlacedSheet.svelte';
	import ReaderToolbar from './ReaderToolbar.svelte';
	import type { Mark } from './marks';
	import { deskLayout } from './desk';
	import {
		FIT_PAD,
		anchorZoom,
		clampZoom,
		fit,
		panBy,
		settle,
		stepFromDrag,
		type Camera,
		type Viewport
	} from './camera';
	import { groupLabel, letterOf, lettersOf, stepTarget } from './groups';
	import { contentsOf } from './contents';
	import {
		STORAGE_KEY,
		defaultSettings,
		fromPrefsPayload,
		isDefaultSettings,
		parseSettings,
		serializeSettings,
		stepTextSize,
		toPrefsPayload,
		type ReaderPrefsPayload,
		type ReaderSettings
	} from './settings';

	interface Props {
		data: EditionPageData;
		/** The reader's saved settings from the database, when the read succeeded. */
		prefs?: ReaderPrefsPayload | null;
	}

	let { data, prefs = null }: Props = $props();

	const edition = $derived(data.edition);
	const pages = $derived(placedPages(edition));
	const grid = $derived(pageBox(edition));

	/** A page on the desk. The frozen box, or A4 when an edition predates it. */
	const pageSize = $derived({
		w: edition.geometry?.widthPx ?? 794,
		h: edition.geometry?.heightPx ?? 1123
	});

	let mounted = $state(false);
	let settings = $state<ReaderSettings>(defaultSettings(1024));
	let saved = $state<ReaderSettings>(defaultSettings(1024));
	let stop = $state<'shelf' | 'group'>('shelf');
	let gi = $state(0);
	let cam = $state<Camera>({ x: 0, y: 0, s: 1 });
	let viewport = $state<Viewport>({ w: 1440, h: 900 });
	let animating = $state(false);
	/**
	 * A magazine spread is turned, everything else is travelled to. The flip is
	 * its own animation on a wrapper, because a keyframe on the world itself
	 * would overwrite its inline translate3d/scale and lose the camera.
	 */
	let flipping = $state(false);
	let host = $state<HTMLDivElement | null>(null);

	const desk = $derived(
		deskLayout(
			pages.map((page) => page.key),
			pageSize,
			settings.pages,
			// Magazine is a run: one row, read left to right, sheets joined at
			// the fold. The desk's two-column grid is the newspaper's shape, so
			// using it in magazine read as down-and-up, and with one page per
			// stop it collapsed to a single column — a newspaper again.
			settings.pace === 'magazine'
				? { columns: Math.max(1, pages.length), gap: 0, joinPairs: settings.pages === 2 }
				: { gap: 64 }
		)
	);

	const contents = $derived(contentsOf(pages));
	const sections = $derived([...new Set(pages.map((page) => letterOf(page.key)))]);
	// At the shelf nothing is current: the whole paper is in view, so no letter
	// claims to be where the reader is.
	/** Sheets outside the open group are dimmed, but only once a group is open. */
	const currentKeys = $derived(desk.groups[gi]?.keys ?? []);
	const dimming = $derived(stop === 'group');

	/** The mockup's veil: an ellipse hugging the open group, 66% clear to 132% ink. */
	const veil = $derived.by(() => {
		const group = desk.groupBoxes[gi] ?? desk.bounds;
		return {
			opacity: dimming ? (settings.pace === 'magazine' ? 0.42 : 0.5) : 0,
			x: (group.x + group.w / 2) * cam.s + cam.x,
			y: (group.y + group.h / 2) * cam.s + cam.y,
			rx: group.w * cam.s * 0.59,
			ry: group.h * cam.s * 0.59
		};
	});

	const activeLetters = $derived(
		stop === 'shelf' || !desk.groups[gi] ? [] : lettersOf(desk.groups[gi].keys)
	);
	/**
	 * Where the spine sits on screen, for a bound spread. A magazine turns
	 * about its fold, not about the left edge of the canvas, so the flip reads
	 * as a page leaving the binding rather than the whole paper swinging.
	 */
	const spineX = $derived(
		stop === 'shelf' || !desk.groups[gi]
			? 0
			: cam.x + (boxOf(gi).x + pageSize.w) * cam.s
	);

	const rangeLabel = $derived(stop === 'shelf' ? 'Shelf' : groupLabel(desk.groups[gi]?.keys ?? []));
	const isDefault = $derived(isDefaultSettings(settings, saved));

	/**
	 * The paper's type is the composer's: fixed when the edition was made, and the
	 * reader cannot change it (docs/reader-design.md §8). The only way to see it
	 * bigger is to zoom, which is why zoom is free and sticky.
	 */
	const paperSize = $derived(grid?.size_px ?? 17);
	const paperLeading = $derived(grid ? grid.row_px / grid.size_px : 1.42);

	function boxOf(index: number) {
		return desk.groupBoxes[index] ?? desk.bounds;
	}

	/** The camera that shows a box whole. */
	/**
	 * A one-page paper fits the viewport at scale 1 and stops looking like a
	 * shelf: the sheet fills the screen. A cap keeps the contact-sheet read
	 * (the mockup's letterboxed desk) whatever the page count.
	 */
	const SHELF_MAX_SCALE = 0.62;

	function framing(index: number | null): Camera {
		const box = index === null ? desk.bounds : boxOf(index);
		const base = fit(box, viewport, FIT_PAD);
		return index === null ? { ...base, s: Math.min(base.s, SHELF_MAX_SCALE) } : base;
	}

	const fitCamera = $derived(stop === 'shelf' ? framing(null) : framing(gi));
	const zoomed = $derived(cam.s > fitCamera.s * 1.06);

	/** Centre a box on screen at a given scale. */
	function centreOn(index: number | null, scale: number): Camera {
		const box = index === null ? desk.bounds : boxOf(index);
		return {
			x: viewport.w / 2 - (box.x + box.w / 2) * scale,
			y: viewport.h / 2 - (box.y + box.h / 2) * scale,
			s: scale
		};
	}

	/**
	 * Double-click is the missing gesture: frame the sheet (or the spread) under
	 * the pointer, and double-click again to step back out. The camera only knew
	 * "the shelf" and "one group", so a reader could not aim at a set of pages.
	 */
	function onDoubleClick(event: MouseEvent) {
		const hit = document.elementFromPoint(event.clientX, event.clientY);
		const sheet = hit?.closest('[id^="page-"]');
		const key = sheet?.id.replace(/^page-/, '');
		if (!key) return;
		const index = desk.groups.findIndex((group) => group.keys.includes(key));
		if (index < 0) return;
		const entering = stop === 'shelf' || index !== gi;
		gi = index;
		stop = entering ? 'group' : 'shelf';
		land(false);
	}

	function land(keepScale: boolean) {
		if (stop === 'shelf') {
			moveTo(centreOn(null, keepScale ? Math.max(cam.s, framing(null).s) : framing(null).s));
			return;
		}
		moveTo(centreOn(gi, keepScale ? Math.max(cam.s, framing(gi).s) : framing(gi).s));
	}

	function goGroup(index: number, keepScale = zoomed) {
		if (!desk.groups[index]) return;
		gi = index;
		stop = 'group';
		land(keepScale);
	}

	function goShelf() {
		stop = 'shelf';
		land(false);
	}

	function step(dx: number, dy: number) {
		if (stop === 'shelf') {
			if (settings.pace !== 'paper') return;
			goGroup(dx + dy > 0 ? 0 : desk.groups.length - 1, false);
			return;
		}
		const next = stepTarget(desk.groups.length, desk.groupBoxes, gi, dx, dy);
		if (next === null) {
			if (settings.pace === 'paper') goShelf();
			return;
		}
		goGroup(next, zoomed);
	}

	function escape() {
		if (openItem) {
			closeArticle();
			return;
		}
		if (stop === 'group' && zoomed) {
			settleToFit();
			return;
		}
		if (settings.pace === 'paper') goShelf();
	}

	function settleToFit() {
		moveTo(framing(stop === 'shelf' ? null : gi));
	}

	function zoomBy(direction: -1 | 1) {
		const anchor = { x: viewport.w / 2, y: viewport.h / 2 };
		const zoomedCam = anchorZoom(cam, direction > 0 ? 1.25 : 0.8, anchor);
		moveTo(settle(clampZoom(zoomedCam, fitCamera.s), fitCamera));
	}

	function setPages(count: 1 | 2) {
		settings = { ...settings, pages: count };
		gi = Math.min(gi, Math.max(0, desk.groups.length - 1));
		land(false);
	}

	function setPace(pace: ReaderSettings['pace']) {
		settings = { ...settings, pace };
		gi = Math.min(gi, Math.max(0, desk.groups.length - 1));
		if (pace === 'paper') goShelf();
		else goGroup(gi, false);
	}

	function setTurn(turn: ReaderSettings['turn']) {
		settings = { ...settings, turn };
	}

	let saveState = $state<'idle' | 'saving' | 'saved' | 'failed'>('idle');

	// ---- the article reader (docs/reader-design.md §7) ----
	let openItem = $state<EditionItem | null>(null);
	let marks = $state<Mark[]>([]);

	interface MarkDto {
		id: string;
		block_index: number;
		start_offset: number;
		end_offset: number;
		quote: string;
		colour: string;
		note: string | null;
	}

	function asMark(dto: MarkDto): Mark {
		return {
			id: dto.id,
			blockIndex: dto.block_index,
			startOffset: dto.start_offset,
			endOffset: dto.end_offset,
			quote: dto.quote,
			colour: dto.colour,
			note: dto.note
		};
	}

	async function openArticle(item: EditionItem) {
		openItem = item;
		marks = [];
		if (!item.itemVersionId) return;
		try {
			const response = await fetch(`/api/highlights/${item.itemVersionId}`);
			if (!response.ok) return;
			const body = (await response.json()) as { items?: MarkDto[] };
			marks = (body.items ?? []).map(asMark);
		} catch {
			// Losing the marks must not stop the reading.
		}
	}

	function closeArticle() {
		openItem = null;
	}

	async function createMark(mark: Omit<Mark, 'id'>) {
		const item = openItem;
		if (!item?.itemVersionId) return;
		try {
			const response = await fetch(`/api/highlights/${item.itemVersionId}`, {
				method: 'POST',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify({
					block_index: mark.blockIndex,
					start_offset: mark.startOffset,
					end_offset: mark.endOffset,
					quote: mark.quote,
					colour: mark.colour,
					note: mark.note
				})
			});
			if (!response.ok) return;
			const saved = asMark((await response.json()) as MarkDto);
			// 200 means the reader already had this range; keep one copy.
			marks = [...marks.filter((m) => m.id !== saved.id), saved].sort(
				(a, b) => a.blockIndex - b.blockIndex || a.startOffset - b.startOffset
			);
		} catch {
			// The overlay keeps working; the mark simply did not reach the server.
		}
	}

	async function noteMark(id: string, note: string) {
		const item = openItem;
		if (!item?.itemVersionId) return;
		try {
			const response = await fetch(`/api/highlights/${item.itemVersionId}?id=${id}`, {
				method: 'PATCH',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify({ note })
			});
			if (!response.ok) return;
			const saved = asMark((await response.json()) as MarkDto);
			marks = marks.map((mark) => (mark.id === saved.id ? saved : mark));
		} catch {
			// Same: the note stays on screen until the page is reloaded.
		}
	}

	async function deleteMark(id: string) {
		const item = openItem;
		if (!item?.itemVersionId) return;
		try {
			const response = await fetch(`/api/highlights/${item.itemVersionId}?id=${id}`, {
				method: 'DELETE'
			});
			if (!response.ok) return;
			marks = marks.filter((mark) => mark.id !== id);
		} catch {
			// Leave the mark; it is still in the database.
		}
	}

	async function saveDefault() {
		saved = { ...settings };
		localStorage.setItem(STORAGE_KEY, serializeSettings(saved));
		saveState = 'saving';
		try {
			// The route action forwards to the API, so the record follows the reader
			// to their next device. The local copy above already holds either way.
			const response = await fetch('?/savePrefs', {
				method: 'POST',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify(toPrefsPayload(settings))
			});
			const result = response.ok ? await response.json().catch(() => null) : null;
			saveState = result?.type === 'success' && result.data?.saved ? 'saved' : 'failed';
		} catch {
			saveState = 'failed';
		}
	}

	function resetDefault() {
		settings = { ...saved };
		land(false);
	}

	function jumpTo(page: string) {
		const index = desk.groups.findIndex((group) => group.keys.includes(page));
		goGroup(index < 0 ? 0 : index, false);
	}

	function firstGroupOfLetter(letter: string) {
		const index = desk.groups.findIndex((group) => lettersOf(group.keys).includes(letter));
		goGroup(index < 0 ? 0 : index, false);
	}

	let drag: { x: number; y: number; id: number; moved: boolean } | null = null;

	function onPointerDown(event: PointerEvent) {
		if (event.button !== 0) return;
		drag = { x: event.clientX, y: event.clientY, id: event.pointerId, moved: false };
	}

	function onPointerMove(event: PointerEvent) {
		if (!drag) return;
		if (!drag.moved && Math.hypot(event.clientX - drag.x, event.clientY - drag.y) > 5) {
			drag.moved = true;
			(event.currentTarget as HTMLElement).setPointerCapture?.(drag.id);
		}
		// Zoomed in, the paper follows the hand. At the fit, a drag means a step,
		// so the view does not move under the reader before it decides.
		if (drag.moved && zoomed) cam = panBy(cam, event.movementX, event.movementY);
	}

	function onPointerUp(event: PointerEvent) {
		if (!drag) return;
		const dx = event.clientX - drag.x;
		const dy = event.clientY - drag.y;
		const moved = drag.moved;
		drag = null;
		if (!moved) {
			const hit = document.elementFromPoint(event.clientX, event.clientY);
			// A headline is the handle you pull to read (docs/reader-design.md §7);
			// anywhere else on a sheet enters the group that carries it.
			const cell = hit?.closest('[data-item]');
			const headline = hit?.closest('h1, h2, h3');
			if (cell && headline) {
				const key = cell.getAttribute('data-item') ?? '';
				const found = edition.items.find(
					(candidate) => `${candidate.sectionKey}:${candidate.position}` === key
				);
				if (found) void openArticle(found);
				return;
			}
			const sheet = hit?.closest('[data-page]');
			if (sheet) jumpTo(sheet.getAttribute('data-page') ?? '');
			return;
		}
		if (zoomed) return;
		const unit = stepFromDrag(dx, dy, 52);
		if (unit) step(unit.dx, unit.dy);
		else land(false);
	}

	let wheelAcc = 0;
	let wheelLock = 0;

	function onWheel(event: WheelEvent) {
		if (event.ctrlKey || event.metaKey) {
			event.preventDefault();
			const anchor = { x: event.clientX, y: event.clientY };
			const zoomedCam = anchorZoom(cam, event.deltaY < 0 ? 1.08 : 0.92, anchor);
			moveTo(settle(clampZoom(zoomedCam, fitCamera.s), fitCamera));
			return;
		}
		if (zoomed) return;
		event.preventDefault();
		const now = Date.now();
		if (now < wheelLock) return;
		wheelAcc += Math.abs(event.deltaX) > Math.abs(event.deltaY) ? event.deltaX : event.deltaY;
		if (Math.abs(wheelAcc) < 64) return;
		const forward = wheelAcc > 0;
		wheelAcc = 0;
		wheelLock = now + 420;
		step(0, forward ? 1 : -1);
	}

	function onKey(event: KeyboardEvent) {
		if (event.defaultPrevented || event.metaKey || event.ctrlKey || event.altKey) return;
		const target = event.target as HTMLElement | null;
		if (target && /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName)) return;
		const dirs: Record<string, [number, number]> = {
			ArrowLeft: [-1, 0],
			ArrowRight: [1, 0],
			ArrowUp: [0, -1],
			ArrowDown: [0, 1]
		};
		if (event.key === 'Escape') {
			event.preventDefault();
			escape();
			return;
		}
		const dir = dirs[event.key];
		if (!dir) return;
		event.preventDefault();
		step(dir[0], dir[1]);
	}

	onMount(() => {
		const first = defaultSettings(window.innerWidth);
		// The database wins: it is the same on every device. The stored copy is a
		// first-paint cache for the case where the server read failed.
		saved = prefs
			? fromPrefsPayload(prefs, first)
			: parseSettings(localStorage.getItem(STORAGE_KEY), first);
		settings = { ...saved };
		if (settings.pace === 'magazine') stop = 'group';
		mounted = true;
		window.addEventListener('keydown', onKey);
		return () => window.removeEventListener('keydown', onKey);
	});

	// Measure only once the element exists. `onMount` cannot do it: the camera's
	// host is bound inside the branch that renders after `mounted` flips, so at
	// mount time it is still null and the opening fit never runs. An effect sees
	// the element the frame it appears.
	$effect(() => {
		const element = host;
		if (!element) return;
		const measure = () => {
			viewport = { w: element.clientWidth, h: element.clientHeight };
		};
		measure();
		const observer = new ResizeObserver(measure);
		observer.observe(element);
		return () => observer.disconnect();
	});

	// Fit on the first real measurement and on a resize, and never over a reader's
	// own zoom: the reads inside `land` are untracked so this effect depends on the
	// viewport alone. Tracking them would re-fit on every page turn and wipe the
	// sticky zoom the reader set.
	$effect(() => {
		if (viewport.w === 0 || viewport.h === 0) return;
		untrack(() => land(false));
	});

	// A page turn animates; a pan must not, or the paper would lag the hand.
	let animationTimer: ReturnType<typeof setTimeout> | undefined;

	/**
	 * Move the camera *and* say a transition is happening, in that order.
	 *
	 * The flag has to be set before the transform changes. Doing it in an
	 * `$effect` ran after the new transform was committed, so the transition
	 * class arrived a tick late and no turn ever animated.
	 */
	function moveTo(next: Camera) {
		const still = settings.turn === 'none';
		// `auto` follows the system setting, because reduced motion is an access
		// need, not a taste. The anti-goal is motion that cannot be turned off.
		const reduce =
			settings.motion === 'reduce' ||
			(settings.motion === 'auto' &&
				typeof window !== 'undefined' &&
				window.matchMedia('(prefers-reduced-motion: reduce)').matches);
		animating = !still && !reduce;
		flipping = animating && settings.pace === 'magazine' && settings.pages === 2;
		clearTimeout(animationTimer);
		if (animating) {
			animationTimer = setTimeout(() => {
				animating = false;
				flipping = false;
			}, 480);
		}
		cam = next;
	}
</script>

{#if openItem}
	<ArticleReader
		item={openItem}
		{marks}
		textSize={settings.textSize}
		onClose={closeArticle}
		onTextSize={(direction) => (settings = { ...settings, textSize: stepTextSize(settings.textSize, direction) })}
		onCreate={createMark}
		onNote={noteMark}
		onDelete={deleteMark}
	/>
{:else if !mounted || pages.length === 0 || grid === null}
	<!-- No JavaScript, an edition composed before schema 3, or the first frame:
	     the whole edition, readable, in reading order. -->
	<EditionPage {...data} />
{:else}
	<div
		class="reader fixed inset-0 z-40 overflow-hidden bg-(--ink) text-(--paper) select-none"
		data-stop={stop}
		bind:this={host}
		style="--reader-size: {paperSize}px; --reader-leading: {paperLeading}; --page-margin: 60px;"
	>
		<div
			class="absolute inset-x-0 top-0 z-30 flex justify-center border-b border-white/10 py-2 text-(--paper) backdrop-blur"
			style="background: var(--ink);"
		>
			<ReaderToolbar
				{settings}
				{rangeLabel}
				{isDefault}
				{contents}
				onZoom={zoomBy}
				onPace={setPace}
				onPages={setPages}
				onTurn={setTurn}
				onSave={saveDefault}
				{saveState}
				onReset={resetDefault}
				onJump={jumpTo}
				pageKeys={pages.map((page) => page.key)}
				activeKeys={currentKeys}
			/>
		</div>

		<!-- Where you are: one letter per section, because the letters are the spine. -->
		<div class="absolute top-1/2 left-0 z-30 flex -translate-y-1/2 flex-col gap-1 pl-1">
			{#each sections as letter (letter)}
				<button
					type="button"
					class="font-label rounded-r-sm border-y border-r border-(--paper)/30 px-1 py-2 text-[10px] tracking-[0.2em] uppercase"
					aria-pressed={activeLetters.includes(letter)}
					class:bg-(--paper)={activeLetters.includes(letter)}
					class:text-(--ink)={activeLetters.includes(letter)}
					onclick={() => firstGroupOfLetter(letter)}
				>
					{letter}
				</button>
			{/each}
		</div>

		<div
			class="absolute inset-0 touch-none"
			onpointerdown={onPointerDown}
			onpointermove={onPointerMove}
			onpointerup={onPointerUp}
			ondblclick={onDoubleClick}
			onpointercancel={() => (drag = null)}
			onwheel={onWheel}
			role="application"
			aria-label="The paper"
			tabindex="-1"
		>
			<div
				class="pointer-events-none absolute inset-0 z-20"
				style="opacity: {veil.opacity}; transition: opacity 340ms ease; background: radial-gradient(ellipse {veil.rx}px {veil.ry}px at {veil.x}px {veil.y}px, rgba(0, 0, 0, 0) 66%, rgba(11, 8, 5, 0.84) 132%);"
			></div>

			<div
				class="world-flip"
				class:is-flip={flipping}
				class:is-bound={settings.pace === 'magazine' && settings.pages === 2}
				style="--spine: {spineX}px"
			>
			<div
				class="absolute top-0 left-0 origin-top-left"
				class:transition-transform={animating}
				class:duration-500={animating}
				class:ease-out={animating}
				style="transform: translate3d({cam.x}px, {cam.y}px, 0) scale({cam.s}); --inv: {Math.min(2.4, 1 / cam.s)};"
			>
				{#each desk.sheets as sheet (sheet.key)}
					{@const page = pages.find((candidate) => candidate.key === sheet.key)}
					{#if page && grid}
						<div style="position: absolute; left: {sheet.x}px; top: {sheet.y}px;">
							<PlacedSheet
								{page}
								{edition}
								width={sheet.w}
								height={sheet.h}
								columns={grid.columns}
								gutter={grid.gutter_px}
								rows={grid.rows}
								rowPx={grid.row_px}
								x={0}
								y={0}
								dim={dimming && !currentKeys.includes(sheet.key)}
								sectionTitle={edition.layout.sections.find(
									(candidate) => candidate.key === page.sectionKey
								)?.title ?? page.sectionKey}
								labelVisible
							/>
						</div>
					{/if}
				{/each}
			</div>
			</div>
		</div>

		<p
			class="font-label pointer-events-none absolute inset-x-0 bottom-2 z-30 text-center text-[10px] tracking-[0.2em] uppercase opacity-60"
		>
			{stop === 'shelf'
				? 'A sheet at a time, or the whole paper. Arrows, drag, or a click.'
				: 'Arrow keys move the way they point. Esc steps out.'}
		</p>
	</div>
{/if}

<style>
	/* The wrapper exists only to be flipped. It is the same box as the canvas,
	   so sheet coordinates are untouched. */
	.world-flip {
		position: absolute;
		inset: 0;
		/* The spine of the open spread: a bound magazine turns about its fold. */
		transform-origin: var(--spine, 50%) center;
		transform-style: preserve-3d;
	}


	/* A bound spread sits on the desk as one object: a fold down the spine and
	   a shadow under the pair, not two sheets abutted. */
	.world-flip.is-bound {
		filter: drop-shadow(0 18px 34px rgba(0, 0, 0, 0.55));
	}

	.world-flip.is-bound::after {
		content: '';
		position: absolute;
		top: 0;
		bottom: 0;
		left: calc(var(--spine, 50%) - 10px);
		width: 20px;
		pointer-events: none;
		background: linear-gradient(
			to right,
			rgba(0, 0, 0, 0) 0%,
			rgba(0, 0, 0, 0.28) 50%,
			rgba(0, 0, 0, 0) 100%
		);
	}

	.world-flip.is-flip {
		animation: page-flip 480ms cubic-bezier(0.33, 0, 0.24, 1);
	}

	@keyframes page-flip {
		0% {
			transform: perspective(2400px) rotateY(0deg);
		}
		42% {
			transform: perspective(2400px) rotateY(-11deg) scaleX(0.965);
		}
		100% {
			transform: perspective(2400px) rotateY(0deg);
		}
	}

	@media (prefers-reduced-motion: reduce) {
		.world-flip.is-flip {
			animation: none;
		}
	}
</style>
