<script lang="ts">
	/**
	 * The evidence slip: what a selected mark stands on. Every line is a dated
	 * record or a plainly stated rule; nothing here is a score or a verdict.
	 */
	import { KEEP_INK } from './palette';
	import { BASIS, CAVEAT, riverDetail, sourceDetail, walkBack, type Since } from './detail';
	import { dayLabel, shortDay, toMs, type Index, type RiverMark, type Scene } from './model';
	import type { Facts } from './terms';
	import type { Evidence } from './types';
	import type { Layout } from './place';
	import type { Selection } from './selection';

	interface Props {
		slug: string; evidence: Evidence; facts: Facts; idx: Index; lay: Layout; scene: Scene; rivers: RiverMark[];
		selected: Selection | null; onselect: (s: Selection | null) => void; onat: (t: number) => void;
		since: Since | null; night: boolean;
	}
	let { slug, evidence, facts, idx, lay, scene, rivers, selected, onselect, onat, since, night }: Props = $props();

	const src = $derived(selected?.kind === 'source' ? sourceDetail(evidence, facts, idx, lay, scene, selected.id, rivers) : null);
	const rv = $derived.by(() => {
		if (selected?.kind !== 'river') return null;
		const r = rivers.find((x) => x.id === selected.id);
		const th = facts.things.find((t) => t.id === r?.id) ?? (r ? { ...r, appearanceIds: [], perSource: {}, firstDate: r.first, lastDate: r.last, sourceIds: r.sourceIds } : null);
		return r && th ? riverDetail(evidence, facts, idx, scene, th as never, r) : null;
	});
	const hl = $derived(selected?.kind === 'keep' ? evidence.highlights.find((h) => h.id === selected.id) : null);
	const nt = $derived(selected?.kind === 'keep' ? evidence.notes.find((n) => n.id === selected.id) : null);
	const steps = $derived(nt ? walkBack(evidence, facts, nt) : []);
	const nameOf = (id: string | null) => evidence.sources.find((s) => s.id === id)?.name ?? '';
	const open = $derived(!!selected || (since && (since.sources.length || since.rivers.length)));
	const colourName = { amber: 'amber', sky: 'sky', rose: 'rose', sage: 'sage' } as const;
	function jump(date: string, sourceId: string | null) { onat(toMs(date)); if (sourceId) onselect({ kind: 'source', id: sourceId }); }
	function onkey(e: KeyboardEvent) { if (e.key === 'Escape' && selected) onselect(null); }
</script>

<svelte:window onkeydown={onkey} />

