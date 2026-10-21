<script lang="ts">
	/**
	 * The reader (docs/reader-rebuild-design.md).
	 *
	 * One camera over the frozen page grid. The server-rendered edition below is
	 * the base layer: it is what a reader gets with JavaScript off, in print and
	 * in a screen reader. The camera replaces it only once it can measure, so the
	 * paper never depends on this script.
	 */
	import { onMount, tick, untrack } from 'svelte';
	import type { EditionItem, EditionPageData, PageBox } from '../layout/types';
	import { pageBox, placedPages } from '../layout/page';
	import EditionPage from '../layout/EditionPage.svelte';
	import ArticleReader from './ArticleReader.svelte';
	import MagazineBook from './MagazineBook.svelte';
	import SheetGallery from './SheetGallery.svelte';
	import ReaderBar from './ReaderBar.svelte';
	import ReaderSettingsPanel from './ReaderSettings.svelte';
	import type { Mark } from './marks';
	import { deskLayout, type Desk } from './desk';
	import {
		anchorZoom,
		clampCamera,
		isMagnified,
		nearestTop,
		settle,
		topAligned,
		type Box,
		type Camera,
		type Viewport
	} from './camera';
	import * as readerModel from './readerModel';
	import type { PageRef, ReaderGeom, ReaderPos } from './readerModel';
	import {
		FLIP_DURATION_MS,
		flipEased,
		flipLanding,
		flipTarget,
		stepFlip,
		travelCameras,
		type Flip
	} from './flip';
	import { groupLabel, letterOf, lettersOf, nextLabel, stepTarget } from './groups';
	import {
		DRAG_TRAVEL,
		PULL_LIMIT,
		QUIET_MS,
		TURN_TRAVEL,
		axisOfDelta,
		dragCommits,
		edgeArmed,
		feedRun,
		pullFor,
		type Axis,
		type Direction,
		type EdgeIntent,
		type GestureRun
	} from './gestures';
	import {
		defaultSettings,
		defaultView,
		fromPrefsPayload,
		isDefaultSettings,
		modeOf,
		settingsForMode,
		stepTextSize,
		type ArticleFont,
		type ArticleTheme,
		type MotionMode,
		type PaperTone,
		type ReaderMode,
		type ReaderPrefsPayload,
		type ReaderSettings,
		type ReaderView
	} from './settings';
	import {
		loadLocalSettings,
		loadLocalView,
		persistView,
		readPosition,
		saveLocalSettings,
		savePosition
	} from './persistence';
	import {
		createMark as createMarkRequest,
		deleteMark as deleteMarkRequest,
		loadMarks,
		noteMark as noteMarkRequest
	} from '../api/highlights';
	import { savePrefs } from '../api/prefs';

	interface Props {
		data: EditionPageData;
		/** The reader's saved settings from the database, when the read succeeded. */
		prefs?: ReaderPrefsPayload | null;
	}

	let { data, prefs = null }: Props = $props();

	const edition = $derived(data.edition);
	const pages = $derived(placedPages(edition));
	const grid = $derived(pageBox(edition));
	const fallbackGrid: PageBox = {
		columns: 12,
		gutter_px: 12,
		content_width_px: 674,
		content_height_px: 987,
		size_px: 17,
		row_px: 26,
		rows: 37
	};
	const gridBox = $derived(grid ?? fallbackGrid);

	/** A page on the desk. The frozen box, or A4 when an edition predates it. */
	const pageSize = $derived({
		w: edition.geometry?.widthPx ?? 794,
		h: edition.geometry?.heightPx ?? 1123
	});
	const marginX = $derived(Math.max(24, (pageSize.w - (grid?.content_width_px ?? 674)) / 2));
	const marginY = $derived(Math.max(24, (pageSize.h - (grid?.content_height_px ?? 987)) / 2));

	let mounted = $state(false);
	let interacted = false;
	let settings = $state<ReaderSettings>(defaultSettings(1024));
	let saved = $state<ReaderSettings>(defaultSettings(1024));
	let view = $state<ReaderView>(defaultView());
	let stop = $state<'shelf' | 'group'>('group');
	let gi = $state(0);
	let cover = $state(false);
	let cam = $state<Camera>({ x: 0, y: 0, s: 1 });
	let viewport = $state<Viewport>({ w: 1440, h: 900 });
	let animating = $state(false);
	let flip = $state<Flip | null>(null);
	let host = $state<HTMLDivElement | null>(null);
	let barHeight = $state(58);
	let settingsOpen = $state(false);
	let edgeIntent = $state<EdgeIntent | null>(null);
	let edgeHint = $state<string | null>(null);
	let pull = $state({ x: 0, y: 0 });
	let pullSettling = $state(false);
	let flashMessage = $state<string | null>(null);
	let flashTimer: ReturnType<typeof setTimeout> | undefined;
	let animationTimer: ReturnType<typeof setTimeout> | undefined;
	let pullTimer: ReturnType<typeof setTimeout> | undefined;
	let snapTimer: ReturnType<typeof setTimeout> | undefined;
	let wheelTimer: ReturnType<typeof setTimeout> | undefined;
	let wheelRun: GestureRun | null = null;
	let zoomStop = false;
	let zoomTimer: ReturnType<typeof setTimeout> | undefined;
	let queuedTurn: Direction | null = null;
	let saveTimer: ReturnType<typeof setTimeout> | undefined;
	let lastFocusIndex = 0;
	let targetKey = $state<string | null>(null);
	let targetTimer: ReturnType<typeof setTimeout> | undefined;

	const mode = $derived(modeOf(settings));
	/** In the magazine the gallery is the cover; in the other modes it is the contact sheet. */
	function inGallery(): boolean {
		return mode === 'magazine' ? cover : stop === 'shelf';
	}
	const MODE_LABEL: Record<ReaderMode, string> = {
		newspaper: 'Newspaper',
		magazine: 'Magazine',
		single: 'Single page'
	};

	/** The desk's shape follows the presentation. Magazine is one bound run. */
	const desk: Desk = $derived.by(() => {
		const keys = pages.map((page) => page.key);
		if (mode === 'magazine') {
			if (narrow) {
				// One page per turn. A spread at phone width lands near 0.18 scale,
				// which nobody can read, so the leaf turns a whole page instead.
				return deskLayout(keys, pageSize, 1, { columns: Math.max(1, keys.length), gap: 0 });
			}
			// A closed book opens on the inside cover, so slot 0 is the cover leaf
			// and page 1. Every later spread carries two pages, so the cover folds
			// onto the title opening instead of onto the first story.
			const slots = ['', ...keys];
			return deskLayout(slots, pageSize, 2, {
				columns: Math.max(1, slots.length),
				gap: 0,
				joinPairs: true
			});
		}
		if (mode === 'single') {
			return stop === 'shelf'
				? deskLayout(keys, pageSize, 1, { columns: keys.length > 6 ? 3 : 2, gap: 56 })
				: deskLayout(keys, pageSize, 1, { columns: 1, gap: 56 });
		}
		// Reading keeps two pages side by side, so a spread is never a pair that
		// straddles a row. The gallery re-flows the same sheets into a contact
		// sheet, which is the only place the paper is seen whole.
		if (stop === 'shelf') {
			return deskLayout(keys, pageSize, 2, { columns: keys.length > 4 ? 3 : 2, gap: 56 });
		}
		return deskLayout(keys, pageSize, 2, { columns: 2, gap: 56 });
	});

	const activeKeys = $derived(cover ? [] : spreadKeys(stop === 'shelf' ? lastFocusIndex : gi));
	const sections = $derived([...new Set(pages.map((page) => letterOf(page.key)))]);
	const rangeLabel = $derived(
		cover ? 'Cover' : stop === 'shelf' ? 'All pages' : groupLabel(spreadKeys(gi))
	);
	const isDefault = $derived(isDefaultSettings(settings, saved));
	const reduced = $derived(
		settings.motion === 'reduce' ||
			(settings.motion === 'auto' &&
				typeof window !== 'undefined' &&
				window.matchMedia('(prefers-reduced-motion: reduce)').matches)
	);

	const paperSize = $derived(grid?.size_px ?? 17);
	const paperLeading = $derived(grid ? gridBox.row_px / grid.size_px : 1.42);
	/** A phone has no room for two columns of A4, so the book is one page wide. */
	const narrow = $derived(viewport.w < 700);

	/** Everything the geometry needs, gathered once so the model stays pure. */
	const geom = $derived<ReaderGeom>({ pages, desk, viewport, mode, narrow, pageSize });
	/** The reader's position, read at the call site so each caller tracks it. */
	function pos(): ReaderPos {
		return { gi, cover, stop };
	}
	/** Where this reader stopped, per edition; the storage key lives in persistence. */
	const editionKey = $derived(`${edition.paperName}|${edition.localDate}`);

	// ---- geometry -----------------------------------------------------------

	function spreadBox(index: number): Box {
		return readerModel.spreadBox(geom, index);
	}

	function currentBox(): Box {
		return readerModel.currentBox(geom, pos());
	}

	function centreOn(box: Box, scale: number): Camera {
		return readerModel.centreOn(box, viewport, scale);
	}

	function frameGroup(index: number): Camera {
		return readerModel.frameGroup(geom, index);
	}

	function frameCover(): Camera {
		return readerModel.frameCover(geom);
	}

	function singleScale(): number {
		return readerModel.singleScale(geom);
	}

	function frameCurrent(): Camera {
		return readerModel.frameCurrent(geom, pos());
	}

	const fitCam = $derived(frameCurrent());
	const zoomed = $derived(isMagnified(cam, fitCam));
	const scaleLabel = $derived(
		cover
			? 'Fit'
			: stop === 'shelf'
				? 'All'
				: zoomed
					? `${Math.round((cam.s / fitCam.s) * 100)}%`
					: 'Fit'
	);

	function pageIndexOf(key: string): number {
		return readerModel.pageIndexOf(pages, key);
	}

	function groupFor(pageIndex: number): number {
		return readerModel.groupFor(geom, pageIndex);
	}

	function currentPageIndex(): number {
		return readerModel.currentPageIndex(geom, pos());
	}

	/**
	 * The two faces of a magazine spread, in book order. Slot 0 is
	 * [inside cover | page 1], so the cover leaf folds onto the title opening and
	 * every later spread carries the next two pages, right page odd.
	 */
	function spreadPages(index: number): [PageRef, PageRef] {
		return readerModel.spreadPages(geom, index);
	}

	function spreadKeys(index: number): string[] {
		return readerModel.spreadKeys(geom, index);
	}

	// ---- camera movement ----------------------------------------------------

	/**
	 * Move the camera *and* say a transition is happening, in that order. The
	 * flag has to be set before the transform changes; a flag set in an effect
	 * arrives after the new transform is committed, and no turn ever animates.
	 */
	function moveTo(next: Camera) {
		animating = !reduced;
		clearTimeout(animationTimer);
		if (animating) animationTimer = setTimeout(() => (animating = false), 480);
		cam = next;
	}

	function setCamera(next: Camera, smooth = false) {
		if (smooth) moveTo(next);
		else {
			animating = false;
			cam = next;
		}
	}

	function land(keepScale = false, factor = 1) {
		if (mode === 'single' && stop === 'group') {
			const sheet = desk.sheets[gi] ?? desk.sheets[0] ?? desk.bounds;
			const scale = keepScale ? Math.max(singleScale(), cam.s) : singleScale() * factor;
			moveTo(topAligned(sheet, viewport, scale, { x: 24, y: 44 }));
			return;
		}
		if (mode === 'magazine' && cover) {
			moveTo(frameCover());
			return;
		}
		const base = frameCurrent();
		const scale = keepScale ? Math.max(base.s, cam.s) : base.s * factor;
		moveTo(centreOn(currentBox(), scale));
	}

	function openAtDefault() {
		const base = frameCurrent();
		const scale = base.s * view.defaultZoom;
		if (mode === 'single' && stop === 'group') {
			const sheet = desk.sheets[gi] ?? desk.sheets[0] ?? desk.bounds;
			moveTo(topAligned(sheet, viewport, scale, { x: 24, y: 44 }));
			return;
		}
		moveTo(centreOn(currentBox(), scale));
	}

	function settleToFit() {
		clearEdge();
		moveTo(frameCurrent());
	}

	function clearEdge() {
		edgeIntent = null;
		edgeHint = null;
	}

	function flash(message: string) {
		flashMessage = message;
		clearTimeout(flashTimer);
		flashTimer = setTimeout(() => (flashMessage = null), 1900);
	}

	// ---- page movement ------------------------------------------------------

	let slide = $state<{
		from: string[];
		to: string[];
		oldCamera: Camera;
		newCamera: Camera;
		axis: Axis;
		dir: Direction;
	} | null>(null);
	let slideTimer: ReturnType<typeof setTimeout> | undefined;

	function goGroup(index: number, keepScale = zoomed, axis?: Axis, dir?: Direction) {
		if (!desk.groups[index]) return;
		clearEdge();
		// Two camera positions on the desk can lie on different rows. Sliding
		// the camera between them would travel diagonally through empty desk;
		// arrows instead carry the old and new spreads along the arrow's axis.
		const oldCamera = { ...cam };
		const from = spreadKeys(gi);
		gi = index;
		stop = 'group';
		cover = false;
		if (axis && dir && mode === 'newspaper' && !reduced) {
			const base = frameCurrent();
			const next = centreOn(currentBox(), keepScale ? Math.max(base.s, oldCamera.s) : base.s);
			clearTimeout(slideTimer);
			slide = { from, to: spreadKeys(gi), oldCamera, newCamera: next, axis, dir };
			setCamera(next);
			slideTimer = setTimeout(() => (slide = null), 340);
		} else land(keepScale);
	}

	function goPage(index: number, keepScale = zoomed) {
		if (index < 0 || index >= pages.length) {
			flash(index < 0 ? 'Beginning of this edition' : 'End of this edition');
			return;
		}
		clearEdge();
		gi = index;
		stop = 'group';
		cover = false;
		const sheet = desk.sheets[index];
		const scale = keepScale ? Math.max(singleScale(), cam.s) : singleScale();
		moveTo(topAligned(sheet, viewport, scale, { x: 24, y: 44 }));
	}

	function goShelf() {
		lastFocusIndex = gi;
		beginGlide();
		clearEdge();
		clearPull();
		if (mode === 'magazine') {
			// In the magazine the contact sheet is the cover itself, so the
			// gallery rung is the cover and the leaf fold is left to the keys.
			cover = true;
			moveTo(frameCover());
			return;
		}
		stop = 'shelf';
		cover = false;
		moveTo(frameCurrent());
	}

	function returnFromGallery() {
		beginGlide();
		gi = Math.min(lastFocusIndex, Math.max(0, desk.groups.length - 1));
		cover = false;
		stop = 'group';
		clearEdge();
		if (mode === 'magazine') moveTo(frameGroup(gi));
		else land(false);
	}

	function onGallery() {
		interacted = true;
		cancelCoverOpen();
		if (inGallery()) returnFromGallery();
		else goShelf();
	}

	async function chooseMode(next: ReaderMode) {
		if (next === mode || flip) return;
		interacted = true;
		const key = pages[currentPageIndex()]?.key;
		const before = desk.sheets.find((sheet) => sheet.key === key);
		const anchor =
			before && !cover
				? {
						x: cam.x + before.x * cam.s,
						y: cam.y + before.y * cam.s,
						s: cam.s
					}
				: null;
		settings = settingsForMode(settings, next);
		stop = 'group';
		cover = false;
		gi = key ? groupFor(pageIndexOf(key)) : 0;
		await tick();
		if (anchor) {
			const after = desk.sheets.find((sheet) => sheet.key === key);
			if (after) {
				animating = false;
				cam = { x: anchor.x - after.x * anchor.s, y: anchor.y - after.y * anchor.s, s: anchor.s };
			}
		}
		requestAnimationFrame(() => land(false));
		saveDefaultSoon();
		flash(`${MODE_LABEL[next]} mode`);
	}

	function openFromCover(index: number, el?: HTMLElement | null) {
		const target = groupFor(index);
		cancelCoverOpen();
		const open = () => {
			coverOpenTimer = undefined;
			if (!cover) return;
			if (target === 0) {
				// Choosing page 1 is opening the magazine, so the cover folds onto
				// the title opening instead of cutting to it.
				turn(1);
				return;
			}
			// Any later page is a jump, and a jump does not pretend to be a turn.
			cover = false;
			stop = 'group';
			gi = target;
			clearEdge();
			clearPull();
			requestAnimationFrame(() => moveTo(frameGroup(gi)));
		};
		if (!el || reduced) {
			open();
			return;
		}
		// The tap opens in two steps: the camera first zooms into the tapped
		// thumbnail, so the cover opens out of the page the reader chose
		// instead of cutting from the whole cover to one spread. The zoom
		// deliberately ignores the normal ceiling — a thumbnail is far below
		// the fitted cover, so the ceiling would leave it half opened.
		const rect = el.getBoundingClientRect();
		const hostRect = host?.getBoundingClientRect();
		const cx = rect.left + rect.width / 2 - (hostRect?.left ?? 0);
		const cy = rect.top + rect.height / 2 - (hostRect?.top ?? 0);
		const worldW = rect.width / cam.s;
		if (worldW <= 0) {
			open();
			return;
		}
		moveTo(anchorZoom(cam, viewport.w * 0.72 / (worldW * cam.s), { x: cx, y: cy }));
		coverOpenTimer = setTimeout(open, 460);
	}

	function step(dir: Direction, axis?: Axis) {
		if (mode === 'magazine') {
			turn(dir);
			return;
		}
		if (stop === 'shelf') {
			if (mode === 'single') goPage(dir > 0 ? 0 : pages.length - 1, false);
			else goGroup(dir > 0 ? 0 : desk.groups.length - 1, false);
			return;
		}
		if (mode === 'single') {
			goPage(gi + dir);
			return;
		}
		// Newspaper reading order is linear, so a turn always goes to the next
		// pair. A spatial search left a turn at the end of a row with nowhere to
		// go, which read as a broken swipe.
		if (!desk.groups[gi + dir]) {
			flash(dir > 0 ? 'End of this edition' : 'Beginning of this edition');
			return;
		}
		goGroup(gi + dir, zoomed, axis, dir);
	}

	function firstGroupOfLetter(letter: string) {
		const index = desk.groups.findIndex((_, i) => lettersOf(spreadKeys(i)).includes(letter));
		goGroup(index < 0 ? 0 : index, false);
	}

	function jumpTo(key: string) {
		const pageIndex = pageIndexOf(key);
		if (pageIndex < 0) return;
		const group = groupFor(pageIndex);
		cover = false;
		stop = 'group';
			gi = group;
		clearEdge();
		clearPull();
		// The gallery and reading desk use different sheet coordinates. An
		// anchored zoom from the old desk magnifies the wrong world point and
		// can fly past empty desk or land on a corner. Frame the whole spread.
		// The sheets glide between desks on the same tween the camera rides,
		// so the opening reads as one move; a cut here left the reader blinking
		// from contact sheet to page.
		beginGlide();
		moveTo(frameCurrent());
	}

	function followPage(pageKey: string) {
		const pageIndex = pageIndexOf(pageKey);
		if (pageIndex < 0) return;
		const sourceKey = pages[currentPageIndex()]?.key ?? '';
		returnTo = {
			settings: { ...settings },
			stop,
			gi,
			cover,
			cam: { ...cam },
			label: sourceKey
		};
		const group = groupFor(pageIndex);
		cover = false;
		stop = 'group';
		gi = group;
		clearEdge();
		clearPull();
		moveTo(frameCurrent());
		targetKey = pageKey;
		clearTimeout(targetTimer);
		targetTimer = setTimeout(() => (targetKey = null), 1700);
		// A continuation is a reading act, so it may zoom in slightly. It never
		// zooms out from a magnification the reader chose.
		const base = frameCurrent();
		if (cam.s < base.s * 1.18) {
			requestAnimationFrame(() => {
				const next = anchorZoom(cam, 1.18, { x: viewport.w / 2, y: viewport.h * 0.55 });
				moveTo(clampCamera(next, currentBox(), viewport, { x: 24, y: 24 }));
			});
		}
	}

	function returnJump() {
		const point = returnTo;
		if (!point) return;
		returnTo = null;
		settings = point.settings;
		stop = point.stop;
		gi = point.gi;
		cover = point.cover;
		clearEdge();
		clearPull();
		animating = false;
		cam = point.cam;
		targetKey = null;
	}

	// ---- zoom ---------------------------------------------------------------

	const ZOOM_MAX = 2.4;

	function canZoomOut(): boolean {
		return zoomed || !inGallery();
	}

	function canZoomIn(): boolean {
		return cam.s < fitCam.s * ZOOM_MAX - 0.002;
	}

	/**
	 * Zoom about a screen point and leave that point exactly where it was. The
	 * camera is deliberately not clamped here: clamping re-centres a page that
	 * fits, and that is what walked the page away from the pointer. Anchored
	 * zooming is self-limiting, because the page grows out from the point under
	 * the finger and shrinks back into it.
	 */
	function zoomTo(from: Camera, factor: number, x: number, y: number, smooth = true) {
		const base = frameCurrent();
		const target = anchorZoom(from, factor, { x, y });
		const scale = Math.min(base.s * ZOOM_MAX, Math.max(base.s, target.s));
		// "Settle onto the fit" only when the pinch comes *down* from a zoom, where a
		// hair above the fit is a rounding artefact worth cleaning up. When it comes
		// *up* off the fit, a hair above is exactly where the pointer is; snapping it
		// back is what left a trackpad pinch (a run of hair-above-fit steps) stuck at
		// the fit and unable to zoom in at all.
		const next = factor < 1 ? settle({ ...target, s: scale }, base) : { ...target, s: scale };
		if (smooth) moveTo(next);
		else setCamera(next, false);
	}

	function zoom(direction: Direction) {
		interacted = true;
		clearEdge();
		clearPull();
		if (direction > 0 && stop === 'shelf') {
			returnFromGallery();
			return;
		}
		if (direction < 0 && !zoomed) {
			// Zooming out past a whole page is how the whole paper is reached, so
			// the ladder's last rung is the contact sheet, not a wall.
			if (!inGallery()) goShelf();
			return;
		}
		zoomTo(cam, direction > 0 ? 1.22 : 0.82, viewport.w / 2, viewport.h / 2);
	}

	/** The page under a point, in stage coordinates. */
	function pageAt(x: number, y: number): string | null {
		const rect = host?.getBoundingClientRect();
		const hit = document.elementFromPoint(x + (rect?.left ?? 0), y + (rect?.top ?? 0));
		return hit?.closest('[data-page]')?.getAttribute('data-page') ?? null;
	}

	function zoomAround(factor: number, x: number, y: number) {
		interacted = true;
		clearEdge();
		clearPull();
		if (factor > 1 && stop === 'shelf') {
			// Zooming in from the contact sheet opens the page under the pointer,
			// not whichever page was open before the gallery.
			const key = pageAt(x, y);
			if (key) jumpTo(key);
			else returnFromGallery();
			return;
		}
		// Zooming out from a page that is already whole is how the contact sheet
		// is reached, on the wheel as well as on the button.
		if (factor < 1 && !zoomed && !inGallery()) {
			goShelf();
			return;
		}
		zoomTo(cam, factor, x, y, false);
	}

	// ---- the magazine leaf --------------------------------------------------

	let flipStartedAt = 0;
	let flipFromP = 0;
	let flipPreview: 'drag' | 'wheel' | null = null;
	/** A pending cover-to-page open, running after the thumbnail zoom settles. */
	let coverOpenTimer: ReturnType<typeof setTimeout> | undefined;
	function cancelCoverOpen() {
		clearTimeout(coverOpenTimer);
		coverOpenTimer = undefined;
	}

	function previewLeaf(dir: Direction, progress: number, input: 'drag' | 'wheel') {
		if (reduced || (flip && !flipPreview)) return;
		if (!flip || flip.dir !== dir) flip = flipTarget(geom, pos(), cam, dir);
		flipPreview = input;
		flip = { ...flip, p: Math.min(0.75, progress) };
		if (flip.camFrom && flip.camTo) {
			cam = travelCameras(viewport, flip.camFrom, flip.camTo, flip.p);
		}
	}

	function finishPreview() {
		if (!flip || !flipPreview) return;
		flipFromP = flip.p;
		flipPreview = null;
		flipStartedAt = performance.now();
		requestAnimationFrame(runFlip);
	}

	function cancelPreview() {
		if (!flip || !flipPreview) return;
		const from = flip.p;
		const start = performance.now();
		flipPreview = null;
		const retract = (now: number) => {
			if (!flip) return;
			const q = Math.min(1, (now - start) / 200);
			flip = { ...flip, p: from * (1 - q) };
			if (flip.camFrom && flip.camTo) {
				cam = travelCameras(viewport, flip.camFrom, flip.camTo, flip.p);
			}
			if (q < 1) requestAnimationFrame(retract);
			else flip = null;
		};
		requestAnimationFrame(retract);
	}

	/**
	 * Turn one leaf. A spread turn only moves the leaf; an opening or closing
	 * turn moves the camera as well, so the book opens out of the cover instead
	 * of cutting to the spread.
	 */
	function turn(dir: Direction) {
		if (mode !== 'magazine') return;
		cancelCoverOpen();
		if (flip) {
			queuedTurn = dir;
			return;
		}
		clearEdge();
		clearPull();
		const target = flipTarget(geom, pos(), cam, dir);
		lastFocusIndex = Math.max(0, target.to);
		if (reduced) {
			applyFlipLanding(target.to);
			return;
		}
		// An ordinary turn only moves the leaf; the camera stays on the book.
		if (!target.camFrom && !target.camTo) animating = false;
		flip = target;
		flipStartedAt = performance.now();
		flipFromP = 0;
		requestAnimationFrame(runFlip);
	}

	function runFlip(now: number) {
		if (!flip) return;
		const v = Math.min(1, (now - flipStartedAt) / (FLIP_DURATION_MS * (1 - flipFromP)));
		const eased = flipEased(v);
		const step = stepFlip(flip, flipFromP, eased);
		if (flip.camFrom && flip.camTo) cam = travelCameras(viewport, flip.camFrom, flip.camTo, step.p);
		flip = { ...flip, ...step };
		if (v < 1) requestAnimationFrame(runFlip);
		else applyFlipLanding(flip.to);
	}

	function applyFlipLanding(to: number) {
		const landing = flipLanding(geom, to);
		flip = null;
		flipPreview = null;
		animating = false;
		cover = landing.cover;
		gi = landing.gi;
		stop = 'group';
		cam = landing.cam;
		pull = { x: 0, y: 0 };
		const queued = queuedTurn;
		queuedTurn = null;
		if (queued) requestAnimationFrame(() => turn(queued));
	}

	// ---- input --------------------------------------------------------------

	function stageSpan(): number {
		return Math.min(viewport.w, viewport.h);
	}

	function edgeAt(axis: Axis, dir: Direction): boolean {
		return readerModel.edgeAt(currentBox(), cam, viewport, axis, dir);
	}

	function armEdge(axis: Axis, dir: Direction) {
		const page = currentPageIndex();
		if (edgeArmed(edgeIntent, axis, dir, page)) {
			clearEdge();
			pull = { x: 0, y: 0 };
			step(dir);
			return;
		}
		edgeIntent = { axis, dir, page };
		const label = nextLabel(dir, geom, pos(), mode);
		edgeHint = label
			? `Swipe again for ${label}`
			: dir > 0
				? 'End of this edition'
				: 'Beginning of this edition';
		pull = {
			x: axis === 'x' ? -dir * 12 : 0,
			y: axis === 'y' ? -dir * 12 : 0
		};
		clearTimeout(pullTimer);
		pullTimer = setTimeout(() => {
			pull = { x: 0, y: 0 };
			pullSettling = true;
			setTimeout(() => (pullSettling = false), 300);
		}, 130);
	}

	function clearPull() {
		pull = { x: 0, y: 0 };
		pullSettling = false;
	}

	function turnFromWheel(event: WheelEvent) {
		const delta = axisOfDelta(event.deltaX, event.deltaY);
		if (!delta) return;
		const result = feedRun(wheelRun, delta.axis, delta.dir, delta.amount, false, TURN_TRAVEL);
		wheelRun = result.run;
		quietWheel(() => {
			if (flipPreview === 'wheel') cancelPreview();
		});
		if (mode === 'magazine') {
			// A wheel run lifts the leaf, not the entire book. Its momentum tail
			// remains spent until quiet, so it cannot turn a second spread.
			if (result.phase === 'pull' && delta.axis === 'x') {
				previewLeaf(delta.dir, (result.run.travel / TURN_TRAVEL) * 0.5, 'wheel');
			} else if (result.phase === 'turn') {
				if (flipPreview === 'wheel') finishPreview();
				else turn(delta.dir);
			}
			return;
		}
		if (result.phase === 'turn') {
			pull = { x: 0, y: 0 };
			step(delta.dir);
		} else if (result.phase === 'pull') {
			const offset = pullFor(result.run, stageSpan(), PULL_LIMIT);
			pull = { x: delta.axis === 'x' ? offset : 0, y: delta.axis === 'y' ? offset : 0 };
		} else {
			pull = { x: 0, y: 0 };
		}
	}

	/** The box a pan may travel in. Single page scrolls the whole stack. */
	function panBox(): Box {
		if (mode === 'single' && stop === 'group') return desk.bounds;
		return currentBox();
	}

	function panBy(dx: number, dy: number) {
		const box = panBox();
		const next = clampCamera({ ...cam, x: cam.x - dx, y: cam.y - dy }, box, viewport, {
			x: 24,
			y: 24
		});
		setCamera(next, false);
	}

	function wheelEdge(event: WheelEvent) {
		const delta = axisOfDelta(event.deltaX, event.deltaY);
		if (!delta) return;
		const result = feedRun(wheelRun, delta.axis, delta.dir, delta.amount, true, TURN_TRAVEL);
		wheelRun = result.run;
		quietWheel();
		if (result.phase === 'turn') armEdge(delta.axis, delta.dir);
	}

	/** Reset the wheel run after quiet, then run the caller's own cleanup. */
	function quietWheel(after?: () => void) {
		clearTimeout(wheelTimer);
		wheelTimer = setTimeout(() => {
			wheelRun = null;
			pull = { x: 0, y: 0 };
			pullSettling = false;
			if (after) after();
		}, QUIET_MS);
	}

	/**
	 * A wheel run that closed the reader is the paper's own prior-page run, and
	 * its momentum tail is still arriving when the reader unmounts. Left alone,
	 * that tail turns the page you just came back to. Mute the paper's wheel
	 * until the tail is actually quiet, then hand control back — the mute is
	 * renewed by every event, so it can never expire mid-tail.
	 */
	let wheelMuted = false;
	let muteTimer: ReturnType<typeof setTimeout> | undefined;

	function muteWheel() {
		wheelMuted = true;
		// Start from a fresh run: a spent run must not count toward a turn.
		wheelRun = null;
		pull = { x: 0, y: 0 };
		clearTimeout(muteTimer);
		muteTimer = setTimeout(() => (wheelMuted = false), QUIET_MS);
	}

	function onWheel(event: WheelEvent) {
		if (openItem) return;
		if (wheelMuted) {
			event.preventDefault();
			interacted = true;
			clearTimeout(muteTimer);
			muteTimer = setTimeout(() => (wheelMuted = false), QUIET_MS);
			return;
		}
		event.preventDefault();
		interacted = true;
		if (event.ctrlKey || event.metaKey) {
			// Measure against the stage itself: the bar may be one row or two, and
			// the pointer must zoom the paper under it, not the paper plus the bar.
			const rect = host?.getBoundingClientRect();
			// The step follows the wheel's own size, so a trackpad nudge is a
			// small change and one mouse notch is a readable one. A fixed step per
			// event made a fast trackpad jump straight to the ceiling.
			const step = Math.max(-0.2, Math.min(0.2, -event.deltaY * 0.0022));
			clearTimeout(zoomTimer);
			zoomTimer = setTimeout(() => (zoomStop = false), QUIET_MS);
			if (zoomStop) return;
			const before = stop;
			zoomAround(
				Math.exp(step),
				event.clientX - (rect?.left ?? 0),
				event.clientY - (rect?.top ?? 0)
			);
			// A single pinch cannot cross the overview/reading stop and then
			// magnify a page corner before the reader has seen the fitted spread.
			if (stop !== before) zoomStop = true;
			return;
		}
		if (mode === 'magazine' && cover) {
			// A scrollable cover scrolls its page list under the pointer; the
			// leaf only turns from the cover's own margin.
			const grid = coverGrid(event.target);
			if (grid) {
				grid.scrollTop += event.deltaY;
				return;
			}
		}
		if (mode === 'single' && stop === 'group') {
			panBy(event.deltaX, event.deltaY);
			scheduleSnap();
			return;
		}
		if (stop === 'shelf') {
			panBy(event.deltaX, event.deltaY);
			return;
		}
		if (zoomed) {
			const delta = axisOfDelta(event.deltaX, event.deltaY);
			if (!delta) return;
			if (edgeAt(delta.axis, delta.dir)) wheelEdge(event);
			else {
				clearEdge();
				wheelRun = null;
				panBy(event.deltaX, event.deltaY);
			}
			return;
		}
		turnFromWheel(event);
	}

	function scheduleSnap() {
		clearTimeout(snapTimer);
		snapTimer = setTimeout(() => {
			if (mode !== 'single' || stop !== 'group' || flip) return;
			const found = nearestTop(desk.sheets, cam, 44);
			if (found.distance < Math.min(viewport.h * 0.34, pageSize.h * cam.s * 0.42)) {
				const sheet = desk.sheets[found.index];
				gi = found.index;
				moveTo(topAligned(sheet, viewport, cam.s, { x: 24, y: 44 }));
			} else {
				updateActiveFromScroll();
			}
		}, 170);
	}

	function updateActiveFromScroll() {
		if (mode !== 'single' || stop !== 'group') return;
		const found = nearestTop(desk.sheets, cam, viewport.h * 0.42);
		if (found.index !== gi) gi = found.index;
	}

	interface DragState {
		x: number;
		y: number;
		id: number;
		moved: boolean;
		cam: Camera;
		/** A scrollable cover contents grid the drag started on. */
		grid: HTMLElement | null;
	}
	let drag: DragState | null = null;

	/**
	 * A scrollable cover contents grid under a target, when the cover is open.
	 * Null otherwise: only the scroll fallback ever scrolls, and a grid that
	 * fits its pages has nothing to scroll.
	 */
	function coverGrid(target: EventTarget | null): HTMLElement | null {
		if (mode !== 'magazine' || !cover) return null;
		const grid = (target as Element | null)?.closest?.('[data-cover-grid]') as HTMLElement | null;
		return grid && grid.scrollHeight > grid.clientHeight + 1 ? grid : null;
	}

	// While the desk re-flows between the contact sheet and the reading layout,
	// the sheet slots glide to their new positions on the same ease as the
	// camera, so a rung change reads as one continuous move.
	let glide = $state(false);
	let glideTimer: ReturnType<typeof setTimeout> | undefined;
	function beginGlide() {
		glide = true;
		clearTimeout(glideTimer);
		glideTimer = setTimeout(() => (glide = false), 520);
	}
	/** The previous tap, for a touch double-tap that toggles the zoom. */
	let lastTap: { at: number; x: number; y: number } | null = null;
	/** Guards one toggle per gesture: a touch double tap also fires dblclick. */
	let lastToggleAt = Number.NEGATIVE_INFINITY;

	function interactive(target: EventTarget | null): boolean {
		return !!(target as Element | null)?.closest(
			'button, a, input, textarea, select, [role="button"], [contenteditable="true"]'
		);
	}

	function onPointerDown(event: PointerEvent) {
		if (event.button !== 0 || flip || interactive(event.target)) return;
		interacted = true;
		drag = {
			x: event.clientX,
			y: event.clientY,
			id: event.pointerId,
			moved: false,
			cam: { ...cam },
			grid: coverGrid(event.target)
		};
		clearEdge();
	}

	function onPointerMove(event: PointerEvent) {
		if (!drag) return;
		const dx = event.clientX - drag.x;
		const dy = event.clientY - drag.y;
		if (!drag.moved && Math.hypot(dx, dy) > 5) {
			drag.moved = true;
			(event.currentTarget as HTMLElement).setPointerCapture?.(drag.id);
		}
		if (!drag.moved) return;
		clearTimeout(snapTimer);
		const panning = stop === 'shelf' || zoomed || (mode === 'single' && stop === 'group');
		if (panning) {
			const box = panBox();
			const next = clampCamera(
				{ ...drag.cam, x: drag.cam.x + dx, y: drag.cam.y + dy },
				box,
				viewport,
				{ x: 24, y: 24 }
			);
			setCamera(next, false);
			if (mode === 'single') updateActiveFromScroll();
			return;
		}
		if (mode === 'magazine') {
			if (drag.grid && Math.abs(dy) >= Math.abs(dx)) {
				// A vertical drag on a scrollable cover scrolls the page list
				// instead of turning the leaf.
				drag.grid.scrollTop += dy;
				drag.y = event.clientY;
				return;
			}
			if (Math.abs(dx) > Math.abs(dy)) previewLeaf(dx < 0 ? 1 : -1, Math.abs(dx) / (viewport.w * 0.55), 'drag');
			else if (flipPreview === 'drag') cancelPreview();
			return;
		}
		const delta = axisOfDelta(dx, dy, 'x');
		const cap = stageSpan() * PULL_LIMIT;
		const offset = delta ? Math.max(-cap, Math.min(cap, delta.amount)) : 0;
		pull = { x: delta?.axis === 'x' ? offset : 0, y: delta?.axis === 'y' ? offset : 0 };
	}

	function onPointerUp(event: PointerEvent) {
		if (!drag) return;
		const moved = drag.moved;
		const start = drag;
		drag = null;
		const dx = event.clientX - start.x;
		const dy = event.clientY - start.y;
		if (!moved) {
			const hit = document.elementFromPoint(event.clientX, event.clientY);
			// A double tap on the paper toggles fit and 150%; a tap on a story
			// opens the story, so it is left alone.
			if (event.pointerType !== 'mouse' && !hit?.closest('[data-item]')) {
				const now = performance.now();
				const repeated =
					lastTap &&
					now - lastTap.at < 320 &&
					Math.hypot(event.clientX - lastTap.x, event.clientY - lastTap.y) < 28;
				if (repeated) {
					lastTap = null;
					const rect = host?.getBoundingClientRect();
					toggleZoomAt(
						event.clientX - (rect?.left ?? 0),
						event.clientY - (rect?.top ?? 0)
					);
					return;
				}
				lastTap = { at: now, x: event.clientX, y: event.clientY };
			}
			onStageClick(event);
			return;
		}
		if (mode === 'single' && stop === 'group') {
			scheduleSnap();
			return;
		}
		if (stop === 'shelf' || zoomed) {
			const delta = axisOfDelta(dx, dy, 'x');
			const committed = dragCommits(dx, dy, DRAG_TRAVEL);
			if (delta && committed && edgeAt(delta.axis, committed)) armEdge(delta.axis, committed);
			else {
				clearEdge();
				clearPull();
			}
			return;
		}
		const dir = dragCommits(dx, dy, DRAG_TRAVEL);
		if (mode === 'magazine') {
			if (dir && Math.abs(dx) >= Math.abs(dy)) {
				if (flipPreview === 'drag' && flip?.dir === dir) finishPreview();
				else turn(dir);
			} else cancelPreview();
			return;
		}
		if (dir) {
			clearPull();
			step(dir);
		} else {
			pull = { x: 0, y: 0 };
			pullSettling = true;
			setTimeout(() => (pullSettling = false), 300);
		}
	}

	function toggleZoomAt(x: number, y: number) {
		// A touch double tap arrives twice: once from the second pointerup and
		// once as the browser's dblclick. Only the first one is a gesture.
		const now = performance.now();
		if (now - lastToggleAt < 600) return;
		lastToggleAt = now;
		interacted = true;
		clearEdge();
		clearPull();
		if (zoomed) settleToFit();
		else zoomTo(cam, 1.5, x, y);
	}

	function onStageClick(event: PointerEvent) {
		const hit = document.elementFromPoint(event.clientX, event.clientY);
		if (!hit || interactive(hit)) return;
		const sheet = hit.closest('[data-page]');
		const key = sheet?.getAttribute('data-page') ?? '';
		if (inGallery()) {
			if (mode === 'magazine') {
				// The cover is the gallery; a tap on a contents thumbnail
				// opens its page. A tap anywhere else stays on the cover.
				if (key) {
					cover = false;
					stop = 'group';
					clearEdge();
					clearPull();
					gi = groupFor(pageIndexOf(key));
					requestAnimationFrame(() => moveTo(frameGroup(gi)));
				}
				return;
			}
			if (key) {
				// Frame the page in the reading layout. Anchoring the zoom on the
				// tap point would land the reader on a corner of the page.
				jumpTo(key);
			}
			return;
		}
		if (mode === 'magazine' && cover) return;
		if (key && !activeKeys.includes(key)) {
			jumpTo(key);
			return;
		}
		const cell = hit.closest('[data-item]');
		const headline = hit.closest('h1, h2, h3');
		if (cell && headline) {
			const itemKey = cell.getAttribute('data-item') ?? '';
			const found = edition.items.find(
				(candidate) => `${candidate.sectionKey}:${candidate.position}` === itemKey
			);
			if (found) void openArticle(found);
		}
	}

	function onKey(event: KeyboardEvent) {
		if (openItem) return;
		interacted = true;
		if (event.defaultPrevented) return;
		if (event.metaKey || event.ctrlKey || event.altKey) return;
		const target = event.target as HTMLElement | null;
		if (target && /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName)) return;

		const headline = target?.closest('h1, h2, h3');
		if (headline && (event.key === 'Enter' || event.key === ' ')) {
			event.preventDefault();
			const sheet = headline.closest('[data-page]');
			if (stop === 'shelf') {
				if (sheet) jumpTo(sheet.getAttribute('data-page') ?? '');
				return;
			}
			const cell = headline.closest('[data-item]');
			const itemKey = cell?.getAttribute('data-item') ?? '';
			const found = edition.items.find(
				(candidate) => `${candidate.sectionKey}:${candidate.position}` === itemKey
			);
			if (found) void openArticle(found);
			return;
		}

		if (event.key === 'Escape') {
			event.preventDefault();
			if (settingsOpen) {
				settingsOpen = false;
				return;
			}
			if (returnTo) {
				returnJump();
				return;
			}
			if (mode !== 'magazine' && stop === 'group' && zoomed) {
				settleToFit();
				return;
			}
			if (mode !== 'magazine' && stop === 'group') {
				goShelf();
				return;
			}
			if (mode === 'magazine' && cover) turn(1);
			return;
		}

		if (mode === 'single' && stop === 'group') {
			if (event.key === 'ArrowLeft') {
				event.preventDefault();
				goPage(gi - 1);
			} else if (event.key === 'ArrowRight') {
				event.preventDefault();
				goPage(gi + 1);
			} else if (event.key === 'ArrowDown' || event.key === 'PageDown') {
				event.preventDefault();
				// At fit, down means the next page. Zoomed in, it means scroll.
				if (zoomed) {
					panBy(0, event.key === 'PageDown' ? viewport.h * 0.8 : viewport.h * 0.34);
					scheduleSnap();
				} else goPage(gi + 1);
			} else if (event.key === 'ArrowUp' || event.key === 'PageUp') {
				event.preventDefault();
				if (zoomed) {
					panBy(0, event.key === 'PageUp' ? -viewport.h * 0.8 : -viewport.h * 0.34);
					scheduleSnap();
				} else goPage(gi - 1);
			}
			return;
		}

		if (mode === 'magazine') {
			if (event.key === 'ArrowLeft') {
				event.preventDefault();
				turn(-1);
			} else if (event.key === 'ArrowRight') {
				event.preventDefault();
				turn(1);
			} else if (zoomed && (event.key === 'ArrowUp' || event.key === 'ArrowDown')) {
				event.preventDefault();
				panBy(0, event.key === 'ArrowDown' ? 140 : -140);
			}
			return;
		}

		if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
			// Arrows read the paper in reading order, the way the finger does.
			event.preventDefault();
			step(event.key === 'ArrowDown' ? 1 : -1, 'y');
			return;
		}

		const dirs: Record<string, [number, number]> = {
			ArrowLeft: [-1, 0],
			ArrowRight: [1, 0]
		};
		const dir = dirs[event.key];
		if (!dir) return;
		event.preventDefault();
		// In the newspaper, left and right always turn; a zoomed page is
		// explored with the wheel and the drag, not the keys.
		if (stop === 'shelf') {
			const next = stepTarget(desk.groups.length, desk.groupBoxes, gi, dir[0], dir[1]);
			if (next === null) {
				flash(dir[0] > 0 ? 'End of this edition' : 'Beginning of this edition');
				return;
			}
			goGroup(next, false);
			return;
		}
		step(dir[0] > 0 ? 1 : -1, 'x');
	}

	// ---- settings and the article reader -----------------------------------

	let saveState = $state<'idle' | 'saving' | 'saved' | 'failed'>('idle');
	let returnTo = $state<{
		settings: ReaderSettings;
		stop: 'shelf' | 'group';
		gi: number;
		cover: boolean;
		cam: Camera;
		/** The page the reader was on before following the cue. */
		label: string;
	} | null>(null);

	function setPaper(paper: PaperTone) {
		view = { ...view, paper };
		persistView(view);
	}

	function setTheme(theme: ArticleTheme) {
		view = { ...view, articleTheme: theme };
		persistView(view);
	}

	function setFont(font: ArticleFont) {
		view = { ...view, articleFont: font };
		persistView(view);
	}

	function setDefaultZoom(zoom: number) {
		view = { ...view, defaultZoom: zoom };
		persistView(view);
	}

	function setMotion(motion: MotionMode) {
		settings = { ...settings, motion };
	}

	function saveDefaultSoon() {
		clearTimeout(saveTimer);
		saveTimer = setTimeout(() => void saveDefault(), 350);
	}

	async function saveDefault() {
		saved = { ...settings };
		saveLocalSettings(saved);
		saveState = 'saving';
		saveState = (await savePrefs(settings)) ? 'saved' : 'failed';
	}

	function resetDefault() {
		settings = { ...saved };
		stop = 'group';
		cover = false;
		gi = Math.min(gi, Math.max(0, desk.groups.length - 1));
		land(false);
	}

	// ---- article overlay ----------------------------------------------------

	let openItem = $state<EditionItem | null>(null);
	let marks = $state<Mark[]>([]);
	let lastFocused: HTMLElement | null = null;

	async function openArticle(item: EditionItem) {
		lastFocused = document.activeElement as HTMLElement | null;
		openItem = item;
		if (!item.itemVersionId) return;
		marks = await loadMarks(item.itemVersionId);
	}

	async function closeArticle() {
		openItem = null;
		await tick();
		lastFocused?.focus?.();
	}

	async function createMark(mark: Omit<Mark, 'id'>): Promise<Mark | null> {
		const item = openItem;
		if (!item?.itemVersionId) return null;
		const stored = await createMarkRequest(item.itemVersionId, mark);
		if (!stored) return null;
		// 200 means the reader already had this range; keep one copy.
		marks = [...marks.filter((entry) => entry.id !== stored.id), stored].sort(
			(a, b) => a.blockIndex - b.blockIndex || a.startOffset - b.startOffset
		);
		return stored;
	}

	async function noteMark(id: string, note: string) {
		const item = openItem;
		if (!item?.itemVersionId) return;
		const stored = await noteMarkRequest(item.itemVersionId, id, note);
		// A failed call leaves the note on screen until the page is reloaded.
		if (stored) marks = marks.map((mark) => (mark.id === stored.id ? stored : mark));
	}

	async function deleteMark(id: string) {
		const item = openItem;
		if (!item?.itemVersionId) return;
		// A failed call leaves the mark; it is still in the database.
		if (await deleteMarkRequest(item.itemVersionId, id)) {
			marks = marks.filter((mark) => mark.id !== id);
		}
	}

	// ---- lifecycle ----------------------------------------------------------

	onMount(() => {
		const first = defaultSettings(window.innerWidth);
		saved = prefs ? fromPrefsPayload(prefs, first) : loadLocalSettings(first);
		settings = { ...saved };
		view = loadLocalView(defaultView());
		stop = 'group';
		cover = false;
		gi = 0;
		const remembered = readPosition(editionKey, pages.length);
		if (remembered !== null) gi = groupFor(remembered);
		mounted = true;
	});

	// Remember the page as the reader moves, so the next visit resumes here.
	$effect(() => {
		void gi;
		void cover;
		void stop;
		if (mounted && pages.length > 0) savePosition(editionKey, cover ? 0 : currentPageIndex());
	});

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

	// Fit on the first measurement and on a resize, never over a reader's zoom.
	$effect(() => {
		const width = viewport.w;
		const height = viewport.h;
		if (width === 0 || height === 0) return;
		if (!mounted || pages.length === 0 || grid === null) return;
		untrack(() => {
			if (!interacted) {
				openAtDefault();
				return;
			}
			if (flip) return;
			const zoomedNow = isMagnified(cam, frameCurrent());
			if (zoomedNow) {
				const next = clampCamera(cam, currentBox(), viewport, { x: 24, y: 24 });
				setCamera(next, false);
			} else {
				land(false);
			}
		});
	});

	$effect(() => {
		// Clear a queued turn and any transient input state when the mode changes.
		void mode;
		untrack(() => {
			edgeIntent = null;
			edgeHint = null;
			pull = { x: 0, y: 0 };
			wheelRun = null;
		});
	});
