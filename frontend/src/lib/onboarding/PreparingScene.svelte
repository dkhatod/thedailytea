<script lang="ts">
	import { onDestroy, onMount } from 'svelte';
	import type { RevealPhase } from '../reveal';
	import { BOT, mixHex, pourStep, ribbon, roomAt, sm, surfY, TEA, themeFor, halfW } from './pour';

	/**
	 * The preparing scene: a kettle fills a cup on the sheet while the first
	 * edition is composed. The room follows the hour (the paper stays paper);
	 * the pour eases toward the work. `phase` is owned by the reveal:
	 *
	 * - `steeping` — the job runs; the pour chases the work, just short of full.
	 * - `ready` — the edition is built; the pour lands, the steam rises, the
	 *   ready line appears.
	 * - `lifting` — the scene lifts out of the way of the reader.
	 *
	 * Reduced motion: no pour, no steam — a full cup and the line, nothing more.
	 * The scene owns the status for assistive tech while it is on screen.
	 */
	let {
		phase,
		status = '',
		reduced = false
	}: { phase: RevealPhase; status?: string; reduced?: boolean } = $props();

	const now = new Date();
	const minutes = now.getHours() * 60 + now.getMinutes();
	const room = roomAt(minutes);
	const tea = TEA[themeFor(minutes)];
	const paper2 = mixHex(room.paper, '#EFE6D6', 0.4);
	const doy = Math.floor((now.getTime() - new Date(now.getFullYear(), 0, 0).getTime()) / 864e5);
	const dateLine = `Vol. I · No. ${doy} · ${now.toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric' })}`;

	/** While the work runs the pour stays just short of the rim; after, it lands. */
	const target = $derived(phase === 'steeping' ? 0.88 : 1);

	let level = 0;
	let pulse = 0;
	let raf = 0;
	let last = 0;

	let teaEl: SVGRectElement;
	let surfEl: SVGElement;
	let ringEls: SVGElement[] = [];
	let streamEl: SVGPathElement;
	let hiEl: SVGPathElement;
	let spEl: SVGGElement;
	let ringsEl: SVGGElement;

	function paint(p: number, t: number) {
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
			const r = ribbon(sy, t, wf, pulse);
			streamEl.setAttribute('d', r.d);
			hiEl.setAttribute('d', r.h);
		}
		spEl.style.opacity = p >= 0.98 ? '0' : '1';
		ringsEl.style.display = p >= 0.98 ? 'none' : '';
	}

	function tick(nowMs: number) {
		const step = pourStep(level, target, (nowMs - last) / 1000, pulse);
		last = nowMs;
		level = step.level;
		pulse = step.pulse;
		paint(level, nowMs / 1000);
		// Once the pour has landed, the stream and splash are gone and the
		// steam is CSS: stop the loop and let the page stop working.
		if (target === 1 && level > 0.999) {
			paint(1, nowMs / 1000);
			return;
		}
		raf = requestAnimationFrame(tick);
	}

	onMount(() => {
		if (reduced) {
			paint(1, 0);
			return;
		}
		last = performance.now();
		paint(0, 0);
		raf = requestAnimationFrame(tick);
	});

	onDestroy(() => cancelAnimationFrame(raf));
</script>

