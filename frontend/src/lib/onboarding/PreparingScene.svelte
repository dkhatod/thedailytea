<script lang="ts">
	import { onDestroy, onMount, untrack } from 'svelte';
	import type { RevealPhase } from '../reveal';
	import {
		BOT,
		CX,
		HW_TOP,
		RIM,
		cupBody,
		cupHandle,
		cupRim,
		cupSides,
		halfW,
		mixHex,
		pourStep,
		ribbon,
		roomAt,
		sm,
		surfY,
		TEA,
		themeFor
	} from './pour';
	import { aimFor, RIM_CAP, type Work } from './work';

	/**
	 * The preparing scene: a kettle fills a cup on the sheet while the first
	 * edition is composed. The room follows the hour (the paper stays paper);
	 * the pour follows the work the worker records.
	 *
	 * - `steeping` — each source the worker finishes lifts the tea; the count is
	 *   printed under the sheet's rule, and the tea creeps between counts so a
	 *   wait never looks stalled.
	 * - `ready` — the edition exists; the pour lands, the steam rises, the link
	 *   appears (the way out for a reader without JavaScript).
	 * - `lifting` — the sheet lifts out of the way of the reader.
	 *
	 * Reduced motion: no pour, no steam, no glide — the cup sits at the level the
	 * count proves, and the words do the telling.
	 */
	let {
		phase,
		work,
		target = null,
		reduced = false
	}: { phase: RevealPhase; work: Work; target?: string | null; reduced?: boolean } = $props();

	const now = new Date();
	const minutes = now.getHours() * 60 + now.getMinutes();
	const room = roomAt(minutes);
	const tea = TEA[themeFor(minutes)];
	const paper2 = mixHex(room.paper, '#EFE6D6', 0.4);
	const doy = Math.floor((now.getTime() - new Date(now.getFullYear(), 0, 0).getTime()) / 864e5);
	const identityLine = `The Daily Tea · No. ${doy} · ${now.toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric' })}`;

	/**
	 * The level at the first paint: what the count proves. The server renders the
	 * cup at this level, so a reader without JavaScript still sees the truth, and
	 * the animation starts from it rather than draining and refilling.
	 */
	const initial = untrack(() => (phase === 'ready' ? 1 : Math.min(RIM_CAP, work.target)));
	let level = initial;
	let pulse = 0;
	let notch = untrack(() => work.done);
	let raf = 0;
	let last = 0;
	let startedAt = 0;

	let teaEl: SVGRectElement;
	let surfEl: SVGElement;
	let ringEls: SVGElement[] = [];
	let streamEl: SVGPathElement;
	let hiEl: SVGPathElement;
	let spEl: SVGGElement;
	let ringsEl: SVGGElement;

	function paint(p: number, t: number) {
		if (!teaEl) return;
		const sy = surfY(p);
		teaEl.setAttribute('y', sy.toFixed(1));
		teaEl.setAttribute('height', Math.max(0, BOT - sy + 8).toFixed(1));
		surfEl.setAttribute('cy', sy.toFixed(1));
		surfEl.setAttribute('rx', Math.max(4, halfW(sy) - 2).toFixed(1));
		ringEls.forEach((r) => r.setAttribute('cy', sy.toFixed(1)));
		// The stream tapers to nothing in the last sliver of the fill.
		const wf = p > 0.97 ? 1 - sm((p - 0.97) / 0.03) : 1;
		if (wf < 0.03) {
			streamEl.setAttribute('d', '');
			hiEl.setAttribute('d', '');
		} else {
			// The cup is opaque: the stream meets the front lip, exactly as a pour
			// into a real cup disappears behind its near wall.
			const r = ribbon(Math.min(sy, RIM), t, wf, pulse);
			streamEl.setAttribute('d', r.d);
			hiEl.setAttribute('d', r.h);
		}
		spEl.style.opacity = p >= 0.95 ? '0' : '1';
		ringsEl.style.display = p >= 0.95 ? 'none' : '';
	}

	function tick(nowMs: number) {
		const step = pourStep(level, aimFor(work, level, (nowMs - startedAt) / 1000), (nowMs - last) / 1000, pulse);
		last = nowMs;
		if (work.done !== notch) {
			// A source just landed: the stream widens for a beat, the tea takes it.
			notch = work.done;
			pulse = 1;
		}
		level = step.level;
		pulse = step.pulse;
		paint(level, nowMs / 1000);
		// Landed: the stream and splash are gone, the steam is CSS. Stop the loop
		// so a finished scene costs no frames.
		if (phase === 'ready' && level > 0.999) {
			paint(1, nowMs / 1000);
			return;
		}
		raf = requestAnimationFrame(tick);
	}

	/** No-op on the server, where there is no frame to cancel (and no raf yet). */
	function stop() {
		if (raf) cancelAnimationFrame(raf);
		raf = 0;
	}

	function run() {
		stop();
		startedAt = performance.now();
		last = startedAt;
		paint(level, startedAt / 1000);
		raf = requestAnimationFrame(tick);
	}

	onMount(() => paint(level, 0));
	onDestroy(stop);

	// Motion is a preference, not a given: a reduced-motion reader gets a still,
	// truthful cup that still moves when the work does.
	$effect(() => {
		const flat = reduced ? 1 : 0;
		const aim = flat ? (phase === 'ready' ? 1 : Math.min(RIM_CAP, work.target)) : 0;
		if (flat) {
			stop();
			notch = work.done;
			level = aim;
			paint(aim, 0);
			return;
		}
		run();
		return stop;
	});
