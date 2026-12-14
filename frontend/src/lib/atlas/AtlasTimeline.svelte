<script lang="ts">
	/**
	 * The paper's own time. The track shows every edition as a tick, so a pause
	 * is visibly empty. Notches mark the first printing of each source. Dragging
	 * the needle replays the paper growing; the keyboard steps by edition.
	 */
	import { dayLabel, shortDay, toMs } from './model';
	import type { Evidence } from './types';
	import type { Facts } from './terms';

	interface Props { evidence: Evidence; facts: Facts; at: number; onat: (t: number) => void; playing: boolean; onplay: () => void }
	let { evidence, facts, at, onat, playing, onplay }: Props = $props();

	const first = $derived(evidence.editions.length ? toMs(evidence.editions[0].date) : toMs(evidence.now));
	const last = $derived(toMs(evidence.now));
	const span = $derived(Math.max(1, last - first));
	const pct = (t: number) => Math.min(100, Math.max(0, ((t - first) / span) * 100));
	const births = $derived(
		evidence.sources
			.map((s) => ({ s, d: facts.sources[s.id]?.firstDate }))
			.filter((x): x is { s: (typeof evidence.sources)[number]; d: string } => !!x.d && facts.sources[x.s.id]?.firstKnown !== false)
			.sort((a, b) => (a.d < b.d ? -1 : 1))
	);
	const months = $derived.by(() => {
		const out: { t: number; label: string }[] = [];
		const d = new Date(first);
		d.setUTCDate(1);
		d.setUTCMonth(d.getUTCMonth() + 1);
		while (d.getTime() < last) {
			out.push({ t: d.getTime(), label: d.toLocaleDateString('en-GB', { month: 'short', timeZone: 'UTC' }) });
			d.setUTCMonth(d.getUTCMonth() + 1);
		}
		return out;
	});
	let track: HTMLDivElement | undefined = $state();
	let dragging = false;
	let hover = $state<string | null>(null);
	function setFromEvent(e: PointerEvent) {
		const r = track!.getBoundingClientRect();
		const x = Math.min(1, Math.max(0, (e.clientX - r.left) / r.width));
		onat(first + x * span);
	}
	function down(e: PointerEvent) { dragging = true; (e.currentTarget as Element).setPointerCapture(e.pointerId); setFromEvent(e); }
	function move(e: PointerEvent) { if (dragging) setFromEvent(e); }
	function up() { dragging = false; }
	function keydown(e: KeyboardEvent) {
		const day = 86_400_000;
		const step = e.key === 'ArrowLeft' ? -day : e.key === 'ArrowRight' ? day : e.key === 'PageDown' ? -30 * day : e.key === 'PageUp' ? 30 * day : 0;
		if (e.key === 'Home') { e.preventDefault(); onat(first); }
		else if (e.key === 'End') { e.preventDefault(); onat(last); }
		else if (step) { e.preventDefault(); onat(Math.min(last, Math.max(first, at + step))); }
	}
	const editions = $derived(evidence.editions);
</script>

