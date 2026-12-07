<script lang="ts">
	/**
	 * The paper's sections as the settings-v6 mock draws them (ADR-0138): a page drawing, the name,
	 * one plain line, the sources placed in it, a Room control, a Hide toggle and a move control.
	 * The list owns no state: the page's one draft does, so Save and Discard cover it.
	 */
	import FormatArt from './FormatArt.svelte';
	import { DESKS, feedOf } from './desks';
	import { ROOMS, canMove, outlineVisible, type DeskDraft, type Room } from './deskChoices';

	let {
		drafts,
		changed,
		sources,
		recentSources,
		addPath,
		onroom,
		onhide,
		onmove
	}: {
		drafts: DeskDraft[];
		changed: Set<string>;
		sources: Record<string, string[]>;
		recentSources: Record<string, string[]>;
		/** The paper's Sources page: a section's Add source link opens it with that section's feed. */
		addPath: string;
		onroom: (id: string, room: Room) => void;
		onhide: (id: string, hidden: boolean) => void;
		onmove: (id: string, by: -1 | 1) => void;
	} = $props();

	let collapsed = $state<string[]>([]);
	const visible = $derived(outlineVisible(drafts, new Set(collapsed)));
	function toggleOutline(id: string) {
		collapsed = collapsed.includes(id) ? collapsed.filter((one) => one !== id) : [...collapsed, id];
	}
	const SHOWN = 2;
	/** A section with children is a group: News holds its topics, Watching holds YouTube. */
	const kids = (id: string) => drafts.filter((one) => one.parent === id);
	const mirror = (id: string) => DESKS.find((desk) => desk.id === id);
</script>