<div
	class="preparing-scene"
	class:done={phase !== 'steeping'}
	class:lifting={phase === 'lifting'}
	class:reduced={reduced}
	style:--desk={room.desk}
	style:--paper={room.paper}
	style:--paper2={paper2}
	style:--lamp="rgba({room.lamp[0]},{room.lamp[1]},{room.lamp[2]},{room.lamp[3]})"
	style:--pos={room.pos}
	style:--sh={room.sh}
	style:--halo="rgba(255,190,110,{room.halo})"
	style:--tea1={tea[0]}
	style:--tea2={tea[1]}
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
					<clipPath id="pour-cup"><path d="M172 470 L308 470 C306 512 300 548 292 562 C288 570 282 574 274 574 L206 574 C198 574 192 570 188 562 C180 548 174 512 172 470 Z"/></clipPath>
					<linearGradient id="pour-tea" x1="0" y1="0" x2="0" y2="1"><stop offset="0" style="stop-color:var(--tea1)"/><stop offset="1" style="stop-color:var(--tea2)"/></linearGradient>
				</defs>
				<!-- the kettle -->
				<g transform="translate(58,6) rotate(17) scale(1.85)">
					<path class="ln k-handle" d="M-64 -56 C-118 -74 -126 -6 -78 32"/>
					<path class="ln f2" d="M60 -40 C102 -58 126 -40 136 -22 L118 -11 C109 -26 92 -34 62 -22 Z"/>
					<path class="ln f2" d="M-72 -8 C-72 -62 -40 -88 0 -88 C40 -88 72 -62 72 -8 C72 44 42 66 0 66 C-42 66 -72 44 -72 -8 Z"/>
					<path class="ln f2" d="M-36 -88 L36 -88 L28 -104 L-28 -104 Z"/>
					<ellipse class="ln f2" cx="0" cy="-112" rx="9" ry="8"/>
				</g>
				<!-- the cup, with the tea clipped inside it -->
				<g transform="translate(60,0)">
					<ellipse class="soft" cx="240" cy="584" rx="100" ry="12"/>
					<path class="ln c-handle" d="M308 492 C342 494 346 528 312 534"/>
					<path class="f2" d="M172 470 L308 470 C306 512 300 548 292 562 C288 570 282 574 274 574 L206 574 C198 574 192 570 188 562 C180 548 174 512 172 470 Z"/>
					<g clip-path="url(#pour-cup)">
						<rect id="pour-water" x="0" y="574" width="480" height="0" fill="url(#pour-tea)" bind:this={teaEl}/>
						<ellipse cx="240" cy="574" rx="32" ry="5" style="fill:var(--tea1)" bind:this={surfEl}/>
						<g bind:this={ringsEl}>
							<ellipse class="splash" cx="240" cy="574" rx="10" ry="3" bind:this={ringEls[0]}/>
							<ellipse class="splash" cx="240" cy="574" rx="10" ry="3" bind:this={ringEls[1]}/>
							<ellipse class="splash" cx="240" cy="574" rx="10" ry="3" bind:this={ringEls[2]}/>
						</g>
					</g>
					<path class="ln" d="M172 470 A68 8 0 0 1 308 470"/>
				</g>
				<!-- the stream passes behind the front lip -->
				<path class="stream" bind:this={streamEl} d=""/>
				<path class="hi" bind:this={hiEl} d=""/>
				<g transform="translate(60,0)">
					<path class="ln" d="M308 470 C306 512 300 548 292 562 C288 570 282 574 274 574 L206 574 C198 574 192 570 188 562 C180 548 174 512 172 470"/>
					<path class="ln" d="M172 470 A68 8 0 0 0 308 470"/>
				</g>
				<!-- steam off the stream while it falls, off the cup once it lands -->
				<g class="steam-pour" bind:this={spEl}>
					<path class="wisp" d="M283,340 q-6,-16 2,-32 q4,-12 -2,-26"/>
					<path class="wisp" d="M297,300 q-6,-16 2,-32 q4,-12 -2,-26"/>
					<path class="wisp" d="M311,340 q-6,-16 2,-32 q4,-12 -2,-26"/>
				</g>
				<g class="steam-cup">
					<path class="wisp" d="M274,452 q-10,-26 2,-48 q10,-20 -2,-38"/>
					<path class="wisp" d="M300,448 q-10,-28 2,-52 q10,-22 -2,-40"/>
					<path class="wisp" d="M326,452 q-10,-26 2,-48 q10,-20 -2,-38"/>
				</g>
			</svg>
			<div class="mast" aria-hidden="true">
				<div class="mast-name">The Daily Tea</div>
				<div class="mast-rule"></div>
				<div class="mast-date">{dateLine}</div>
			</div>
			<!-- Both lines stay mounted so the ready line can fade in over the status.
			     The status carries the progress while the work runs and goes quiet after. -->
			<p
				class="status"
				class:quiet={phase !== 'steeping'}
				role={phase === 'steeping' ? 'progressbar' : 'presentation'}
				aria-label={phase === 'steeping' ? 'Preparing your paper' : undefined}
				aria-valuetext={phase === 'steeping' ? (status || 'Steeping') : undefined}
			>{#if phase === 'steeping'}Steeping…{:else}{status}{/if}</p>
			<div class="done-line" role={phase !== 'steeping' ? 'status' : 'presentation'}>Your paper is ready.</div>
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
			transform: scale(1.05) translateY(-1.6%);
			opacity: 0;
		}
	}

	.lamp {
		position: absolute;
		inset: 0;
		pointer-events: none;
		background: radial-gradient(72% 56% at var(--pos), var(--lamp), transparent 72%);
	}

	/* the sheet: paper stays paper in every theme */
	.stack {
		position: relative;
		width: min(92vw, calc(86vh * 0.75));
		aspect-ratio: 3 / 4;
		container-type: inline-size;
	}

	.sheet {
		position: absolute;
		inset: 0;
		isolation: isolate;
		animation: rise 0.6s ease-out;
	}

	@keyframes rise {
		from {
			opacity: 0;
			transform: translateY(14px);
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

	.mast {
		position: absolute;
		left: 5.4cqw;
		top: 6.4cqw;
		pointer-events: none;
		font-family: 'Inter', system-ui, sans-serif;
		font-weight: 600;
		color: var(--ink-2);
	}

	.mast-name {
		font-size: clamp(11px, 2.1cqw, 14px);
		letter-spacing: 0.28em;
		text-transform: uppercase;
		color: var(--ink);
	}

	.mast-rule {
		width: 5.4cqw;
		height: 1px;
		background: var(--ink);
		opacity: 0.45;
		margin-top: 1.4cqw;
	}

	.mast-date {
		font-size: clamp(11px, 1.9cqw, 13px);
		letter-spacing: 0.14em;
		text-transform: uppercase;
		margin-top: 1.4cqw;
	}

	.status {
		position: absolute;
		left: 0;
		right: 0;
		bottom: 8.6cqw;
		text-align: center;
		font: 600 clamp(11px, 2.3cqw, 14px) 'Inter', system-ui, sans-serif;
		letter-spacing: 0.2em;
		text-transform: uppercase;
		color: var(--ink-2);
		font-variant-numeric: tabular-nums;
	}

	.done-line {
		position: absolute;
		left: 0;
		right: 0;
		bottom: 14.5cqw;
		text-align: center;
		font: 700 clamp(18px, 4.2cqw, 26px) 'Playfair Display', Georgia, serif;
		color: var(--ink);
		opacity: 0;
		transition: opacity 0.6s;
	}

	.preparing-scene.done .done-line {
		opacity: 1;
	}

	.status.quiet {
		position: absolute;
		width: 1px;
		height: 1px;
		overflow: hidden;
		clip: rect(0 0 0 0);
		white-space: nowrap;
	}

	/* Reduced motion: a full cup and the line, nothing that moves. */
	.preparing-scene.reduced *,
	.preparing-scene.reduced .sheet {
		animation: none !important;
		transition: none !important;
	}

	.preparing-scene.reduced .splash,
	.preparing-scene.reduced .wisp,
	.preparing-scene.reduced .steam-cup {
		opacity: 0;
	}

	.preparing-scene.reduced .done-line {
		opacity: 1;
	}
</style>
