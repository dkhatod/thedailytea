<script lang="ts">
	/**
	 * The chart itself: a painted ground (WebGL) under a layer of ink (SVG).
	 * It draws what `scene` says and reports selections upward; it owns only
	 * the camera and the label layout, which depend on the screen.
	 */
	import { untrack } from 'svelte';
	import { Ground } from './ground';
	import { fillField, landAt, newGrid, type FieldGrid } from './field';
	import { GROUND, HUES, KEEP_INK } from './palette';
	import { placeLabels, placeShelfName, river, type Box, type LabelIn } from './marks';
	import { dayLabel, shortDay, toMs, type Scene, type SourceMark } from './model';
	import type { Facts } from './terms';
	import type { Evidence } from './types';
	import type { Layout } from './place';
	import type { Selection } from './selection';

	interface Props {
		evidence: Evidence;
		facts: Facts;
		lay: Layout;
		scene: Scene;
		at: number;
		night: boolean;
		lens: 'print' | 'follow' | 'keep';
		selected: Selection | null;
		onselect: (s: Selection | null) => void;
		ghosts: boolean;
		poster?: boolean;
		/** What a printed sheet may show. Defaults show everything. */
		show?: { places: boolean; shelves: boolean; keepsakes: boolean; rivers: boolean };
		inset?: { top: number; right: number; bottom: number; left: number };
	}
	let { evidence, facts, lay, scene, at, night, lens, selected, onselect, ghosts, poster = false, show = { places: true, shelves: true, keepsakes: true, rivers: true }, inset = { top: 40, right: 40, bottom: 96, left: 40 } }: Props = $props();

	let box: HTMLDivElement | undefined = $state();
	let canvas: HTMLCanvasElement | undefined = $state();
	let W = $state(1200), H = $state(800);
	let zoom = $state(typeof window !== 'undefined' && window.innerWidth <= 720 ? 2.1 : 1);
	let cx = $state(0), cy = $state(0);
	let ground: Ground | null = null;
	let grid: FieldGrid | null = null;
	let webgl = $state(true);
	let boost = $state(1);
	$effect(() => {
		// A printed sheet is drawn at paper resolution, then put back.
		const before = () => { boost = Math.max(1, Math.min(4, 4200 / Math.max(1, W))); };
		const after = () => { boost = 1; };
		addEventListener('beforeprint', before);
		addEventListener('afterprint', after);
		return () => { removeEventListener('beforeprint', before); removeEventListener('afterprint', after); };
	});

	const g = $derived(night ? GROUND.night : GROUND.day);
	const hueOf = (key: string) => (night ? (HUES[key] ?? HUES.slate).night : (HUES[key] ?? HUES.slate).day);

	// ── camera ─────────────────────────────────────────────────────────
	// The camera frames the land, with a margin for suggestions beyond the coast.
	const bounds = $derived(ghosts && !poster ? { x0: lay.bounds.x0 - 150, y0: lay.bounds.y0 - 90, x1: lay.bounds.x1 + 150, y1: lay.bounds.y1 + 90 } : lay.bounds);
	const fit = $derived.by(() => {
		const bw = bounds.x1 - bounds.x0, bh = bounds.y1 - bounds.y0;
		const aw = Math.max(80, W - inset.left - inset.right), ah = Math.max(80, H - inset.top - inset.bottom);
		return Math.min(aw / bw, ah / bh);
	});
	const scale = $derived(fit * zoom);
	const centre = $derived({
		x: (bounds.x0 + bounds.x1) / 2 + (inset.right - inset.left) / 2 / scale,
		y: (bounds.y0 + bounds.y1) / 2 + (inset.bottom - inset.top) / 2 / scale
	});
	const viewRect = $derived({ x: centre.x + cx - W / 2 / scale, y: centre.y + cy - H / 2 / scale, w: W / scale, h: H / scale });
	const viewBox = $derived(`${viewRect.x} ${viewRect.y} ${viewRect.w} ${viewRect.h}`);

	// ── ground ─────────────────────────────────────────────────────────
	$effect(() => {
		if (!canvas) return;
		try { ground = new Ground(canvas); webgl = true; } catch { webgl = false; ground = null; }
		return () => { ground = null; };
	});
	$effect(() => { grid = newGrid(lay, lay.shelves.reduce((n, s) => n + s.sourceIds.length, 0) > 200 ? 380 : 560); });
	$effect(() => {
		// The field depends on the date; the camera and theme only change how it is drawn.
		if (!ground || !grid) return;
		const t = at;
		const steep = Object.fromEntries(scene.sources.map((m) => [m.id, m.steep]));
		untrack(() => { fillField(grid!, evidence, facts, lay, t, steep); ground!.upload(grid!); });
	});
	$effect(() => {
		if (!ground || !canvas) return;
		const dpr = Math.min(2, typeof devicePixelRatio === 'number' ? devicePixelRatio : 1) * boost;
		canvas.width = Math.round(W * dpr);
		canvas.height = Math.round(H * dpr);
		ground.setPalette({ colors: lay.shelves.map((s) => hueOf(s.hue)), paper: g.paper, ink: g.ink }, night);
		ground.view = [viewRect.x, viewRect.y, viewRect.w, viewRect.h];
		ground.mute = lens === 'keep' ? 1 : 0;
		ground.cup = [lay.bounds.x1 - 70, lay.bounds.y1 - 60];
		scene; boost; // redraw when the scene (and so the grid) or the resolution changes
		ground.draw();
	});

	// ── lettering ──────────────────────────────────────────────────────
	let fontsReady = $state(0);
	$effect(() => {
		if (typeof document === 'undefined' || !document.fonts) return;
		void Promise.all(['italic 20px "TDT Playfair"', 'italic 14px "Source Serif 4"']).then((fs) => Promise.all(fs.map((f) => document.fonts.load(f)))).then(() => { widths.clear(); fontsReady++; });
	});
	let measure: CanvasRenderingContext2D | null = null;
	const widths = new Map<string, number>();
	function textWidth(text: string, font: string): number {
		const key = font + '|' + text;
		let w = widths.get(key);
		if (w === undefined) {
			measure ??= typeof document === 'undefined' ? null : document.createElement('canvas').getContext('2d');
			if (measure) { measure.font = font; w = measure.measureText(text).width; } else w = text.length * 6.2;
			widths.set(key, w);
		}
		return w;
	}
	const LABEL_PX = 12.5;
	const labels = $derived.by(() => {
		fontsReady;
		const px = LABEL_PX / scale;
		const font = `italic ${LABEL_PX}px "TDT Playfair", serif`;
		const crowded = scene.sources.length > 60;
		const cap = crowded ? Math.round(14 + 14 * Math.pow(zoom, 1.5)) : Infinity;
		const ranked = crowded ? [...scene.sources].sort((a, b) => b.editions + b.priority * 4 - (a.editions + a.priority * 4) || a.id.localeCompare(b.id)).slice(0, cap) : scene.sources;
		const items: LabelIn[] = ranked.map((m) => ({
			id: m.id, x: m.x, y: m.y, text: m.name,
			r: 15 + m.dwellings.length * 1.7,
			sub: m.quietSince ? `not printed since ${shortDay(m.quietSince)}` : undefined,
			priority: m.editions + m.priority * 4 + (selected?.id === m.id ? 1000 : 0)
		}));
		const out = placeLabels(items, (t) => (textWidth(t, font) / LABEL_PX) * px, px * 1.15, []);
		return { px, out: new Map(out.map((l) => [l.id, l])) };
	});

	function mixHex(a: string, b: string, t: number) {
		const pa = parseInt(a.slice(1), 16), pb = parseInt(b.slice(1), 16);
		const ch = (s: number) => Math.round(((pa >> s) & 255) * (1 - t) + ((pb >> s) & 255) * t);
		return `rgb(${ch(16)} ${ch(8)} ${ch(0)})`;
	}
	const wrap = (name: string) => {
		if (name.length < 17) return [name];
		const mid = name.length / 2;
		let best = -1;
		name.split('').forEach((c, i) => { if (c === ' ' && (best < 0 || Math.abs(i - mid) < Math.abs(best - mid))) best = i; });
		return best < 0 ? [name] : [name.slice(0, best), name.slice(best + 1)];
	};
	const shelfSize = (n: number) => Math.min(40, 19 + 4.2 * Math.sqrt(n));
	// Shelf names sit on clear paper inside their own ground, away from places.
	const shelfNames = $derived.by(() => {
		fontsReady;
		const taken: Box[] = [...labels.out.values()].map((l) => l.box);
		const marks = scene.sources.map((m) => ({ x: m.x, y: m.y }));
		const out = new Map<string, { x: number; y: number; size: number; lines: string[] }>();
		for (const sh of [...scene.shelves].sort((a, b) => b.sources - a.sources)) {
			// Try the full size, then smaller, until a name sits on clear ground.
			let chosen: { x: number; y: number; size: number; lines: string[]; w: number; h: number } | null = null;
			for (const f of [1, 0.82, 0.68]) {
				const size = shelfSize(sh.sources) * f;
				const lines = wrap(sh.name);
				const font = `italic ${size}px "TDT Playfair", serif`;
				const w = Math.max(...lines.map((l) => textWidth(l, font))) * 1.05;
				const h = size * 1.15 * lines.length;
				const p = placeShelfName({ x: sh.x, y: sh.y }, { w: sh.w, h: sh.h }, { w, h }, marks, taken, (q) => landAt(scene.sources.filter((m) => m.shelf === sh.index), q.x, q.y));
				if (!chosen || p.cost < 300) chosen = { x: p.x, y: p.y, size, lines, w, h };
				if (p.cost < 300) break;
			}
			taken.push({ x: chosen!.x - chosen!.w / 2, y: chosen!.y - chosen!.h / 2, w: chosen!.w, h: chosen!.h });
			out.set(sh.id, { x: chosen!.x, y: chosen!.y, size: chosen!.size, lines: chosen!.lines });
		}
		return out;
	});

	// ── rivers ─────────────────────────────────────────────────────────
	const rivers = $derived(scene.rivers.map((r) => ({ r, geo: river(selected?.kind === 'river' && selected.id === r.id ? r.all : r.points, r.id, r.pieces) })));
	const riverInk = $derived(night ? '#8fd0c8' : '#23585d');

	// ── interaction ────────────────────────────────────────────────────
	let drag: { x: number; y: number; cx: number; cy: number; moved: boolean } | null = null;
	const pointers = new Map<number, { x: number; y: number }>();
	let pinch = 0;
	function down(e: PointerEvent) {
		pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
		if (pointers.size === 1) drag = { x: e.clientX, y: e.clientY, cx, cy, moved: false };
		if (pointers.size === 2) { const [a, b] = [...pointers.values()]; pinch = Math.hypot(a.x - b.x, a.y - b.y); }
	}
	function move(e: PointerEvent) {
		if (!pointers.has(e.pointerId)) return;
		pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
		if (pointers.size === 2) {
			const [a, b] = [...pointers.values()];
			const d = Math.hypot(a.x - b.x, a.y - b.y);
			if (pinch) zoom = Math.min(14, Math.max(0.6, zoom * (d / pinch)));
			pinch = d;
			return;
		}
		if (!drag) return;
		const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
		if (Math.abs(dx) + Math.abs(dy) > 4) drag.moved = true;
		if (drag.moved) { cx = drag.cx - dx / scale; cy = drag.cy - dy / scale; }
	}
	function up(e: PointerEvent) {
		pointers.delete(e.pointerId);
		pinch = 0;
		if (drag && !drag.moved && pointers.size === 0 && (e.target as Element).closest('[data-hit]') === null) onselect(null);
		if (!pointers.size) drag = null;
	}
	function wheel(e: WheelEvent) {
		e.preventDefault();
		const rect = box!.getBoundingClientRect();
		const px = e.clientX - rect.left, py = e.clientY - rect.top;
		const wx = viewRect.x + px / scale, wy = viewRect.y + py / scale;
		const nz = Math.min(14, Math.max(0.6, zoom * Math.exp(-e.deltaY * 0.0016)));
		const ns = fit * nz;
		// Keep the world point under the cursor still.
		const nvx = wx - px / ns, nvy = wy - py / ns;
		const ncx = nvx + W / 2 / ns - centre.x, ncy = nvy + H / 2 / ns - centre.y;
		zoom = nz; cx = ncx; cy = ncy;
	}
	$effect(() => {
		const el = box;
		if (!el) return;
		el.addEventListener('wheel', wheel, { passive: false });
		return () => el.removeEventListener('wheel', wheel);
	});
	export function reset() { zoom = 1; cx = 0; cy = 0; }
	export function focus(x: number, y: number, z = 3) { zoom = z; cx = x - centre.x; cy = y - centre.y; }

	const dim = (id: string) => {
		if (!selected) return 1;
		if (selected.kind === 'source') return selected.id === id ? 1 : 0.5;
		if (selected.kind === 'river') return scene.rivers.find((r) => r.id === selected.id)?.sourceIds.includes(id) ? 1 : 0.4;
		return 1;
	};
	const pop = (m: SourceMark) => { const k = Math.min(1, m.age / 8); return 1 - Math.pow(1 - k, 3); };
	const centreX = $derived((lay.bounds.x0 + lay.bounds.x1) / 2);
	const dateline = $derived(dayLabel(at));
	const empty = $derived(scene.sources.length === 0 && scene.keeps.length === 0);
	const beforeFirst = $derived(!!facts.firstDate && at < toMs(facts.firstDate));
	const emptyTitle = $derived(beforeFirst ? 'Nothing has printed yet' : 'No places to chart yet');
	const emptyNote = $derived(beforeFirst ? `The first printing this Atlas read is ${dayLabel(facts.firstDate!)}. Move the timeline forward to see places appear.` : 'A place appears once an edition prints a titled piece from a source. The editions this Atlas could read have none yet.');
	const pick = (s: Selection) => (e: Event) => { e.stopPropagation(); onselect(s); };
	const key = (s: Selection) => (e: KeyboardEvent) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onselect(s); } };