</script>

<svelte:window onkeydown={onKey} />

{#if openItem}
	<ArticleReader
		item={openItem}
		{marks}
		textSize={settings.textSize}
		theme={view.articleTheme}
		font={view.articleFont}
		timezone={edition.timezone}
		onClose={closeArticle}
		onWheelBack={muteWheel}
		onTextSize={(direction) => {
			settings = { ...settings, textSize: stepTextSize(settings.textSize, direction) };
			saveDefaultSoon();
		}}
		onTheme={setTheme}
		onFont={setFont}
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
		class="reader-surface"
		data-paper={view.paper}
		data-mode={mode}
		style="--reader-size: {paperSize}px; --reader-leading: {paperLeading}; --page-margin-x: {marginX}px; --page-margin-y: {marginY}px; --bar-h: {barHeight}px;"
	>
		<div class="bar-host" bind:clientHeight={barHeight}>
			<ReaderBar
				paperName={edition.paperName}
				{mode}
				{rangeLabel}
				pageKeys={pages.map((page) => page.key)}
				{activeKeys}
				{scaleLabel}
				canZoomOut={canZoomOut()}
				canZoomIn={canZoomIn()}
				galleryOpen={inGallery()}
				{settingsOpen}
				returnLabel={returnTo?.label ?? null}
				onMode={chooseMode}
				onJump={jumpTo}
				onGallery={onGallery}
				onZoom={zoom}
				onSettings={() => (settingsOpen = !settingsOpen)}
				onReturn={returnJump}
			/>
		</div>

		<ReaderSettingsPanel
			{settings}
			{view}
			{isDefault}
			open={settingsOpen}
			{saveState}
			onPaper={setPaper}
			onDefaultZoom={setDefaultZoom}
			onMotion={setMotion}
			onSave={saveDefault}
			onReset={resetDefault}
			onClose={() => (settingsOpen = false)}
		/>

		<!-- Where you are: one letter per section, because the letters are the spine. -->
		{#if !cover && stop === 'group'}
			<div class="section-rail" aria-label="Sections">
				{#each sections as letter (letter)}
					<button
						type="button"
						aria-pressed={lettersOf(activeKeys).includes(letter)}
						onclick={() => firstGroupOfLetter(letter)}
					>
						{letter}
					</button>
				{/each}
			</div>
		{/if}

		<div
			class="stage"
			bind:this={host}
			style="top: {barHeight}px;"
			onpointerdown={onPointerDown}
			onpointermove={onPointerMove}
			onpointerup={onPointerUp}
			onpointercancel={() => {
				drag = null;
				if (flipPreview === 'drag') cancelPreview();
				clearPull();
			}}
				onwheel={onWheel}
				ondblclick={(event) => {
					event.preventDefault();
					const rect = host?.getBoundingClientRect();
					toggleZoomAt(event.clientX - (rect?.left ?? 0), event.clientY - (rect?.top ?? 0));
				}}
				role="application"
			aria-label="The paper"
			tabindex="-1"
		>
			<div
				class="world"
				class:is-sliding={slide !== null}
				class:smooth={animating || pullSettling}
				style="transform: translate3d({cam.x + pull.x}px, {cam.y + pull.y}px, 0) scale({cam.s}); --inv: {Math.min(2.4, 1 / cam.s)};"
			>
				{#if mode === 'magazine'}
					<MagazineBook
						{flip}
						{cover}
						{narrow}
						{pageSize}
						book={spreadBox(cover ? 0 : gi)}
						spread={cover ? [null, null] : spreadPages(gi)}
						{edition}
						{pages}
						grid={gridBox}
						{targetKey}
						onOpen={openFromCover}
						onFollow={followPage}
					/>
				{:else}
					<SheetGallery
						sheets={desk.sheets}
						{pages}
						pageIndex={pageIndexOf}
						{edition}
						grid={gridBox}
						focus={mode === 'newspaper' && stop === 'group'}
						{activeKeys}
						gallery={stop === 'shelf'}
						{glide}
						labelVisible={stop === 'shelf'}
						{targetKey}
						onFollow={followPage}
					/>
				{/if}
			</div>
			{#if slide}
				{#each ['out', 'in'] as phase (phase)}
					<div
						class="page-slide"
						class:enter={phase === 'in'}
						data-axis={slide.axis}
						style:--leave-x={slide.axis === 'x' ? `${-slide.dir * 100}%` : '0%'}
						style:--leave-y={slide.axis === 'y' ? `${-slide.dir * 100}%` : '0%'}
						aria-hidden="true"
						inert
					>
						<div
							class="slide-world"
							style="transform: translate3d({(phase === 'in' ? slide.newCamera : slide.oldCamera).x}px, {(phase === 'in' ? slide.newCamera : slide.oldCamera).y}px, 0) scale({(phase === 'in' ? slide.newCamera : slide.oldCamera).s});"
						>
							<SheetGallery
								sheets={desk.sheets.filter((sheet) => (phase === 'in' ? slide?.to : slide?.from)?.includes(sheet.key))}
								{pages}
								pageIndex={pageIndexOf}
								{edition}
								grid={gridBox}
								focus={false}
								activeKeys={[]}
								labelVisible={false}
								targetKey={null}
								onFollow={followPage}
							/>
						</div>
					</div>
				{/each}
			{/if}
		</div>

		{#if edgeHint}
			<p class="edge-hint" data-side={edgeIntent?.dir === -1 ? 'left' : 'right'} role="status">
				{edgeHint}
			</p>
		{/if}

		{#if flashMessage}
			<p class="flash" role="status">{flashMessage}</p>
		{/if}

		<p class="help" aria-hidden="true">
			{#if mode === 'magazine'}
				{cover ? 'Turn the cover, or tap a page.' : 'Arrow keys turn. Esc steps out.'}
			{:else if stop === 'shelf'}
				Pick a page, or use the arrows.
			{:else if mode === 'single'}
				Scroll the stack. ← → jump pages. Esc opens all pages.
			{:else}
				Arrow keys move the way they point. Esc opens all pages.
			{/if}
		</p>
	</div>

	<!-- Print is a separate output: white stock, black ink, semantic order. -->
	<div class="print-edition" aria-hidden="true">
		<EditionPage {...data} />
	</div>
{/if}

<style>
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
	.world {
		position: absolute;
		top: 0;
		left: 0;
		transform-origin: 0 0;
		will-change: transform;
	}
	.world.smooth {
		transition: transform 420ms cubic-bezier(0.16, 0.84, 0.3, 1);
	}
	.world.is-sliding {
		visibility: hidden;
	}
	.page-slide {
		position: absolute;
		inset: 0;
		pointer-events: none;
		animation: page-leave 340ms ease-in-out both;
	}
	.page-slide.enter {
		animation-name: page-enter;
	}
	.slide-world {
		position: absolute;
		transform-origin: 0 0;
	}
	@keyframes page-leave {
		to { transform: translate3d(var(--leave-x), var(--leave-y), 0); }
	}
	@keyframes page-enter {
		from { transform: translate3d(calc(-1 * var(--leave-x)), calc(-1 * var(--leave-y)), 0); }
	}
	.section-rail {
		position: fixed;
		top: 50%;
		left: 0;
		z-index: 44;
		display: flex;
		flex-direction: column;
		gap: 4px;
		transform: translateY(-50%);
		padding-left: 4px;
	}
	.section-rail button {
		width: 24px;
		padding: 9px 0;
		border: 1px solid rgb(244 236 217 / 0.16);
		border-left: 0;
		border-radius: 0 7px 7px 0;
		background: rgb(28 25 21 / 0.5);
		color: rgb(244 236 217 / 0.55);
		font: 650 9.5px/1 system-ui, -apple-system, sans-serif;
		letter-spacing: 0.14em;
		cursor: pointer;
		backdrop-filter: blur(10px);
		transition:
			background 150ms ease,
			color 150ms ease;
	}
	.section-rail button:hover {
		color: #fff8e9;
		background: rgb(244 236 217 / 0.12);
	}
	.section-rail button[aria-pressed='true'] {
		background: #efe4cf;
		color: #241f18;
		border-color: transparent;
	}
	.edge-hint {
		position: fixed;
		top: 50%;
		z-index: 44;
		max-width: 190px;
		padding: 9px 13px;
		border: 1px solid rgb(255 255 255 / 0.12);
		border-radius: 10px;
		background: rgb(24 21 17 / 0.92);
		color: #f2e8d4;
		font-size: 11px;
		line-height: 1.45;
		pointer-events: none;
		transform: translateY(-50%);
		backdrop-filter: blur(14px);
	}
	.edge-hint[data-side='right'] {
		right: 16px;
	}
	.edge-hint[data-side='left'] {
		left: 16px;
		text-align: right;
	}
	.flash {
		position: fixed;
		right: 14px;
		bottom: 14px;
		z-index: 44;
		margin: 0;
		padding: 8px 11px;
		border: 1px solid rgb(255 255 255 / 0.12);
		border-radius: 9px;
		background: rgb(24 21 17 / 0.92);
		color: #f2e8d4;
		font-size: 11px;
		pointer-events: none;
	}
	.help {
		position: absolute;
		left: 50%;
		bottom: 8px;
		z-index: 43;
		/* Decoration: a tap here belongs to the paper underneath it. */
		pointer-events: none;
		max-width: min(560px, calc(100vw - 32px));
		margin: 0;
		transform: translateX(-50%);
		color: rgb(244 236 217 / 0.42);
		font-size: 10px;
		letter-spacing: 0.06em;
		text-align: center;
		pointer-events: none;
	}
	.section-rail button:focus-visible {
		outline: 2px solid #e3b978;
		outline-offset: 1px;
	}
	.print-edition {
		display: none;
	}
	@media (max-width: 700px) {
		.section-rail {
			display: none;
		}
		.help {
			display: none;
		}
	}
	@media (prefers-reduced-motion: reduce) {
		.world.smooth {
			transition: none;
		}
	}
	@media print {
		.reader-surface,
		.bar-host,
		.flash,
		.edge-hint,
		.help,
		.section-rail {
			display: none !important;
		}
		.print-edition {
			display: block;
		}
	}
</style>