<div class="timeline">
	<button class="play" type="button" onclick={onplay} aria-label={playing ? 'Pause the paper growing' : 'Replay the paper growing'}>
		<svg viewBox="0 0 20 20" aria-hidden="true">{#if playing}<rect x="5" y="4" width="3.4" height="12" rx="0.8" /><rect x="11.6" y="4" width="3.4" height="12" rx="0.8" />{:else}<path d="M6 3.6v12.8c0 .6.7 1 1.2.6l9.4-6.4c.5-.3.5-1 0-1.3L7.2 3c-.5-.4-1.2 0-1.2.6z" />{/if}</svg>
	</button>
	<div class="rail" bind:this={track} role="slider" tabindex="0" aria-label="Date in the paper's history" aria-valuemin={first} aria-valuemax={last} aria-valuenow={at} aria-valuetext={dayLabel(at)} onpointerdown={down} onpointermove={move} onpointerup={up} onkeydown={keydown}>
		<div class="ticks" aria-hidden="true">
			{#each editions as ed (ed.number)}<i style:left="{pct(toMs(ed.date))}%"></i>{/each}
		</div>
		<div class="line" aria-hidden="true"></div>
		<div class="fill" style:width="{pct(at)}%" aria-hidden="true"></div>
		{#each months as m (m.t)}<span class="month" style:left="{pct(m.t)}%" aria-hidden="true">{m.label}</span>{/each}
		<div class="births">
			{#each births as b (b.s.id)}
				<button type="button" class="birth" class:past={toMs(b.d) <= at} style:left="{pct(toMs(b.d))}%" aria-label={`${b.s.name} first printed ${dayLabel(b.d)}`} onpointerdown={(e) => e.stopPropagation()} onclick={() => onat(toMs(b.d))} onmouseenter={() => (hover = b.s.id)} onmouseleave={() => (hover = null)} onfocus={() => (hover = b.s.id)} onblur={() => (hover = null)}></button>
				{#if hover === b.s.id}<span class="tip" style:left="{pct(toMs(b.d))}%">{b.s.name}, first printed {shortDay(b.d)}</span>{/if}
			{/each}
		</div>
		<div class="needle" style:left="{pct(at)}%" aria-hidden="true"><b>{dayLabel(at)}</b></div>
	</div>
</div>

<style>
	.timeline { position: absolute; left: 36px; right: 36px; bottom: 28px; display: flex; align-items: center; gap: 18px; color: var(--ink); }
	.play { flex: none; width: 40px; height: 40px; border-radius: 50%; border: 1px solid color-mix(in srgb, var(--ink) 55%, transparent); background: color-mix(in srgb, var(--paper) 88%, transparent); color: var(--ink); display: grid; place-items: center; cursor: pointer; transition: transform 160ms cubic-bezier(0.23, 1, 0.32, 1); }
	.play:active { transform: scale(0.96); }
	.play:focus-visible, .rail:focus-visible { outline: 2px solid var(--accent, #7a2a18); outline-offset: 3px; }
	.play svg { width: 17px; height: 17px; fill: currentColor; }
	.rail { position: relative; flex: 1; height: 54px; margin-right: 54px; cursor: ew-resize; touch-action: none; }
	.line { position: absolute; left: 0; right: 0; top: 30px; height: 1px; background: color-mix(in srgb, var(--ink) 50%, transparent); }
	.fill { position: absolute; left: 0; top: 29px; height: 3px; background: color-mix(in srgb, var(--ink) 78%, transparent); border-radius: 2px; }
	.ticks i { position: absolute; top: 24px; width: 1px; height: 6px; background: color-mix(in srgb, var(--ink) 38%, transparent); }
	.month { position: absolute; top: 38px; transform: translateX(-50%); font: italic 400 11.5px 'Source Serif 4', Georgia, serif; color: color-mix(in srgb, var(--ink) 62%, transparent); }
	.births { position: absolute; inset: 0; }
	.birth { position: absolute; top: 26px; width: 9px; height: 9px; margin-left: -4.5px; padding: 0; border-radius: 50%; border: 1px solid var(--ink); background: var(--paper); cursor: pointer; transition: transform 140ms cubic-bezier(0.23, 1, 0.32, 1); }
	.birth.past { background: var(--ink); }
	.birth:hover, .birth:focus-visible { transform: scale(1.5); outline: none; }
	.tip { position: absolute; top: -4px; transform: translateX(-50%); white-space: nowrap; font: italic 400 12.5px 'Source Serif 4', Georgia, serif; background: var(--paper); padding: 2px 8px; border: 1px solid color-mix(in srgb, var(--ink) 40%, transparent); pointer-events: none; }
	.needle { position: absolute; top: 8px; bottom: 6px; width: 0; border-left: 1.5px solid var(--ink); pointer-events: none; }
	.needle b { position: absolute; top: -8px; left: 0; transform: translate(-50%, -100%); white-space: nowrap; font: italic 500 13px 'Source Serif 4', Georgia, serif; background: var(--paper); padding: 2px 9px 3px; border: 1px solid var(--ink); border-radius: 999px; }
	@media (max-width: 720px) { .timeline { left: 16px; right: 16px; bottom: 18px; gap: 12px; } .play { width: 44px; height: 44px; } }
</style>