</script>

<div
	class="preparing-scene"
	class:done={phase !== 'steeping'}
	class:lifting={phase === 'lifting'}
	class:reduced={reduced}
	class:indeterminate={work.fraction === null}
	style:--desk={room.desk}
	style:--paper={room.paper}
	style:--paper2={paper2}
	style:--lamp="rgba({room.lamp[0]},{room.lamp[1]},{room.lamp[2]},{room.lamp[3]})"
	style:--pos={room.pos}
	style:--sh={room.sh}
	style:--halo="rgba(255,190,110,{room.halo})"
	style:--tea1={tea[0]}
	style:--tea2={tea[1]}
	style:--fill={work.fraction ?? 0}
>
	<!-- Sheet edges and the torn-paper grain are defined once, off-screen. -->
	<svg width="0" height="0" style="position:absolute" aria-hidden="true">
		<defs>
			<filter id="deckle" x="-3%" y="-3%" width="106%" height="106%"><feTurbulence type="fractalNoise" baseFrequency="0.045" numOctaves="4" seed="7" result="n"/><feDisplacementMap in="SourceGraphic" in2="n" scale="6"/></filter>
		</defs>
	</svg>
	<div class="lamp" aria-hidden="true"></div>
	<div class="stack">
		<div class="sheet">
			<svg viewBox="0 0 480 640" aria-hidden="true">
				<defs>
					<clipPath id="pour-cup"><path d={cupBody()}/></clipPath>
					<linearGradient id="pour-tea" x1="0" y1="0" x2="0" y2="1"><stop offset="0" style="stop-color:var(--tea1)"/><stop offset="1" style="stop-color:var(--tea2)"/></linearGradient>
				</defs>
				<!-- The kettle breaks the sheet's top-left corner, as a printed plate
				     would. Its spout mouth is X1,Y1 in pour.ts. -->
				<g transform="translate(106.8,94.8) rotate(17) scale(1.35)">
					<path class="ln k-handle" d="M-64 -56 C-118 -74 -126 -6 -78 32"/>
					<path class="ln f2" d="M60 -40 C102 -58 126 -40 136 -22 L118 -11 C109 -26 92 -34 62 -22 Z"/>
					<path class="ln f2" d="M-72 -8 C-72 -62 -40 -88 0 -88 C40 -88 72 -62 72 -8 C72 44 42 66 0 66 C-42 66 -72 44 -72 -8 Z"/>
					<path class="ln f2" d="M-36 -88 L36 -88 L28 -104 L-28 -104 Z"/>
					<ellipse class="ln f2" cx="0" cy="-112" rx="9" ry="8"/>
				</g>
				<!-- the cup, with the tea clipped inside it -->
				<ellipse class="soft" cx={CX} cy={BOT + 14} rx={HW_TOP + 36} ry="12"/>
				<path class="ln c-handle" d={cupHandle()}/>
				<path class="f2" d={cupBody()}/>
				<g clip-path="url(#pour-cup)">
					<rect
						x="0"
						width="480"
						y={surfY(initial).toFixed(1)}
						height={Math.max(0, BOT - surfY(initial) + 8).toFixed(1)}
						fill="url(#pour-tea)"
						bind:this={teaEl}
					/>
					<ellipse
						cx={CX}
						cy={surfY(initial).toFixed(1)}
						rx={Math.max(4, halfW(surfY(initial)) - 2).toFixed(1)}
						ry="4.5"
						style="fill:var(--tea-surface)"
						bind:this={surfEl}
					/>
					<g bind:this={ringsEl} style:display={initial >= 0.95 ? 'none' : ''}>
						<ellipse class="splash" cx={CX} cy={surfY(initial).toFixed(1)} rx="10" ry="3" bind:this={ringEls[0]}/>
						<ellipse class="splash" cx={CX} cy={surfY(initial).toFixed(1)} rx="10" ry="3" bind:this={ringEls[1]}/>
						<ellipse class="splash" cx={CX} cy={surfY(initial).toFixed(1)} rx="10" ry="3" bind:this={ringEls[2]}/>
					</g>
				</g>
				<!-- the rim's far edge shows over the liquid: the inside back wall -->
				<path class="ln" d={cupRim(false)}/>
				<!-- the stream passes behind the front lip -->
				<path class="stream" bind:this={streamEl} d=""/>
				<path class="hi" bind:this={hiEl} d=""/>
				<path class="ln" d={cupSides()}/>
				<path class="ln" d={cupRim(true)}/>
				<!-- steam off the stream while it falls, off the cup once it lands -->
				<g class="steam-pour" bind:this={spEl} style:opacity={initial >= 0.95 ? '0' : '1'}>
					<path class="wisp" d="M276,300 q-6,-16 2,-32 q4,-12 -2,-26"/>
					<path class="wisp" d="M289,262 q-6,-16 2,-32 q4,-12 -2,-26"/>
					<path class="wisp" d="M302,300 q-6,-16 2,-32 q4,-12 -2,-26"/>
				</g>
				<g class="steam-cup">
					<path class="wisp" d={`M${CX - 24},${RIM - 14} q-9,-24 2,-44 q9,-19 -2,-35`}/>
					<path class="wisp" d={`M${CX},${RIM - 18} q-9,-26 2,-48 q9,-20 -2,-38`}/>
					<path class="wisp" d={`M${CX + 24},${RIM - 14} q-9,-24 2,-44 q9,-19 -2,-35`}/>
				</g>
			</svg>
			<!-- The sheet's foot is the scene's only voice: the paper's name and
			     date, then one calm sentence, the rule that says how far the count
			     really goes, then the number itself. -->
			<div class="foot">
				<p class="identity" aria-hidden="true">{identityLine}</p>
				<div class="foot-rule" aria-hidden="true"></div>
				<p class="done-line">{work.headline}</p>
				<div class="bar" aria-hidden="true"><div class="bar-fill"></div></div>
				<p class="status" role="status" aria-live="polite">
					{#if phase === 'ready'}Opening your first edition{:else}{work.detail}{/if}
				</p>
				{#if phase === 'ready' && target}
					<a class="open" href={target}>Open your paper</a>
				{:else}
					<noscript>
						<p class="nojs">Your paper is still being prepared. Reload this page in a moment.</p>
					</noscript>
				{/if}
			</div>
		</div>
	</div>
</div>

<style>
	.preparing-scene {
		--ink: #1a1817;
		--ink-2: #4a4540;
		--ink-3: #6b645c;
		--grain: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='240' height='240'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='3' stitchTiles='stitch'/%3E%3CfeColorMatrix values='0 0 0 0 .32 0 0 0 0 .2 0 0 0 0 .1 0 0 0 .7 0'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
		position: fixed;
		inset: 0;
		z-index: 60;
		display: grid;
		place-items: center;
		background-color: var(--desk);
		transition: background-color 0.9s;
		font-family: 'Source Serif 4', Georgia, serif;
		-webkit-font-smoothing: antialiased;
	}

	.preparing-scene.lifting {
		animation: lift 1.1s cubic-bezier(0.22, 0.61, 0.36, 1) forwards;
	}

	@keyframes lift {
		to {
			transform: scale(1.04) translateY(-1.4%);
			opacity: 0;
		}
	}

	.lamp {
		position: absolute;
		inset: 0;
		pointer-events: none;
		background: radial-gradient(72% 56% at var(--pos), var(--lamp), transparent 72%);
	}

	/* A tall sheet on a wide desk, so the illustration has room to breathe.
	   Paper stays paper in every theme. */
	.stack {
		position: relative;
		width: min(88vw, calc(82vh * 0.75));
		aspect-ratio: 3 / 4;
		container-type: inline-size;
	}

	.sheet {
		position: absolute;
		inset: 0;
		isolation: isolate;
		animation: rise 0.6s cubic-bezier(0.2, 0.7, 0.3, 1);
	}

	@keyframes rise {
		from {
			opacity: 0;
			transform: translateY(10px);
		}
	}

	.sheet::before {
		content: '';
		position: absolute;
		inset: 0;
		z-index: -1;
		border-radius: 3px;
		background-color: var(--paper);
		background-image: linear-gradient(172deg, rgba(255, 255, 255, 0.5), rgba(60, 40, 20, 0.03));
		box-shadow:
			0 1px 2px rgba(0, 0, 0, 0.22),
			0 28px 60px rgba(0, 0, 0, var(--sh)),
			0 0 120px var(--halo);
		filter: url(#deckle);
		transition: background-color 0.9s;
	}

	.sheet::after {
		content: '';
		position: absolute;
		inset: 6px;
		pointer-events: none;
		background: var(--grain);
		mix-blend-mode: multiply;
		opacity: 0.4;
	}

	.sheet svg {
		position: absolute;
		inset: 0;
		width: 100%;
		height: 100%;
		overflow: visible;
	}

	.f2 {
		fill: var(--paper2);
	}

	.ln {
		fill: none;
		stroke: var(--ink);
		stroke-width: 2.4;
		stroke-linecap: round;
		stroke-linejoin: round;
	}

	.ln.f2 {
		fill: var(--paper2);
	}

	.k-handle {
		stroke-width: 12;
	}

	.c-handle {
		stroke-width: 9;
	}

	.soft {
		fill: none;
		stroke: var(--ink-3);
		stroke-width: 1.6;
		stroke-linecap: round;
		opacity: 0.55;
	}

	.stream {
		fill: var(--tea1);
		opacity: 0.97;
	}

	.hi {
		fill: none;
		stroke: #fff;
		stroke-opacity: 0.5;
		stroke-width: 1.1;
		stroke-linecap: round;
	}

	.splash {
		fill: none;
		stroke: var(--tea1);
		stroke-width: 1.4;
		transform-origin: center;
		transform-box: fill-box;
		animation: ring 0.9s ease-out infinite;
	}

	.splash:nth-child(2) {
		animation-delay: 0.3s;
	}

	.splash:nth-child(3) {
		animation-delay: 0.6s;
	}

	@keyframes ring {
		0% {
			transform: scale(0.35);
			opacity: 0.85;
		}
		100% {
			transform: scale(2.3);
			opacity: 0;
		}
	}

	.wisp {
		fill: none;
		stroke: var(--ink-3);
		stroke-width: 1.6;
		stroke-linecap: round;
		opacity: 0;
		transform-box: fill-box;
		transform-origin: 50% 100%;
	}

	.steam-pour .wisp {
		animation: wp 2.1s ease-out infinite;
	}

	.steam-pour .wisp:nth-child(2) {
		animation-delay: 0.35s;
	}

	.steam-pour .wisp:nth-child(3) {
		animation-delay: 0.7s;
	}

	@keyframes wp {
		0% {
			opacity: 0;
			transform: translateY(8px) scaleX(0.9);
		}
		22% {
			opacity: 0.5;
		}
		70% {
			opacity: 0.2;
		}
		100% {
			opacity: 0;
			transform: translateY(-34px) scaleX(1.1);
		}
	}

	.steam-cup {
		opacity: 0;
		transition: opacity 0.6s;
	}

	.preparing-scene.done .steam-cup {
		opacity: 0.7;
	}

	.steam-cup .wisp {
		animation: wc 3.8s ease-in-out infinite;
	}

	.steam-cup .wisp:nth-child(2) {
		animation-delay: 0.9s;
	}

	.steam-cup .wisp:nth-child(3) {
		animation-delay: 1.8s;
	}

	@keyframes wc {
		0% {
			opacity: 0;
			transform: translateY(4px);
		}
		30% {
			opacity: 0.55;
		}
		100% {
			opacity: 0;
			transform: translateY(-16px);
		}
	}

	/* --- the foot: the paper's name, one sentence, one true rule, one count --- */
	.foot {
		position: absolute;
		left: 8cqw;
		right: 8cqw;
		bottom: 7.4cqw;
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 1.5cqw;
		text-align: center;
	}

	.identity {
		font-family: 'Inter', system-ui, sans-serif;
		font-size: clamp(7px, 1.45cqw, 10px);
		font-weight: 600;
		letter-spacing: 0.18em;
		text-transform: uppercase;
		color: var(--ink-3);
		margin: 0;
		text-wrap: balance;
	}

	.foot-rule {
		width: 100%;
		height: 1px;
		background: var(--ink);
		opacity: 0.16;
		margin: 0.6cqw 0 0.4cqw;
	}

	.done-line {
		font-family: 'Playfair Display', Georgia, serif;
		font-weight: 600;
		font-size: clamp(15px, 3.4cqw, 23px);
		line-height: 1.25;
		letter-spacing: -0.005em;
		color: var(--ink);
		margin: 0;
	}

	.bar {
		position: relative;
		width: min(38cqw, 190px);
		height: 2px;
		border-radius: 1px;
		background: color-mix(in srgb, var(--ink) 12%, transparent);
		overflow: hidden;
	}

	.bar-fill {
		position: absolute;
		inset: 0 auto 0 0;
		width: calc(var(--fill, 0) * 100%);
		border-radius: 1px;
		background: var(--ink);
		opacity: 0.5;
		transition: width 0.7s cubic-bezier(0.32, 0.72, 0, 1);
	}

	/* Composing has no honest fraction: a short segment travels instead of a fill
	   that would invent a percentage. */
	.indeterminate .bar-fill {
		width: 22%;
		animation: glide 2.4s cubic-bezier(0.45, 0.05, 0.25, 0.95) infinite;
	}

	@keyframes glide {
		0% {
			transform: translateX(-110%);
		}
		100% {
			transform: translateX(560%);
		}
	}

	.status {
		font-family: 'Inter', system-ui, sans-serif;
		font-size: clamp(9px, 1.9cqw, 12px);
		font-weight: 600;
		letter-spacing: 0.2em;
		text-transform: uppercase;
		color: var(--ink-2);
		font-variant-numeric: tabular-nums;
		margin: 0;
	}

	.open {
		margin-top: 1.4cqw;
		font-family: 'Inter', system-ui, sans-serif;
		font-size: clamp(10px, 2cqw, 13px);
		font-weight: 600;
		letter-spacing: 0.16em;
		text-transform: uppercase;
		color: var(--ink);
		text-decoration: none;
		border-bottom: 1px solid color-mix(in srgb, var(--ink) 35%, transparent);
		padding-bottom: 0.5cqw;
		animation: appear 0.6s 0.25s both;
	}

	.open:hover {
		border-bottom-color: var(--ink);
	}

	.open:focus-visible {
		outline: 2px solid var(--ink);
		outline-offset: 4px;
		border-radius: 1px;
	}

	@keyframes appear {
		from {
			opacity: 0;
			transform: translateY(4px);
		}
	}

	.nojs {
		font-family: 'Inter', system-ui, sans-serif;
		font-size: clamp(9px, 1.8cqw, 12px);
		color: var(--ink-3);
		margin: 0;
		max-width: 30ch;
	}

	/* Reduced motion: a still cup at the level the count proves, and the words. */
	.preparing-scene.reduced *,
	.preparing-scene.reduced .sheet {
		animation: none !important;
		transition: none !important;
	}

	.preparing-scene.reduced .splash,
	.preparing-scene.reduced .wisp,
	.preparing-scene.reduced .steam-cup,
	.preparing-scene.reduced .steam-pour {
		opacity: 0;
	}

	.preparing-scene.reduced.indeterminate .bar-fill {
		width: 0;
	}
</style>