</script>

<div class="stage" bind:this={box} bind:clientWidth={W} bind:clientHeight={H} class:night class:poster onpointerdown={down} onpointermove={move} onpointerup={up} onpointercancel={up} role="application" aria-label="Atlas chart">
	<canvas bind:this={canvas} class="ground" class:off={!webgl}></canvas>
	<svg class="ink" {viewBox} preserveAspectRatio="xMidYMid slice" role="group" aria-label="Sources, shared names and keepsakes">
		<defs>
			<filter id="soft" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="2.4" /></filter>
		</defs>

		<!-- shelf names, lettered large and quiet across their country -->
		{#if show.shelves}<g class="shelves" aria-hidden="true">
			{#each scene.shelves as sh (sh.id)}
				{@const nm = shelfNames.get(sh.id)}
				{#if nm}
					<g transform="translate({nm.x} {nm.y}) rotate({sh.angle})" style:--c={mixHex(hueOf(sh.hue), g.ink, night ? 0.1 : 0.5)} opacity={selected && selected.kind === 'source' ? 0.45 : 1}>
						{#each nm.lines as line, i}
							<text class="shelf" y={(i - (nm.lines.length - 1) / 2) * nm.size * 1.05 + nm.size * 0.32} text-anchor="middle" font-size={nm.size} letter-spacing={nm.size * 0.045}>{line}</text>
						{/each}
					</g>
				{/if}
			{/each}
		</g>{/if}

		<!-- rivers: shared names between sources, drawn as ink ribbons -->
		{#if show.rivers}<g class="rivers">
			{#each rivers as { r, geo } (r.id)}
				{@const on = selected?.kind === 'river' && selected.id === r.id}
				{@const ink = r.planted ? (night ? '#f0a58f' : '#7a2a18') : riverInk}
				<g opacity={selected && selected.kind === 'river' && !on ? 0.2 : lens === 'keep' ? 0.3 : on ? 1 : 0.85}>
					<path d={geo.ribbon} fill={ink} fill-opacity={on ? 0.5 : r.planted ? 0.42 : 0.3} stroke={ink} stroke-width={0.6 / scale} stroke-opacity="0.75" stroke-linejoin="round" />
					<path id={`rv-${r.id}`} d={geo.line} fill="none" stroke="none" />
					{#if on || r.planted || rivers.findIndex((x) => x.r.id === r.id) < 2}
						<text class="river" font-size={13 / scale * 1.05} fill={ink} letter-spacing={0.05 * 13 / scale} dy={-3.6 / scale * 1.3}>
							<textPath href={`#rv-${r.id}`} startOffset="50%" text-anchor="middle">{r.label}</textPath>
						</text>
					{/if}
					<path d={geo.line} fill="none" stroke="transparent" stroke-width={14 / scale} data-hit tabindex="0" role="button" aria-label={`${r.label}, printed in ${r.sourceIds.length} sources`} onpointerdown={(e) => e.stopPropagation()} onclick={pick({ kind: 'river', id: r.id })} onkeydown={key({ kind: 'river', id: r.id })} />
				</g>
			{/each}
		</g>{/if}

		<!-- the settlements -->
		<g class="places">
			{#each scene.sources as m (m.id)}
				{@const p = pop(m)}
				<g transform="translate({m.x} {m.y})" opacity={(m.quietSince ? 0.62 : 1) * dim(m.id) * (lens === 'keep' ? 0.6 : 1)} class="place" class:on={selected?.id === m.id}>
					<g transform="scale({0.6 + 0.4 * p})" opacity={p}>
						{#if lens === 'follow' && m.followed}
							<circle r={14 + m.dwellings.length * 1.4} fill="none" stroke={g.ink} stroke-width="0.9" stroke-opacity="0.55" />
						{/if}
						{#each m.dwellings as d, i}
							<g transform="translate({d.x} {d.y}) rotate({(i * 47) % 36 - 18})">
								<rect x={-d.r * 0.9} y={-d.r * 0.5} width={d.r * 1.8} height={d.r * 1.15} fill={night ? '#3a2e24' : '#fbf6ea'} stroke={g.ink} stroke-width="0.75" stroke-linejoin="round" />
								<path d="M{-d.r * 1.12} {-d.r * 0.5}L0 {-d.r * 1.5}L{d.r * 1.12} {-d.r * 0.5}Z" fill={night ? '#a65a3e' : '#8a3a24'} fill-opacity="0.92" stroke={g.ink} stroke-width="0.75" stroke-linejoin="round" />
								{#if d.lit}<rect class="win" style:animation-delay="{(d.x * 31 + d.y * 17) % 5}s" x={-d.r * 0.3} y={-d.r * 0.12} width={d.r * 0.6} height={d.r * 0.5} fill={night ? '#ffd27a' : '#e9b44c'} />{/if}
							</g>
						{/each}
						{#if m.fresh}
							<circle r={17 + m.dwellings.length * 1.8} fill="none" stroke={night ? '#f0a58f' : '#7a2a18'} stroke-width={1.2} stroke-dasharray="3 3.5" opacity="0.8" />
						{/if}
						{#if m.age < 4}
							<circle r={12 + m.age * 9} fill="none" stroke={g.ink} stroke-width={1.1 / Math.max(0.5, scale)} opacity={0.6 * (1 - m.age / 4)} />
						{/if}
						{#if m.smoke > 0.15}
							<path class="smoke" style:animation-delay="{(m.dwellings[0].x * 53) % 4}s" d="M{m.dwellings[0].x + 1.5} {m.dwellings[0].y - m.dwellings[0].r * 1.3}c-2 -{4 + 6 * m.smoke} 3 -{5 + 9 * m.smoke} 0.5 -{10 + 14 * m.smoke}" fill="none" stroke={g.ink} stroke-width="0.7" stroke-opacity="0.45" stroke-linecap="round" />
						{/if}
					</g>
					<circle r={16 + m.dwellings.length * 1.3} fill="transparent" data-hit tabindex="0" role="button" aria-label={`${m.name}, first printed ${dayLabel(m.firstDate)}`} onpointerdown={(e) => e.stopPropagation()} onclick={pick({ kind: 'source', id: m.id })} onkeydown={key({ kind: 'source', id: m.id })} />
				</g>
			{/each}
		</g>

		<!-- names of places -->
		{#if show.places}<g class="names" aria-hidden="true">
			{#each scene.sources as m (m.id)}
				{@const l = labels.out.get(m.id)}
				{#if l}
					<g opacity={dim(m.id) * (lens === 'keep' ? 0.7 : 1)}>
						<text class="place-name" x={l.x} y={l.y} text-anchor={l.anchor} font-size={labels.px} stroke={g.paper} stroke-opacity="0.72" stroke-width={labels.px * 0.2} paint-order="stroke" stroke-linejoin="round" fill={g.ink}>{m.name}</text>
						{#if m.quietSince}
							<text class="place-sub" x={l.x} y={l.y + labels.px * 1.05} text-anchor={l.anchor} font-size={labels.px * 0.82} stroke={g.paper} stroke-opacity="0.72" stroke-width={labels.px * 0.18} paint-order="stroke" fill={g.ink} fill-opacity="0.75">not printed since {shortDay(m.quietSince)}</text>
						{/if}
					</g>
				{/if}
			{/each}
		</g>{/if}

		<!-- keepsakes: the reader's own hand -->
		{#if show.keepsakes}<g class="keeps">
			{#each scene.keeps as k (k.id)}
				<g transform="translate({k.x} {k.y}) rotate({k.rot})" opacity={lens === 'keep' ? 1 : 0.9} data-hit tabindex="0" role="button" aria-label={`${k.kind === 'note' ? 'Note' : 'Highlight'} on ${dayLabel(k.date)}`} onpointerdown={(e) => e.stopPropagation()} onclick={pick({ kind: 'keep', id: k.id })} onkeydown={key({ kind: 'keep', id: k.id })}>
					{#if k.kind === 'highlight' && k.colour}
						<ellipse rx={lens === 'keep' ? 7.5 : 5.4} ry={lens === 'keep' ? 3.8 : 2.8} fill={night ? KEEP_INK[k.colour].night : KEEP_INK[k.colour].day} stroke={g.ink} stroke-width="0.8" />
						<path d="M{lens === 'keep' ? -7.5 : -5.4} 0L{lens === 'keep' ? 7.5 : 5.4} 0" stroke={g.ink} stroke-width="0.5" stroke-opacity="0.5" />
					{:else}
						<path d="M-5 -4h8l3 3v7h-11z" fill={night ? '#e8dcc2' : '#fffdf4'} stroke={g.ink} stroke-width="0.85" stroke-linejoin="round" />
						<path d="M-3 -1h6M-3 1.6h6M-3 4h4" stroke={g.ink} stroke-width="0.5" stroke-opacity="0.6" />
					{/if}
					<circle r="12" fill="transparent" />
				</g>
			{/each}
		</g>{/if}

		{#if !empty}
			<g class="steam" transform="translate({lay.bounds.x1 - 70} {lay.bounds.y1 - 60})" aria-hidden="true">
				<path d="M-14 -22c-9 -14 9 -22 0 -38s9 -22 1 -34" />
				<path d="M4 -24c-9 -14 9 -22 0 -38s9 -22 0 -38" />
				<path d="M20 -20c-8 -12 8 -20 0 -34s8 -20 1 -30" />
			</g>
		{/if}

		<!-- suggestions at the coast: simulated, never counted -->
		{#if ghosts}
			<g class="ghosts">
				{#each scene.ghosts as s (s.id)}
					<g transform="translate({s.x} {s.y})" opacity="0.75">
						<ellipse rx="34" ry="19" fill="none" stroke={g.ink} stroke-width="0.9" stroke-dasharray="3 3.4" stroke-opacity="0.6" />
						<ellipse rx="22" ry="11.5" fill="none" stroke={g.ink} stroke-width="0.6" stroke-dasharray="2 3" stroke-opacity="0.35" />
						<text class="ghost" y={-26} text-anchor="middle" font-size={13 / scale * 1.0} fill={g.ink} fill-opacity="0.8" stroke={g.paper} stroke-width="3" paint-order="stroke">{s.name}</text>
						<text class="ghost-sub" y={36} text-anchor="middle" font-size={10.5 / scale} fill={g.ink} fill-opacity="0.55">suggested, simulated</text>
					</g>
				{/each}
			</g>
		{/if}
	</svg>

	<div class="frame" aria-hidden="true"></div>
	{#if empty && !poster}
		<div class="empty" role="status" data-empty>
			<p class="empty-title">{emptyTitle}</p>
			<p class="empty-note">{emptyNote}</p>
		</div>
	{/if}
	<header class="cartouche" aria-hidden="true">
		<h1>{evidence.paper.name}</h1>
		<p>An atlas of what this paper has printed, surveyed from the first edition on {dayLabel(facts.firstDate ?? evidence.now)}.</p>
	</header>
	{#if poster}
		<svg class="compass" viewBox="-50 -50 100 100" aria-hidden="true">
			<g fill="none" stroke="var(--ink)" stroke-linejoin="round">
				<circle r="30" stroke-width="0.8" /><circle r="22" stroke-width="0.4" stroke-dasharray="1.5 2" />
				<path d="M0 -46L5 -6L0 0L-5 -6Z" fill="var(--ink)" stroke-width="0.6" /><path d="M0 46L5 6L0 0L-5 6Z" stroke-width="0.8" />
				<path d="M-46 0L-6 -5L0 0L-6 5Z" stroke-width="0.8" /><path d="M46 0L6 -5L0 0L6 5Z" stroke-width="0.8" />
				<path d="M-24 -24L-3 -3M24 -24L3 -3M-24 24L-3 3M24 24L3 3" stroke-width="0.5" />
			</g>
			<text y="-48.5" text-anchor="middle" font-size="8" font-style="italic" fill="var(--ink)">N</text>
		</svg>
		<footer class="colophon" aria-hidden="true">
			<p>Shelves are as filed now. A place appears on the day it first printed, and grows a house for each edition it printed in. Smoke means it printed in the last 28 days. A ribbon joins places that printed the same name, which is not proof of the same story or person. Surveyed up to {dateline}, layout 1.</p>
		</footer>
	{/if}
	<div class="dateline" aria-hidden="true"><span>{dateline}</span>{#if scene.edition}<span class="ed">Edition {scene.edition}</span>{/if}</div>
</div>

<style>
	.stage { position: absolute; inset: 0; overflow: hidden; touch-action: none; cursor: grab; --paper: #f5efe3; --ink: #1f1a14; }
	.stage:active { cursor: grabbing; }
	.stage.night { --paper: #171310; --ink: #f0e6d2; }
	.ground { position: absolute; inset: 0; width: 100%; height: 100%; display: block; }
	.ground.off { background: var(--paper); }
	.ink { position: absolute; inset: 0; width: 100%; height: 100%; }
	text { font-family: 'TDT Playfair', Georgia, serif; user-select: none; }
	.shelf { font-style: italic; font-weight: 400; fill: var(--c); opacity: 0.9; paint-order: stroke; stroke: var(--paper); stroke-width: 0.5; stroke-opacity: 0.35; }
	.place-name { font-style: italic; font-weight: 400; }
	.place-sub { font-style: italic; font-family: 'Source Serif 4', Georgia, serif; }
	.river, .ghost { font-family: 'Source Serif 4', Georgia, serif; font-style: italic; }
	.ghost-sub { font-family: 'Source Serif 4', Georgia, serif; font-style: italic; }
	.place { cursor: pointer; transition: opacity 0.2s cubic-bezier(0.23, 1, 0.32, 1); }
	[data-hit]:focus-visible { outline: none; }
	.place:has([data-hit]:focus-visible) circle:last-child { stroke: var(--ink); stroke-width: 1.4; stroke-dasharray: 3 3; }
	.frame { position: absolute; inset: 14px; border: 1px solid color-mix(in srgb, var(--ink) 70%, transparent); pointer-events: none; }
	.frame::after { content: ''; position: absolute; inset: 4px; border: 0.5px solid color-mix(in srgb, var(--ink) 45%, transparent); }
	.cartouche { position: absolute; left: 38px; top: 32px; max-width: 360px; pointer-events: none; color: var(--ink); }
	.cartouche h1 { font: 400 44px/1 'TDT Maguntia', 'TDT Playfair', serif; margin: 0 0 8px; letter-spacing: 0.01em; }
	.cartouche p { font: italic 400 13.5px/1.4 'Source Serif 4', Georgia, serif; margin: 0; color: color-mix(in srgb, var(--ink) 72%, transparent); max-width: 29ch; }
	.dateline { position: absolute; left: 38px; bottom: 112px; font: italic 400 15px/1.2 'Source Serif 4', Georgia, serif; color: var(--ink); display: grid; gap: 2px; pointer-events: none; }
	.dateline .ed { font-size: 12.5px; opacity: 0.7; }
	.compass { position: absolute; right: 44px; bottom: 44px; width: 92px; height: 92px; pointer-events: none; color: var(--ink); }
	.colophon { position: absolute; left: 38px; right: 160px; bottom: 30px; pointer-events: none; }
	.colophon p { margin: 0; font: italic 400 11.5px/1.4 'Source Serif 4', Georgia, serif; color: color-mix(in srgb, var(--ink) 72%, transparent); max-width: 78ch; }
	.poster .dateline { display: none; }
	.empty { position: absolute; left: 50%; top: 50%; transform: translate(-50%, -50%); width: min(40ch, calc(100% - 56px)); text-align: center; pointer-events: none; display: grid; gap: 8px; color: var(--ink); }
	.empty-title { margin: 0; font: italic 400 24px/1.15 'TDT Playfair', Georgia, serif; }
	.empty-note { margin: 0; font: 400 13.5px/1.45 'Source Serif 4', Georgia, serif; color: color-mix(in srgb, var(--ink) 78%, transparent); }
	@media (max-width: 720px) {
		.cartouche { left: 28px; top: 24px; }
		.cartouche h1 { font-size: 30px; }
		.cartouche p { display: none; }
		.dateline { left: 28px; bottom: 100px; font-size: 14px; }
		.empty-title { font-size: 21px; }
	}
	.smoke { transform-box: fill-box; transform-origin: 50% 100%; animation: sway 7s ease-in-out infinite alternate; }
	@keyframes sway { from { transform: skewX(-6deg) scaleY(0.94); opacity: 0.8; } to { transform: skewX(7deg) scaleY(1.04); opacity: 1; } }
	.night .win { animation: glow 5.5s ease-in-out infinite alternate; }
	@keyframes glow { from { opacity: 0.65; } to { opacity: 1; } }
	.steam path { fill: none; stroke: var(--ink); stroke-width: 0.9; stroke-linecap: round; opacity: 0.28; stroke-dasharray: 14 10; animation: rise 9s linear infinite; }
	.steam path:nth-child(2) { animation-duration: 11s; animation-delay: -3s; }
	.steam path:nth-child(3) { animation-duration: 13s; animation-delay: -6s; }
	@keyframes rise { from { stroke-dashoffset: 0; } to { stroke-dashoffset: -96; } }
	@media (prefers-reduced-motion: reduce) { .place { transition: none; } .smoke, .win, .night .win, .steam path { animation: none; } }
</style>
