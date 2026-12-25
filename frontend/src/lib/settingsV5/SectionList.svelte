<script lang="ts">
	import FormatArt from './FormatArt.svelte';
	import { DESKS, feedOf } from './desks';
	import { ROOMS, canMove, outlineVisible, type DeskDraft, type Room } from './deskChoices';
	import { deskInk } from './directions';
	import { sectionOrders } from './measure';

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
		addPath: string;
		onroom: (id: string, room: Room) => void;
		onhide: (id: string, hidden: boolean) => void;
		onmove: (id: string, by: -1 | 1) => void;
	} = $props();

	let collapsed = $state<string[]>([]);
	const visible = $derived(outlineVisible(drafts, new Set(collapsed)));
	const order = $derived(sectionOrders(drafts));
	const SHOWN = 2;
	const kids = (id: string) => drafts.filter((one) => one.parent === id);
	const mirror = (id: string) => DESKS.find((desk) => desk.id === id);
	const pad = (value: number) => String(value).padStart(2, '0');
	function toggleOutline(id: string) {
		collapsed = collapsed.includes(id) ? collapsed.filter((one) => one !== id) : [...collapsed, id];
	}
</script>

<ul class="ps-section-list" data-testid="section-list">
	{#each visible as desk (desk.id)}
		{@const row = mirror(desk.id)}
		{@const names = sources[desk.id] ?? []}
		{@const recent = recentSources[desk.id] ?? []}
		<li
			id={`section-${desk.id}`}
			class="ps-section"
			class:is-hidden={desk.hidden}
			class:is-changed={changed.has(desk.id)}
			class:is-sub={desk.parent !== null}
			data-desk={desk.id}
			data-ink={deskInk(desk.id)}
		>
			<span class="ps-move" role="group" aria-label={`Order for ${desk.name}`}>
				<button type="button" aria-label={`Move ${desk.name} up`} title="Move earlier in the print order" disabled={!canMove(drafts, desk.id, -1)} onclick={() => onmove(desk.id, -1)}>
					<svg width="12" height="8" viewBox="0 0 12 8" aria-hidden="true"><path d="M1 7l5-5 5 5" fill="none" stroke="currentColor" stroke-width="1.6" /></svg>
				</button>
				<button type="button" aria-label={`Move ${desk.name} down`} title="Move later in the print order" disabled={!canMove(drafts, desk.id, 1)} onclick={() => onmove(desk.id, 1)}>
					<svg width="12" height="8" viewBox="0 0 12 8" aria-hidden="true"><path d="M1 1l5 5 5-5" fill="none" stroke="currentColor" stroke-width="1.6" /></svg>
				</button>
			</span>
			<span class="ps-serial" aria-label={`Position ${order[desk.id] ?? ''} in the paper`}>{pad(order[desk.id] ?? 0)}</span>
			<span class="ps-format"><FormatArt format={row?.format ?? 'briefing'} /></span>
			<div class="ps-section-body">
				<strong class="ps-section-name">
					{#if kids(desk.id).length}
						<button
							class="ps-outline-toggle"
							type="button"
							aria-expanded={!collapsed.includes(desk.id)}
							aria-label={`${collapsed.includes(desk.id) ? 'Expand' : 'Collapse'} ${desk.name} sub-sections`}
							title="Collapse only folds this list and changes nothing in the paper."
							onclick={() => toggleOutline(desk.id)}
						><span aria-hidden="true">{collapsed.includes(desk.id) ? '▸' : '▾'}</span></button>
					{/if}
					{desk.name}
					{#if desk.hidden}<em class="ps-tag" title="Left out of the next edition">Hidden</em>{/if}
					{#if changed.has(desk.id)}<em class="ps-changed">Changed</em>{/if}
				</strong>
				<p class="ps-section-meta">
					<span>{row?.how ?? ''}</span>
					{#if kids(desk.id).length}
						<span class="ps-dot">·</span><b>{kids(desk.id).length} {kids(desk.id).length === 1 ? 'sub-section' : 'sub-sections'}</b>
					{/if}
					{#if names.length}
						<span class="ps-dot">·</span><b>{names.length} assigned {names.length === 1 ? 'source' : 'sources'}</b>
						<span class="ps-quiet">· {names.slice(0, SHOWN).join(', ')}{names.length > SHOWN ? ` +${names.length - SHOWN}` : ''}</span>
					{:else if !kids(desk.id).length && !recent.length}
						{#if row?.how}<span class="ps-dot">·</span>{/if}<span class="ps-quiet">No sources assigned · Stories may be filed here automatically</span>
					{/if}
					{#if recent.length}
						{#if row?.how || kids(desk.id).length || names.length}<span class="ps-dot">·</span>{/if}<span>Seen in the last edition: {recent.join(', ')}</span>
					{/if}
					{#if desk.parent === null && feedOf(desk)}
						<span class="ps-dot">·</span><a class="ps-add" href="{addPath}?setup={feedOf(desk)}&section={desk.id}" aria-label={`Add source to ${desk.name}`} title={`Add a source to ${desk.name}`}>Add source</a>
					{/if}
				</p>
			</div>
			<div class="ps-seg" role="group" aria-label={`Room for ${desk.name}`} aria-disabled={desk.hidden} title="Room sets how much space this section gets: less, usual or more.">
				{#each ROOMS as room (room)}
					<button type="button" aria-pressed={desk.room === room} disabled={desk.hidden} onclick={() => onroom(desk.id, room)}>{room}</button>
				{/each}
			</div>
			<button
				type="button"
				class="ps-eye"
				aria-pressed={desk.hidden}
				aria-label={`${desk.hidden ? 'Show' : 'Hide'} ${desk.name}`}
				title={desk.hidden ? 'Show this section in the next edition' : 'Leave this section out of the next edition'}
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