<ul class="sections" data-testid="section-list">
	{#each visible as desk (desk.id)}
		{@const row = mirror(desk.id)}
		{@const names = sources[desk.id] ?? []}
		{@const recent = recentSources[desk.id] ?? []}
		<li class:hidden={desk.hidden} class:changed={changed.has(desk.id)} class:sub={desk.parent !== null} data-desk={desk.id}>
			<span class="move">
				<button type="button" aria-label="Move {desk.name} up" disabled={!canMove(drafts, desk.id, -1)} onclick={() => onmove(desk.id, -1)}>
					<svg width="12" height="8" viewBox="0 0 12 8" aria-hidden="true"><path d="M1 7l5-5 5 5" fill="none" stroke="currentColor" stroke-width="1.6" /></svg>
				</button>
				<button type="button" aria-label="Move {desk.name} down" disabled={!canMove(drafts, desk.id, 1)} onclick={() => onmove(desk.id, 1)}>
					<svg width="12" height="8" viewBox="0 0 12 8" aria-hidden="true"><path d="M1 1l5 5 5-5" fill="none" stroke="currentColor" stroke-width="1.6" /></svg>
				</button>
			</span>
			<FormatArt format={row?.format ?? 'briefing'} />
			<div class="body">
				<strong>{#if kids(desk.id).length}<button class="outline-toggle" type="button" aria-expanded={!collapsed.includes(desk.id)} aria-label="{collapsed.includes(desk.id) ? 'Expand' : 'Collapse'} {desk.name} sub-sections" onclick={() => toggleOutline(desk.id)}><span aria-hidden="true">{collapsed.includes(desk.id) ? '▸' : '▾'}</span></button>{/if}{desk.name}{#if desk.hidden}<em class="tag">Hidden</em>{/if}</strong>
				<p>
					<span>{row?.how ?? ''}</span>
					{#if kids(desk.id).length}
						<span class="dot">·</span><b>{kids(desk.id).length} {kids(desk.id).length === 1 ? 'sub-section' : 'sub-sections'}</b>
					{/if}
					{#if names.length}
						<span class="dot">·</span><b>{names.length} assigned {names.length === 1 ? 'source' : 'sources'}</b>
						<span class="who">· {names.slice(0, SHOWN).join(', ')}{names.length > SHOWN ? ` +${names.length - SHOWN}` : ''}</span>
					{:else if !kids(desk.id).length && !recent.length}
						{#if row?.how}<span class="dot">·</span>{/if}<span class="quiet">No sources assigned · Stories may be filed here automatically</span>
					{/if}
					{#if recent.length}{#if row?.how || kids(desk.id).length || names.length}<span class="dot">·</span>{/if}<span>Seen in the last edition: {recent.join(', ')}</span>{/if}
					{#if desk.parent === null && feedOf(desk)}<span class="dot">·</span><a class="add" href="{addPath}?setup={feedOf(desk)}&section={desk.id}" aria-label="Add source to {desk.name}">Add source</a>{/if}
				</p>
			</div>
			<div class="seg" role="group" aria-label="Room for {desk.name}" aria-disabled={desk.hidden}>
				{#each ROOMS as room (room)}
					<button type="button" aria-pressed={desk.room === room} disabled={desk.hidden} onclick={() => onroom(desk.id, room)}>{room}</button>
				{/each}
			</div>
			<button
				type="button"
				class="eye"
				aria-pressed={desk.hidden}
				aria-label="{desk.hidden ? 'Show' : 'Hide'} {desk.name}"
				title={desk.hidden ? 'Show this section' : 'Leave this section out'}
				onclick={() => onhide(desk.id, !desk.hidden)}
			>
				<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
					<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z" /><circle cx="12" cy="12" r="3" />
					{#if desk.hidden}<path d="M3 3l18 18" />{/if}
				</svg>
			</button>
		</li>
	{/each}
</ul>

<style>
	.sections { list-style: none; margin: 0; padding: 0; color: var(--pp-ink); }
	li { display: grid; grid-template-columns: 24px 40px minmax(0, 1fr) auto 36px; gap: 14px; align-items: center; padding: 12px 22px; border-bottom: 1px solid var(--pp-edge); transition: background 0.15s; }
	li:last-child { border-bottom: 0; }
	li.sub { padding-left: 54px; background: color-mix(in srgb, var(--pp-deep) 22%, transparent); }
	.add { color: var(--pp-tea); font-weight: 600; }
	.quiet { color: var(--pp-ink-3); font-style: italic; }
	li.changed { box-shadow: inset 3px 0 0 var(--pp-tea); }
	li.hidden { background: repeating-linear-gradient(135deg, transparent, transparent 8px, color-mix(in srgb, var(--pp-deep) 55%, transparent) 8px, color-mix(in srgb, var(--pp-deep) 55%, transparent) 16px); }
	li.hidden .body, li.hidden :global(.art) { opacity: 0.5; }
	.move { display: grid; gap: 2px; }
	.move button { display: grid; place-items: center; width: 24px; height: 18px; padding: 0; border: 0; border-radius: 4px; background: none; color: var(--pp-edge-2); cursor: pointer; }
	li:hover .move button, .move button:focus-visible { color: var(--pp-ink-3); }
	.move button:hover:not(:disabled) { background: var(--pp-deep); color: var(--pp-ink); }
	.move button:disabled { opacity: 0.35; cursor: default; }
	.body { min-width: 0; }
	strong { display: block; font-family: var(--font-display, 'Playfair Display', Georgia, serif); font-size: 20px; font-weight: 600; line-height: 1.15; }
	.outline-toggle { display: inline-grid; place-items: center; width: 27px; height: 27px; margin-left: -4px; margin-right: 5px; border: 0; border-radius: 5px; background: transparent; color: var(--pp-tea); font-size: 17px; cursor: pointer; }
	.outline-toggle:hover { background: var(--pp-deep); }
	.tag { margin-left: 10px; font: 600 10px/1 var(--font-ui, system-ui); letter-spacing: 0.14em; text-transform: uppercase; font-style: normal; color: var(--pp-ink-3); }
	p { margin: 3px 0 0; color: var(--pp-ink-2); font-size: 14px; }
	p b { color: var(--pp-ink); font-weight: 600; }
	.dot { margin: 0 2px; color: var(--pp-ink-3); }
	.seg { display: inline-flex; overflow: hidden; border: 1px solid var(--pp-edge-2); border-radius: 8px; background: var(--pp-paper); }
	.seg button { padding: 8px 13px; border: 0; border-right: 1px solid var(--pp-edge); background: none; color: var(--pp-ink-3); font: 600 11px/1 var(--font-ui, system-ui); letter-spacing: 0.1em; text-transform: uppercase; cursor: pointer; }
	.seg button:last-child { border-right: 0; }
	.seg button[aria-pressed='true'] { background: var(--pp-coffee); color: var(--pp-paper); }
	.seg button:disabled { cursor: default; opacity: 0.4; }
	.eye { display: grid; place-items: center; width: 36px; height: 36px; border: 1px solid var(--pp-edge-2); border-radius: 8px; background: var(--pp-paper); color: var(--pp-ink-2); cursor: pointer; }
	.eye[aria-pressed='true'] { background: var(--pp-deep); color: var(--pp-ink-3); }
	:global(.sections .art) { flex: none; color: var(--pp-ink); }
	button:focus-visible { outline: 2px solid var(--pp-tea); outline-offset: 2px; }
	@media (width <= 760px) {
		li { grid-template-columns: 24px 40px minmax(0, 1fr); padding: 12px 14px; }
		.seg, .eye { grid-column: 3; justify-self: start; }
	}
	@media (prefers-reduced-motion: reduce) { li { transition: none; } }
</style>
