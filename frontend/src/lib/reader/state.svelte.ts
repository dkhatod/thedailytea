/**
 * The reader's model: what the paper is showing, and where the camera is.
 *
 * Every piece of state the reader owns lives here, with the derived values and
 * the geometry that read it. The layers above are a DAG: `commands/*` mutate
 * this, `input.ts` calls the commands, and `Reader.svelte` renders it. Nothing
 * here imports a command or an input handler, so the model can be built and
 * tested on its own (docs/reader.md).
 */
import { frameForWidth, planUrlForFrame, PRINT_FRAME_ID } from '../layout/frames';
import type { EditionItem, EditionPageData, PageBox } from '../layout/types';
import { pageBox, placedPages, type DrawnPage } from '../layout/page';
import { planFrame, planPages } from '../curated/reader';
import type { ReaderPagePlan } from '../curated/page-plan';
import type { PassageTarget, PrintedPassage } from './printedPassage';
import { paperToneCss } from './paperTone';
import type { Mark } from './marks';
import { mapFramePosition } from './frameContinuity';
import { sheetKeyOf } from './sheetKey';
import { deskLayout, type Desk } from './desk';
import { isMagnified, nearestTop, type Box, type Camera, type Pad, type Viewport } from './camera';
import * as readerModel from './readerModel';
import type { PageRef, ReaderGeom, ReaderPos } from './readerModel';
import type { Flip } from './flip';
import { groupLabel } from './groups';
import type { EdgeIntent, GestureRun } from './gestures';
import {
	defaultSettings,
	defaultView,
	fromPrefsPayload,
	isDefaultSettings,
	modeOf,
	PAIR_MIN_WIDTH,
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
import { savePrefs } from '../api/prefs';
import { tick } from 'svelte';
import {
	createMark as createMarkRequest,
	deleteMark as deleteMarkRequest,
	loadMarks,
	noteMark as noteMarkRequest
} from '../api/highlights';
import { loadSource } from '../api/itemVersions';
import { markRead, recordRead, type ReadAct } from '../api/reads';
import { nextDepthStep, quickLeave, seenItemIds } from './memory';
import { landingOf, openLanding } from './landing';
import { MOVE_END_MS, motionCss, prefersStill } from './motion';
import type { CoverFlight, Slide } from './overlays';

const ZOOM_MAX = 2.4;

type LeafMotion =
	| { leaf: Flip; phase: 'drag' | 'wheel' }
	| { leaf: Flip; phase: 'turn' | 'retract'; startedAt: number; fromP: number };

/** Frames only exist in a browser; the model must build where they do not. */
function cancelFrame(id: number) {
	if (id) globalThis.cancelAnimationFrame?.(id);
}

export class ReaderState {
	/**
	 * The server payload. Assigned in the constructor, before any derived value is
	 * read, so the getter below is what the rest of the class talks to.
	 *
	 * Proxy state, not a plain field: the reader writes one field into it after the page
	 * loads (the plan, `loadPlan`), and every sheet and the print output read that field
	 * from the payload they are given. A plain field would freeze them on the payload the
	 * server sent.
	 */
	source = $state<EditionPageData>()!;
	prefs: ReaderPrefsPayload | null = null;

	// ---- the edition -------------------------------------------------------

	get edition() {
		return this.source.edition;
	}

	/**
	 * The curated plan, once it arrives: the one field that decides which page source the
	 * reader draws (ADR-0089 §7). Every stored edition the API serves is current curated and
	 * has one; a local sample edition without a plan draws its own fixture payload.
	 *
	 * It is a field *of the payload*, and the payload is proxy state, so the plan that
	 * arrives after the reader mounts (`loadPlan`) reaches this derived value, the sheets
	 * and the print output at once.
	 */
	get plan(): ReaderPagePlan | null {
		return this.edition.pagePlan ?? null;
	}
	/** The plan read `load()` started, so a caller can wait for the page source to settle. */
	planRead: Promise<void> = Promise.resolve();
 printPlan = $state<ReaderPagePlan | null>(null);
 pendingFrame = $state<ReaderPagePlan | null>(null);
 private awaitingInitialPlan = false;
 frameNotice = $state<string | null>(null);
 printNotice = $state<string | null>(null);
 printedPassage = $state<PrintedPassage | null>(null);
 returnNotice = $state<string | null>(null);
 returnPassage = $state<PassageTarget | null>(null);
 lastPassage: PassageTarget | null = null;
 private frameIntent = 0;
 private requestedFrame: string | null = null;
	readonly pages = $derived(this.plan ? planPages(this.plan) : placedPages(this.edition));
	readonly grid = $derived(pageBox(this.edition));
	readonly pageSize = $derived(
		this.plan
			? { w: planFrame(this.plan).width_px, h: planFrame(this.plan).height_px }
			: {
					w: this.edition.geometry?.widthPx ?? 794,
					h: this.edition.geometry?.heightPx ?? 1123
				}
	);
	readonly gridBox = $derived<PageBox>(
		this.grid ?? {
			columns: 12,
			gutter_px: 12,
			content_width_px: 674,
			content_height_px: 987,
			size_px: 17,
			row_px: 26,
			rows: 37
		}
	);
	readonly marginX = $derived(
		Math.max(24, (this.pageSize.w - (this.grid?.content_width_px ?? 674)) / 2)
	);
	readonly marginY = $derived(
		Math.max(24, (this.pageSize.h - (this.grid?.content_height_px ?? 987)) / 2)
	);
	/** Where this reader stopped, per edition; the storage key lives in persistence. */
	readonly editionKey = $derived(`${this.edition.paperName}|${this.edition.localDate}`);

	// ---- the surface -------------------------------------------------------

	/**
	 * The stage element. Reactive, not merely a field: the component's measure
	 * effect depends on it, and a plain field would never re-run that effect when
	 * the binding lands.
	 */
	host = $state<HTMLDivElement | null>(null);
	barHeight = $state(58);
	viewport = $state<Viewport>({ w: 1440, h: 900 });
	private resizeZoomRatio: number | null = null;
	private frameZoomRatio: number | null = null;
	mounted = $state(false);
	/** True once the reader has touched the paper: fit no longer overrides a zoom. */
	interacted = false;

	// ---- settings ----------------------------------------------------------

	settings = $state<ReaderSettings>(defaultSettings(1024));
	saved = $state<ReaderSettings>(defaultSettings(1024));
	view = $state<ReaderView>(defaultView());
	settingsOpen = $state(false);
	saveState = $state<'idle' | 'saving' | 'saved' | 'failed'>('idle');
	/** The system's own stillness request, live: the saved setting defers to it. */
	systemStill = $state(false);

	readonly mode = $derived(modeOf(this.settings));
	readonly isDefault = $derived(isDefaultSettings(this.settings, this.saved));
	readonly reduced = $derived(prefersStill(this.settings.motion, { matches: this.systemStill }));
	readonly paperSize = $derived(this.grid?.size_px ?? 17);
	readonly paperLeading = $derived(this.grid ? this.gridBox.row_px / this.grid.size_px : 1.42);
	readonly narrow = $derived(this.viewport.w < PAIR_MIN_WIDTH);
	readonly style = $derived(
		`--reader-size: ${this.paperSize}px; --reader-leading: ${this.paperLeading};` +
			` --page-margin-x: ${this.marginX}px; --page-margin-y: ${this.marginY}px;` +
			` --bar-h: ${this.barHeight}px; ${paperToneCss(this.view.paper)} ${motionCss()}`
	);

	// ---- the rung ----------------------------------------------------------

	/** The outer rung: the contact sheet, or the magazine's cover. */
	stop = $state<'shelf' | 'group'>('group');
	gi = $state(0);
	cover = $state(false);

	/** In the magazine the gallery is the cover; in the other modes it is the contact sheet. */
	readonly gallery = $derived(this.mode === 'magazine' ? this.cover : this.stop === 'shelf');
	lastFocusIndex = $state(0);

	/** The desk's shape follows the presentation. Magazine is one bound run. */
	readonly desk = $derived.by<Desk>(() => {
		const keys = this.pages.map((page) => page.key);
		if (this.mode === 'magazine') {
			if (this.narrow) {
				// One page per turn. A spread at phone width lands near 0.18 scale,
				// which nobody can read, so the leaf turns a whole page instead.
				return deskLayout(keys, this.pageSize, 1, { columns: Math.max(1, keys.length), gap: 0 });
			}
			// A closed book opens on the inside cover, so slot 0 is the cover leaf
			// and page 1. Every later spread carries two pages, so the cover folds
			// onto the title opening instead of onto the first story.
			const slots = ['', ...keys];
			return deskLayout(slots, this.pageSize, 2, {
				columns: Math.max(1, slots.length),
				gap: 0,
				joinPairs: true
			});
		}
		if (this.mode === 'single') {
			return this.stop === 'shelf'
				? deskLayout(keys, this.pageSize, 1, { columns: keys.length > 6 ? 3 : 2, gap: 56 })
				: deskLayout(keys, this.pageSize, 1, { columns: 1, gap: 56 });
		}
		if (this.narrow) {
			return deskLayout(keys, this.pageSize, 1, {
				columns: this.stop === 'shelf' ? (keys.length > 6 ? 3 : 2) : 1,
				gap: 56
			});
		}
		// Reading keeps two pages side by side, so a spread is never a pair that
		// straddles a row. The gallery re-flows the same sheets into a contact
		// sheet, which is the only place the paper is seen whole.
		if (this.stop === 'shelf') {
			return deskLayout(keys, this.pageSize, 2, { columns: keys.length > 4 ? 3 : 2, gap: 56 });
		}
		return deskLayout(keys, this.pageSize, 2, { columns: 2, gap: 56 });
	});

	/** Everything the geometry needs, gathered once so the model stays pure. */
	readonly geom = $derived<ReaderGeom>({
		pages: this.pages,
		desk: this.desk,
		viewport: this.viewport,
		mode: this.mode,
		narrow: this.narrow,
		pageSize: this.pageSize
	});

	/** Lookups by key, built once. A linear scan per sheet was quadratic. */
	readonly pageIndexByKey = $derived(
		new Map(this.pages.map((page, index) => [page.key, index]))
	);
	readonly sectionTitles = $derived(
		new Map(this.edition.layout.sections.map((section) => [section.key, section.title]))
	);

	readonly activeKeys = $derived(
		this.cover ? [] : this.spreadKeys(this.stop === 'shelf' ? this.lastFocusIndex : this.gi)
	);
	readonly rangeLabel = $derived(
		this.cover
			? 'Cover'
			: this.stop === 'shelf'
				? 'All pages'
				: groupLabel(this.spreadKeys(this.gi))
	);
	/** The one line of instruction the chrome prints for the current rung. */
	readonly helpText = $derived(
		this.mode === 'magazine'
			? this.cover
				? 'Turn the cover, or tap a page.'
				: 'Arrow keys turn. Esc steps out.'
			: this.stop === 'shelf'
				? 'Pick a page. Esc returns.'
				: this.mode === 'single'
					? 'Scroll the stack. ← → jump pages. Esc opens all pages.'
					: 'Arrow keys move the way they point. Esc opens all pages.'
	);

	// ---- the camera --------------------------------------------------------

	cam = $state<Camera>({ x: 0, y: 0, s: 1 });
	/** True while a pinch is settling: it rides a shorter beat than a turn. */
	zoomMove = $state(false);
	/** How long the pinch beat runs this time: longer for a zoom in. */
	zoomMs = $state(260);
	animating = $state(false);
	/** The desk glide that rides with the camera on a rung change. */
	glide = $state(false);
	readonly fitCam = $derived(this.frameCurrent());
	readonly zoomed = $derived(isMagnified(this.cam, this.fitCam));
	readonly scaleLabel = $derived(
		this.cover
			? 'Fit'
			: this.stop === 'shelf'
				? 'All'
				: this.zoomed
					? `${Math.round((this.cam.s / this.fitCam.s) * 100)}%`
					: 'Fit'
	);

	// ---- transient motion --------------------------------------------------

	/** Visual leaf motion is independent of the pointer or wheel driving it. */
	leafMotion = $state<LeafMotion | null>(null);
	leafRaf = 0;
	get flip(): Flip | null {
		return this.leafMotion?.leaf ?? null;
	}
	get flipPreview(): 'drag' | 'wheel' | null {
		const phase = this.leafMotion?.phase;
		return phase === 'drag' || phase === 'wheel' ? phase : null;
	}
	queuedTurn: -1 | 1 | null = null;
	slide = $state<Slide | null>(null);
	hero = $state<CoverFlight | null>(null);
	heroRaf = 0;
	/** A pending/visible native gallery snapshot; not render state. */
	scene: { transition: ViewTransition; commit: () => void; cleanup: () => void } | null = null;
	zoomTarget: Camera | null = null;
	zoomRaf = 0;
	zoomLastT = 0;

	// ---- gesture and input state ------------------------------------------

	edgeIntent = $state<EdgeIntent | null>(null);
	edgeHint = $state<string | null>(null);
	/** The follow offset a drag or a wheel run holds the paper at. */
	pull = $state({ x: 0, y: 0 });
	pullSettling = $state(false);
	wheelRun: GestureRun | null = null;
	wheelMuted = false;
	zoomStop = false;
	drag: {
		x: number;
		y: number;
		id: number;
		moved: boolean;
		cam: Camera;
		/** A scrollable cover contents grid the drag started on. */
		grid: HTMLElement | null;
	} | null = null;
	/** The previous tap, for a touch double-tap that toggles the zoom. */
	lastTap: { at: number; x: number; y: number } | null = null;
	/** Guards one toggle per gesture: a touch double tap also fires dblclick. */
	lastToggleAt = Number.NEGATIVE_INFINITY;

	flashMessage = $state<string | null>(null);
	/** A brief arrival mark after a continuation jump. */
	targetKey = $state<string | null>(null);
	/** The rung a continuation jump came from, so the bar can offer the way back. */
	returnTo = $state<{
		settings: ReaderSettings;
		stop: 'shelf' | 'group';
		gi: number;
		cover: boolean;
		cam: Camera;
		/** The page the reader was on before following the cue. */
		label: string;
	} | null>(null);

	// ---- the article overlay ----------------------------------------------

	openItem = $state<EditionItem | null>(null);
	marks = $state<Mark[]>([]);
	/**
	 * A click states intent at once. A curated edition sends no body, so its saved
	 * version arrives after the overlay opens. The overlay reads this one field to
	 * decide between the article, a waiting note and an unavailable note.
	 */
	articleLoad = $state<'ready' | 'loading' | 'unavailable'>('ready');
	/** Plain: no view reads it. Each open or close invalidates earlier reads. */
	private openRequest = 0;
	/**
	 * The items this visit already recorded as opened (ADR-0096 §3c). Plain field, not state:
	 * nothing renders it. The API is idempotent, so this only stops a re-open from posting a
	 * second time in one visit.
	 */
	recordedReads = new Set<string>();
	/**
	 * The reading in progress, and how much of it has been written (amendment 1 §2). Plain
	 * fields, not state: nothing renders them. The visit holds the last depth sent so the
	 * decile rule costs one write per decile rather than one per scroll event.
	 */
	readVisit: { itemId: string; openedAt: number; deepest: number; sent: number } | null = null;
	/** The items this visit already recorded as seen unopened: one write each, at most. */
	recordedSeen = new Set<string>();
	lastFocused: HTMLElement | null = null;
	lastArticleControl: { item: string; sheet: string } | null = null;

	// ---- timers -----------------------------------------------------------

	timers: Record<string, ReturnType<typeof setTimeout> | undefined> = {};

	constructor(data: EditionPageData, prefs: ReaderPrefsPayload | null) {
		this.source = data;
		this.prefs = prefs;
	}

	// ---- geometry ---------------------------------------------------------

	/** The reader's position, read at the call site so each caller tracks it. */
	pos(): ReaderPos {
		return { gi: this.gi, cover: this.cover, stop: this.stop };
	}

	spreadBox(index: number): Box {
		return readerModel.spreadBox(this.geom, index);
	}

	currentBox(): Box {
		return readerModel.currentBox(this.geom, this.pos());
	}

	centreOn(box: Box, scale: number): Camera {
		return readerModel.centreOn(box, this.viewport, scale);
	}

	frameGroup(index: number): Camera {
		return readerModel.frameGroup(this.geom, index);
	}

	frameCover(): Camera {
		return readerModel.frameCover(this.geom);
	}

	singleScale(): number {
		return readerModel.singleScale(this.geom);
	}

	singlePad(): Pad {
		return readerModel.singlePad(this.narrow);
	}

	frameCurrent(): Camera {
		return readerModel.frameCurrent(this.geom, this.pos());
	}

	setViewport(next: Viewport) {
		if (next.w === this.viewport.w && next.h === this.viewport.h) return;
		const fit = this.frameCurrent().s;
		if (this.resizeZoomRatio === null) {
			this.resizeZoomRatio = fit > 0 && Number.isFinite(fit) ? this.cam.s / fit : 1;
		}
		this.viewport = next;
	}

	peekResizeZoomRatio(): number | null {
		return this.resizeZoomRatio;
	}

	takeResizeZoomRatio(): number | null {
		const ratio = this.resizeZoomRatio;
		this.resizeZoomRatio = null;
		return ratio;
	}

	takeFrameZoomRatio(): number | null {
		const ratio = this.frameZoomRatio;
		this.frameZoomRatio = null;
		return ratio;
	}

	pageIndexOf(key: string): number {
		return this.pageIndexByKey.get(key) ?? -1;
	}

	/** The section's printed name, for a sheet label or a running head. */
	sectionOf(page: DrawnPage): string {
		return this.sectionTitles.get(page.sectionKey) ?? page.sectionKey;
	}

	groupFor(pageIndex: number): number {
		return readerModel.groupFor(this.geom, pageIndex);
	}

	currentPageIndex(): number {
		return readerModel.currentPageIndex(this.geom, this.pos());
	}

	/** The page under a point, in stage coordinates. */
	pageAt(x: number, y: number): string | null {
		const rect = this.host?.getBoundingClientRect();
		const hit = document.elementFromPoint(x + (rect?.left ?? 0), y + (rect?.top ?? 0));
		return sheetKeyOf(hit) || null;
	}

	/** True for a point on chrome the reader is allowed to press. */
	interactive(target: EventTarget | null): boolean {
		return !!(target as Element | null)?.closest(
			'button, a, input, textarea, select, [role="button"], [contenteditable="true"]'
		);
	}

	/**
	 * A scrollable cover contents grid under a target, when the cover is open.
	 * Null otherwise: only the scroll fallback ever scrolls, and a grid that
	 * fits its pages has nothing to scroll.
	 */
	coverGrid(target: EventTarget | null): HTMLElement | null {
		if (this.mode !== 'magazine' || !this.cover) return null;
		const grid = (target as Element | null)?.closest?.('[data-cover-grid]') as HTMLElement | null;
		return grid && grid.scrollHeight > grid.clientHeight + 1 ? grid : null;
	}

	/**
	 * The two faces of a magazine spread, in book order. Slot 0 is
	 * [inside cover | page 1], so the cover leaf folds onto the title opening and
	 * every later spread carries the next two pages, right page odd.
	 */
	spreadPages(index: number): [PageRef, PageRef] {
		return readerModel.spreadPages(this.geom, index);
	}

	spreadKeys(index: number): string[] {
		return readerModel.spreadKeys(this.geom, index);
	}

	canZoomOut(): boolean {
		return this.zoomed || !this.gallery;
	}

	canZoomIn(): boolean {
		return this.cam.s < this.fitCam.s * ZOOM_MAX - 0.002;
	}

	/** The box a pan may travel in. Single page scrolls the whole stack. */
	panBox(): Box {
		if (this.mode === 'single' && this.stop === 'group') return this.desk.bounds;
		return this.currentBox();
	}

	/** The single-page sheet nearest a top-aligned landing. */
	nearestSheet() {
		return nearestTop(this.desk.sheets, this.cam, 44);
	}

	// ---- transient state ---------------------------------------------------

	clearEdge() {
		this.edgeIntent = null;
		this.edgeHint = null;
	}

	clearPull() {
		this.pull = { x: 0, y: 0 };
		this.pullSettling = false;
	}

	/** Kill the pinch easing: a discrete move owns the camera from here. */
	endZoomSession() {
		cancelFrame(this.zoomRaf);
		this.zoomRaf = 0;
		this.zoomTarget = null;
	}

	/** New input owns the live scene, even before a snapshot callback runs. */
	settleScene() {
		const scene = this.scene;
		if (!scene) return;
		// Release this scene's contract now; its delayed completion must not
		// clear a newer scene, and unmount may not start a replacement at all.
		scene.cleanup();
		scene.transition.skipTransition();
		scene.commit();
	}

	/** End a cover flight without a landing pose: input took the reader back. */
	settleHero() {
		this.settleScene();
		if (!this.hero) return;
		cancelFrame(this.heroRaf);
		clearTimeout(this.timers.hero);
		this.timers.hero = undefined;
		this.hero = null;
	}

	/** Run something after a delay, owning the timer so teardown can cancel it. */
	after(slot: string, ms: number, run: () => void) {
		clearTimeout(this.timers[slot]);
		this.timers[slot] = setTimeout(run, ms);
	}

	cancel(slot: string) {
		clearTimeout(this.timers[slot]);
		this.timers[slot] = undefined;
	}

	/** Every timer the reader owns, cancelled at once. */
	stopMotion() {
		this.settleScene();
		for (const slot of Object.keys(this.timers)) this.cancel(slot);
		cancelFrame(this.heroRaf);
		cancelFrame(this.leafRaf);
		this.leafRaf = 0;
		this.endZoomSession();
	}

	/**
	 * Start the desk glide that rides with a camera move. Both read their beat
	 * from reader/motion.ts, so the sheets and the camera cannot drift apart.
	 */
	beginGlide() {
		this.glide = true;
		this.after('glide', MOVE_END_MS, () => (this.glide = false));
	}

	flash(message: string) {
		this.flashMessage = message;
		this.after('flash', 1900, () => (this.flashMessage = null));
	}

	// ---- settings ----------------------------------------------------------

	setPaper(paper: PaperTone) {
		this.view = { ...this.view, paper };
		persistView(this.view);
	}

	setTheme(theme: ArticleTheme) {
		this.view = { ...this.view, articleTheme: theme };
		persistView(this.view);
	}

	setFont(font: ArticleFont) {
		this.view = { ...this.view, articleFont: font };
		persistView(this.view);
	}

	setDefaultZoom(zoom: number) {
		this.view = { ...this.view, defaultZoom: zoom };
		persistView(this.view);
	}

	settingsForMode(next: ReaderMode): ReaderSettings {
		return settingsForMode(this.settings, next);
	}

	closeSettings() {
		this.settingsOpen = false;
		if (typeof document === 'undefined') return;
		requestAnimationFrame(() => {
			document.querySelector<HTMLElement>('.reader-bar .settings')?.focus({ preventScroll: true });
		});
	}

	setTextSize(direction: -1 | 1) {
		this.settings = { ...this.settings, textSize: stepTextSize(this.settings.textSize, direction) };
		this.saveDefaultSoon();
	}

	setMotion(motion: MotionMode) {
		this.settings = { ...this.settings, motion };
	}

	saveDefaultSoon() {
		saveLocalSettings(this.settings);
		this.after('save', 600, () => void this.saveDefault());
	}

	async saveDefault() {
		this.saveState = 'saving';
		saveLocalSettings(this.settings);
		this.saved = { ...this.settings };
		this.saveState = (await savePrefs(this.settings)) ? 'saved' : 'failed';
	}

	// ---- the article overlay -----------------------------------------------

	/**
	 * Open an item. The one funnel every surface routes through, so the landing
	 * rule has one owner: an item whose story lives on a platform (a video on
	 * YouTube, a show on Spotify) goes to the platform's own page, and the paper
	 * stays open behind it. Everything else is read in the overlay.
	 */
	async openArticle(item: EditionItem, origin?: Element) {
		const landing = landingOf(item);
		if (landing.kind === 'external') {
			openLanding(landing);
			return;
		}
		const request = ++this.openRequest;
		const focused = document.activeElement as HTMLElement | null;
		const source = origin ?? focused;
		const control = source?.closest('[data-article-control]');
		const itemKey = control?.getAttribute('data-article-control') ?? source?.getAttribute('data-item');
		const matches = itemKey === item.itemId || itemKey === `${item.sectionKey}:${item.position}`;
		const sheet = source?.closest('[data-sheet]')?.getAttribute('data-sheet');
		this.lastArticleControl = matches && itemKey && sheet ? { item: itemKey, sheet } : null;
		// A pointer can open a different, non-focusable sheet. Never restore the
		// unrelated control that happened to have focus before that activation.
		this.lastFocused = origin
			? matches && (focused === control || focused?.closest('[data-item]') === origin) ? focused : null
			: control && !matches ? null : focused;
		this.openItem = item;
		this.printedPassage = null;
		this.returnNotice = null;
		this.returnPassage = null;
		this.lastPassage = null;
		this.marks = [];
		const markBatch = this.marks;
		// Every stored edition is current curated (ADR-0088 amendment 38): its detail omits
		// the body on purpose, and its pinned saved version is the body's one source. Never
		// ask for latest.
		const needsSavedBody = !item.body?.length && !!item.itemVersionId;
		this.articleLoad = needsSavedBody ? 'loading' : 'ready';
		this.finishRead();
		this.openRead(item);
		this.recordOpen(item);
		if (!item.itemVersionId) return;
		// Start both reads together, but publish each when it arrives. Marks are
		// optional; holding them must not hold the article's required body.
		const saved = needsSavedBody
			? loadSource({ kind: 'version', id: item.itemVersionId, title: item.title ?? 'Saved article' })
			: null;
		const marks = loadMarks(item.itemVersionId);
		if (saved) {
			const loaded = await saved;
			// One owner: a read that finishes after a newer open or a close owns nothing.
			if (request !== this.openRequest) return;
			if (!loaded?.item.body?.length) {
				this.articleLoad = 'unavailable';
				return;
			}
			this.openItem = { ...item, body: loaded.item.body };
			this.articleLoad = 'ready';
		}
		const found = await marks;
		// A reader can mark the published body before the optional read returns.
		// Their edit owns the marks; a late batch must not drop it.
		if (request !== this.openRequest || this.marks !== markBatch) return;
		this.marks = found;
	}

	/**
	 * Record that the article was opened from this paper (ADR-0096 §3c). Only an edition that
	 * names its id counts: the Library's reader and any edition read without an API id have
	 * none, so an item opened from search is never recorded as an outcome. A failed call is
	 * dropped on purpose.
	 */
	private recordOpen(item: EditionItem) {
		const editionId = this.source.editionId;
		if (!editionId || !item.itemId || this.recordedReads.has(item.itemId)) return;
		this.recordedReads.add(item.itemId);
		void markRead(editionId, item.itemId, this.edition.paperGeneration);
	}

	/** A new reading of the piece: how far it has been read is measured from here. */
	private openRead(item: EditionItem) {
		if (!this.source.editionId || !item.itemId) return;
		this.readVisit = { itemId: item.itemId, openedAt: Date.now(), deepest: 0, sent: 0 };
	}

	/**
	 * The deepest point the article overlay has reached, in basis points (amendment 1 §2). Sent
	 * on a rising decile only, and every depth write restates the open: the record accepts a
	 * depth only on a row whose open the same statement states (`repositories/reads.py`).
	 */
	noteDepth(depth: number) {
		const visit = this.readVisit;
		const editionId = this.source.editionId;
		if (!visit || !editionId) return;
		visit.deepest = Math.max(visit.deepest, depth);
		const step = nextDepthStep(visit.deepest, visit.sent);
		if (step === null) return;
		visit.sent = step;
		void recordRead(editionId, visit.itemId, { opened: true, depth_bp: step, paper_generation: this.edition.paperGeneration });
	}

	/**
	 * The visit's last two facts, written together: the depth the reader stopped at (the decile
	 * would have rounded it down) and, inside ten seconds, the pass that overrides that depth.
	 */
	private finishRead() {
		const visit = this.readVisit;
		const editionId = this.source.editionId;
		this.readVisit = null;
		if (!visit || !editionId) return;
		const act: ReadAct = {};
		if (visit.deepest > visit.sent) act.depth_bp = visit.deepest;
		if (quickLeave(visit.openedAt, Date.now())) act.passed = true;
		if (Object.keys(act).length === 0) return;
		void recordRead(editionId, visit.itemId, { opened: true, ...act, paper_generation: this.edition.paperGeneration });
	}

	/**
	 * The items of the page or spread on screen now, from the plan's own refs. Empty when the
	 * edition has no plan yet.
	 * edition, which has no page plan and so records no page pass (amendment 1 §14).
	 */
	itemsOnScreen(): string[] {
		if (this.cover || this.stop !== 'group') return [];
		return seenItemIds(this.geom, this.gi, this.plan);
	}

	/**
	 * Record that a page stayed on screen for its dwell without the item being opened
	 * (amendment 1 §2). One write per item per visit; a piece the reader opened is not a pass.
	 */
	recordSeen(itemIds: string[]) {
		const editionId = this.source.editionId;
		if (!editionId) return;
		for (const itemId of itemIds) {
			if (!itemId || this.recordedReads.has(itemId) || this.recordedSeen.has(itemId)) continue;
			this.recordedSeen.add(itemId);
			void recordRead(editionId, itemId, { seen: true, paper_generation: this.edition.paperGeneration });
		}
	}

	/**
	 * "Not this one": the reader's own word that the paper should not offer the piece again
	 * (amendment 1 "Answers" Q1). A quiet control, one write, monotonic on the row.
	 */
	dismiss(itemId: string) {
		const editionId = this.source.editionId;
		if (!editionId || !itemId) return;
		void recordRead(editionId, itemId, { dismissed: true, paper_generation: this.edition.paperGeneration });
	}

	async closeArticle() {
		this.openRequest++;
		this.finishRead();
		this.openItem = null;
		this.returnNotice = null;
		this.returnPassage = null;
		this.articleLoad = 'ready';
		await tick();
		const address = this.lastArticleControl;
		if (address) {
			const control = Array.from(this.host?.querySelectorAll<HTMLElement>('[data-article-control]') ?? [])
				.find((candidate) => candidate.getAttribute('data-article-control') === address.item &&
					candidate.closest('[data-sheet]')?.getAttribute('data-sheet') === address.sheet);
			(control ?? this.host)?.focus({ preventScroll: true });
		} else if (this.lastFocused?.isConnected) {
			this.lastFocused.focus({ preventScroll: true });
		} else {
			this.host?.focus({ preventScroll: true });
		}
		this.lastArticleControl = null;
	}

	async createMark(mark: Omit<Mark, 'id'>): Promise<Mark | null> {
		const item = this.openItem;
		if (!item?.itemVersionId) return null;
		const stored = await createMarkRequest(item.itemVersionId, mark, this.source.editionId);
		if (!stored) return null;
		this.lastPassage = { versionId: item.itemVersionId, blockIndex: stored.blockIndex, startOffset: stored.startOffset, endOffset: stored.endOffset };
		this.marks = [...this.marks.filter((entry) => entry.id !== stored.id), stored].sort(
			(a, b) => a.blockIndex - b.blockIndex || a.startOffset - b.startOffset
		);
		return stored;
	}

	async noteMark(id: string, note: string) {
		const item = this.openItem;
		if (!item?.itemVersionId) return;
		const stored = await noteMarkRequest(item.itemVersionId, id, note);
		// A failed call leaves the note on screen until the page is reloaded.
		if (stored) this.marks = this.marks.map((mark) => (mark.id === stored.id ? stored : mark));
	}

	async deleteMark(id: string) {
		const item = this.openItem;
		if (!item?.itemVersionId) return;
		// A failed call leaves the mark; it is still in the database.
		if (await deleteMarkRequest(item.itemVersionId, id)) {
			this.marks = this.marks.filter((mark) => mark.id !== id);
		}
	}

	// ---- lifecycle ---------------------------------------------------------

	/**
	 * Read the saved settings, the remembered page, and the system's motion wish.
	 * The viewport width comes from the caller so the model stays free of `window`.
	 */
	load(media: { matches: boolean }, viewportWidth: number) {
		this.systemStill = media.matches;
		const first = defaultSettings(viewportWidth);
		this.saved = this.prefs ? fromPrefsPayload(this.prefs, first) : loadLocalSettings(first);
		this.settings = { ...this.saved };
		this.view = loadLocalView(defaultView());
		this.stop = 'group';
		this.cover = false;
		this.gi = 0;
		this.awaitingInitialPlan = !!this.edition.planUrl && !this.plan;
		const remembered = this.awaitingInitialPlan ? null : readPosition(this.editionKey, this.pages.length, this.plan?.frame_id ?? null);
		if (remembered !== null) this.gi = this.groupFor(remembered);
		this.mounted = true;
		// The plan is a url, not a payload: the read starts with the reader (ADR-0089 §7).
		this.planRead = this.selectFrame(viewportWidth);
	}

 /** Select the frame without replacing the paper until its successor is ready. */
 async selectFrame(width: number, retry = false): Promise<void> {
  const base = this.edition.planUrl;
  if (!base || width <= 0) return;
  const selected = frameForWidth(this.edition.frames ?? null, width);
  if (!selected) {
   this.requestedFrame = null;
   this.frameNotice = 'The edition could not be loaded. Try again.';
   return;
  }
  const frame = selected.frameId;
  if (!retry && this.requestedFrame === frame) return;
  this.requestedFrame = frame;
  this.printedPassage = null;
  const intent = ++this.frameIntent;
  this.pendingFrame = null;
  this.frameNotice = null;
  const url = (name: string, page?: number) => `${planUrlForFrame(base, name)}${page === undefined ? '' : `?page=${page}`}`;
  type PlanRead = { status: number; plan: ReaderPagePlan | null; retryable: boolean };
  const readOnce = async (name: string, page: number | undefined, reload: boolean): Promise<PlanRead> => {
   try {
    const response = await fetch(url(name, page), {
     credentials: 'include',
     ...(reload ? { cache: 'reload' as const } : {})
    });
    if (!response.ok) return { status: response.status, plan: null, retryable: response.status >= 500 || response.status === 408 || response.status === 429 };
    const text = await response.text();
    if (!text.trim()) return { status: response.status, plan: null, retryable: true };
    let plan: ReaderPagePlan;
    try {
     plan = JSON.parse(text) as ReaderPagePlan;
    } catch {
     return { status: response.status, plan: null, retryable: true };
    }
    const match = base.match(/\/api\/editions\/([^/]+)\/plan\//);
    const expected = this.plan?.edition_id ?? (match ? decodeURIComponent(match[1]) : null);
    if (!plan || typeof plan.frame_id !== 'string' || plan.frame_id.toLowerCase() !== name || !Array.isArray(plan.pages) || !plan.pages.length || (expected && plan.edition_id !== expected)) {
     return { status: response.status, plan: null, retryable: true };
    }
    return { status: response.status, plan, retryable: false };
   } catch {
    return { status: 0, plan: null, retryable: true };
   }
  };
  const read = async (name: string, page?: number, maxAttempts = 3): Promise<PlanRead> => {
   let last: PlanRead = { status: 0, plan: null, retryable: false };
   for (let attempt = 0; attempt < maxAttempts; attempt++) {
    if (intent !== this.frameIntent) return last;
    // `include` matches the head preload's `crossorigin="use-credentials"` so the
    // preloaded plan is reused instead of fetched a second time (read-path-1).
    const result = await readOnce(name, page, retry || attempt > 0);
    if (intent !== this.frameIntent) return result;
    last = result;
    if (result.plan || !result.retryable) return result;
    if (attempt + 1 < maxAttempts) await new Promise((resolve) => setTimeout(resolve, 80));
   }
   return last;
  };
  try {
   // The first open reads the first sheet alone (`?page=1`); the rest arrives per page.
   // A frame switch needs the whole plan to match the reader's place, so it reads it whole.
   const old = this.plan;
   const firstPage = old ? undefined : 1;
   let served = frame;
   let result = await read(frame, firstPage);
   if (intent !== this.frameIntent) return;
   if (frame !== PRINT_FRAME_ID && result.status === 404) {
    served = PRINT_FRAME_ID;
    result = await read(PRINT_FRAME_ID, firstPage);
    if (intent !== this.frameIntent) return;
    this.frameNotice = `The ${frame} edition is not available. Showing ${PRINT_FRAME_ID.toUpperCase()} instead.`;
   }
   if (!result.plan) {
    this.frameNotice = 'The edition could not be loaded. Try again.';
    return;
   }
   const plan = result.plan;
   const pages = plan.page_count ?? plan.pages.length;
   if (plan.frame_id === PRINT_FRAME_ID) { this.printPlan = plan; this.printNotice = null; }
   if (frame !== PRINT_FRAME_ID && !this.printPlan) {
    void read(PRINT_FRAME_ID, undefined, 1).then((print) => {
     if (intent !== this.frameIntent) return;
     if (print.plan) { this.printPlan = print.plan; this.printNotice = null; }
     else this.printNotice = 'The A4 print edition could not be loaded. Try again.';
    }).catch(() => {
     if (intent === this.frameIntent) this.printNotice = 'The A4 print edition could not be loaded. Try again.';
    });
   }
   const restoringInitial = this.awaitingInitialPlan && !this.interacted;
   const remembered = restoringInitial
    ? readPosition(this.editionKey, pages, plan.frame_id) : null;
   const currentIndex = this.currentPageIndex();
   const switched = !!old && old.frame_id !== plan.frame_id;
   const baseIndex = restoringInitial && remembered !== null && !switched ? remembered : currentIndex;
   const index = old
    ? (switched ? mapFramePosition(old, baseIndex, plan) : baseIndex)
    : remembered ?? 0;
   if (!old && this.interacted) {
    this.pendingFrame = plan;
    this.frameNotice = 'Your place could not be matched in the other layout.';
    return;
   }
   const applyRestore = !old || restoringInitial;
   this.frameZoomRatio = switched
    ? Math.max(1, this.peekResizeZoomRatio() ?? this.cam.s / Math.max(1e-6, this.frameCurrent().s))
    : null;
   this.source.edition.pagePlan = plan;
   if (old || plan.pages.length >= pages) {
    this.awaitingInitialPlan = false;
    if (index !== null && (!applyRestore || !this.interacted)) this.gi = this.groupFor(index);
    return;
   }
   // why: the desk holds only page 1 until every slice lands, so remembering now would overwrite the saved place with 0 · docs/reader.md
   let loaded = plan;
   for (let n = loaded.pages.length + 1; n <= pages; n++) {
    if (intent !== this.frameIntent) return;
    const next = await read(served, n);
    if (intent !== this.frameIntent) return;
    const page = next.plan?.pages.find((candidate) => candidate.n === n);
    if (!page) {
     this.requestedFrame = null;
     this.frameNotice = 'The edition could not be loaded. Try again.';
     return;
    }
    const order = next.plan?.reading_order ?? [];
    loaded = {
     ...loaded,
     pages: [...loaded.pages, page],
     // Each slice carries only its page's refs; merge them so the assembled plan ranks a
     // reordered page the same as the whole plan does after a frame switch or print.
     ...(order.length > 0 ? { reading_order: [...(loaded.reading_order ?? []), ...order] } : {})
    };
    this.source.edition.pagePlan = loaded;
    if (loaded.frame_id === PRINT_FRAME_ID) this.printPlan = loaded;
   }
   this.awaitingInitialPlan = false;
   if (index !== null && (!applyRestore || !this.interacted)) this.gi = this.groupFor(index);
  } catch {
   if (intent === this.frameIntent) this.frameNotice = 'The edition could not be loaded. Try again.';
  }
 }

 switchFrameFromStart(): void {
  if (!this.pendingFrame) return;
  this.source.edition.pagePlan = this.pendingFrame;
  this.awaitingInitialPlan = false;
  this.pendingFrame = null;
  this.frameNotice = null;
  this.gi = this.groupFor(0);
 }

 cancelFrameRequests(): void { this.frameIntent++; }

	/** Remember the page as the reader moves, so the next visit resumes here. */
	remember() {
		if (this.mounted && !this.awaitingInitialPlan && this.pages.length > 0) {
			savePosition(this.editionKey, this.cover ? 0 : this.currentPageIndex(), this.plan?.frame_id ?? null);
		}
	}
}

export type { ReaderMode, ReaderSettings, ReaderView, Mark };
export { ZOOM_MAX, MOVE_END_MS };