{#if open}
	<aside class="slip" class:night aria-label="Evidence">
		{#if selected}<button class="close" type="button" onclick={() => onselect(null)} aria-label="Close">
			<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3.5 3.5l9 9M12.5 3.5l-9 9" /></svg>
		</button>{/if}

		{#if src}
			<h2>{src.mark.name}</h2>
			<p class="lede">Shelved under {src.shelf} now.</p>
			<dl>
				<dt>{src.firstKnown ? 'First printed' : 'Seen from'}</dt><dd>{dayLabel(src.mark.firstDate)}{#if src.firstEdition}, edition {src.firstEdition}{/if}{#if !src.firstKnown}<br /><small>It may have printed before this day. Earlier editions are not read.</small>{/if}</dd>
				<dt>Printed in</dt><dd>{src.mark.editions} {src.mark.editions === 1 ? 'edition' : 'editions'}, {src.mark.pieces} {src.mark.pieces === 1 ? 'piece' : 'pieces'}</dd>
				<dt>{src.mark.quietSince ? 'Not printed since' : 'Last printed'}</dt><dd>{dayLabel(src.mark.quietSince ?? src.mark.lastDate ?? src.mark.firstDate)}</dd>
			</dl>
			{#if src.rivers.length}
				<h3>Names it shares</h3>
				<ul class="links">{#each src.rivers as r (r.id)}<li><button type="button" onclick={() => onselect({ kind: 'river', id: r.id })}>{r.label}</button><span>{r.count} {r.count === 1 ? 'piece' : 'pieces'} here</span></li>{/each}</ul>
			{/if}
			<h3>Recently printed</h3>
			<ul class="recent">{#each src.recent as a (a.id)}<li><a href={`/papers/${slug}/editions/${a.editionNumber}`}>{a.title}</a><time datetime={a.date}>{shortDay(a.date)}</time></li>{/each}</ul>
			{#if src.keeps.length}
				<h3>Kept from here</h3>
				<ul class="keeps">{#each src.keeps as h (h.id)}<li><i style:background={night ? KEEP_INK[h.colour].night : KEEP_INK[h.colour].day} title={colourName[h.colour]}></i><button type="button" onclick={() => onselect({ kind: 'keep', id: h.id })}>“{h.quote}”</button><time datetime={h.date}>{shortDay(h.date)}</time></li>{/each}</ul>
			{/if}
			<p class="actions"><a href={`/papers/${slug}/settings?view=library&q=${encodeURIComponent(src.mark.name)}`}>Open in settings</a></p>
		{:else if rv}
			<h2>{rv.river.label}</h2>
			<p class="lede">{BASIS[rv.river.basis].how}</p>
			<dl>
				<dt>Printed</dt><dd>{rv.river.pieces} times in {rv.river.sourceIds.length} sources</dd>
				<dt>From</dt><dd>{dayLabel(rv.river.first)} to {dayLabel(rv.river.last)}</dd>
			</dl>
			<h3>Where it appears</h3>
			<ul class="links">{#each rv.perSource as s (s.id)}<li><button type="button" onclick={() => onselect({ kind: 'source', id: s.id })}>{s.name}</button><span>{s.count}, first {shortDay(s.first)}</span></li>{/each}</ul>
			{#if rv.recent.length}
				<h3>Most recent</h3>
				<ul class="recent">{#each rv.recent as a (a.id)}<li><a href={`/papers/${slug}/editions/${a.editionNumber}`}>{a.title}</a><time datetime={a.date}>{shortDay(a.date)}</time></li>{/each}</ul>
			{/if}
			<p class="caveat">{CAVEAT}</p>
		{:else if hl}
			<h2>A passage you kept</h2>
			<blockquote style:--c={night ? KEEP_INK[hl.colour].night : KEEP_INK[hl.colour].day}>{hl.quote}</blockquote>
			{#if hl.note}<p class="lede">Your note: {hl.note}</p>{/if}
			<dl>
				<dt>Highlighted</dt><dd>{dayLabel(hl.date)}, in {colourName[hl.colour]}</dd>
				<dt>From</dt><dd>{hl.itemTitle}</dd>
				<dt>Source</dt><dd>{#if hl.sourceId}<button type="button" class="inline" onclick={() => onselect({ kind: 'source', id: hl.sourceId! })}>{nameOf(hl.sourceId)}</button>{:else}Unknown{/if}</dd>
			</dl>
			<p class="caveat">Shown at the source it came from. Your highlights belong to your account, not to one paper.</p>
		{:else if nt}
			<h2>{nt.title}</h2>
			<p class="lede">How it came together. Tap a step to go to that day.</p>
			<ol class="steps">
				{#each steps as st}<li><button type="button" onclick={() => jump(st.date, st.sourceId)}><time datetime={st.date}>{dayLabel(st.date)}</time><b>{st.text}</b><span>{st.sub}</span></button></li>{/each}
			</ol>
		{:else if since}
			<h2>Since {since.from}</h2>
			<ul class="links plain">
				{#each since.sources as s (s.id)}<li><button type="button" onclick={() => onselect({ kind: 'source', id: s.id })}>{s.name}</button><span>first printed {shortDay(s.date)}</span></li>{/each}
				{#each since.rivers as r (r.id)}<li><button type="button" onclick={() => onselect({ kind: 'river', id: r.id })}>{r.label}</button><span>reached {r.reached} new {r.reached === 1 ? 'source' : 'sources'}</span></li>{/each}
			</ul>
		{/if}
	</aside>
{/if}

<style>
	.slip { position: relative; flex: 1 1 auto; min-height: 0; overflow: auto; margin-top: 6px; padding: 22px 22px 20px; background: color-mix(in srgb, var(--paper) 94%, transparent); border: 1px solid color-mix(in srgb, var(--ink) 55%, transparent); color: var(--ink); font: 400 14px/1.45 'Source Serif 4', Georgia, serif; backdrop-filter: blur(3px); animation: slip-in 220ms cubic-bezier(0.23, 1, 0.32, 1); }
	@keyframes slip-in { from { opacity: 0; transform: translateX(10px); } to { opacity: 1; transform: none; } }
	.slip::before { content: ''; position: absolute; inset: 3px; border: 0.5px solid color-mix(in srgb, var(--ink) 30%, transparent); pointer-events: none; }
	h2 { font: italic 400 24px/1.15 'Playfair Display', Georgia, serif; margin: 2px 26px 6px 0; }
	h3 { font: 600 12.5px/1 'Inter', system-ui, sans-serif; margin: 20px 0 8px; color: color-mix(in srgb, var(--ink) 70%, transparent); letter-spacing: 0.01em; }
	.lede { margin: 0 0 12px; color: color-mix(in srgb, var(--ink) 78%, transparent); font-style: italic; }
	dl { display: grid; grid-template-columns: auto 1fr; gap: 4px 14px; margin: 14px 0 0; }
	dt { color: color-mix(in srgb, var(--ink) 62%, transparent); font-style: italic; }
	dd { margin: 0; }
	ul, ol { list-style: none; margin: 0; padding: 0; }
	.links li, .recent li, .keeps li { display: flex; justify-content: space-between; align-items: baseline; gap: 12px; padding: 5px 0; border-bottom: 1px dotted color-mix(in srgb, var(--ink) 28%, transparent); }
	.links span, time { color: color-mix(in srgb, var(--ink) 62%, transparent); font-style: italic; font-size: 12.5px; white-space: nowrap; }
	.recent a { color: inherit; text-decoration-color: color-mix(in srgb, var(--ink) 40%, transparent); text-underline-offset: 3px; }
	.recent a:hover { text-decoration-color: var(--ink); }
	button { font: inherit; color: inherit; background: none; border: 0; padding: 0; text-align: left; cursor: pointer; text-decoration: underline; text-decoration-color: color-mix(in srgb, var(--ink) 40%, transparent); text-underline-offset: 3px; transition: transform 140ms cubic-bezier(0.23, 1, 0.32, 1); }
	button:hover { text-decoration-color: var(--ink); }
	button:active { transform: scale(0.98); }
	button:focus-visible, a:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
	.keeps li { justify-content: flex-start; }
	.keeps i { flex: none; width: 10px; height: 10px; border-radius: 50%; border: 1px solid var(--ink); align-self: center; }
	.keeps button { flex: 1; }
	blockquote { margin: 6px 0 12px; padding: 4px 0 4px 14px; border-left: 4px solid var(--c); font: italic 400 17px/1.4 'Source Serif 4', Georgia, serif; }
	.caveat { margin: 18px 0 0; padding-top: 12px; border-top: 1px solid color-mix(in srgb, var(--ink) 25%, transparent); font-style: italic; font-size: 12.5px; color: color-mix(in srgb, var(--ink) 66%, transparent); }
	.actions { margin: 20px 0 0; }
	.actions a { color: var(--ink); font-family: 'Inter', system-ui, sans-serif; font-size: 13px; text-underline-offset: 3px; }
	.close { position: absolute; top: 14px; right: 14px; width: 28px; height: 28px; display: grid; place-items: center; border-radius: 50%; text-decoration: none; }
	.close svg { width: 14px; height: 14px; stroke: currentColor; stroke-width: 1.4; fill: none; stroke-linecap: round; }
	.inline { text-align: left; }
	.steps li { border-bottom: 1px dotted color-mix(in srgb, var(--ink) 28%, transparent); }
	.steps button { display: grid; gap: 2px; padding: 9px 0; text-decoration: none; width: 100%; }
	.steps b { font-weight: 600; }
	.steps span { color: color-mix(in srgb, var(--ink) 70%, transparent); font-style: italic; font-size: 13px; }
	@media (max-width: 720px) {
		.slip { position: fixed; left: 10px; right: 10px; bottom: 10px; max-height: 56vh; flex: none; pointer-events: auto; z-index: 4; }
	}
	@media (prefers-reduced-motion: reduce) { .slip { animation: none; } }
</style>
