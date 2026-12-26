<script lang="ts">
	   
                                                              
                                                                       
                                                                     
                                                                        
                                                                       
                                                                      
    
	import { cx } from './cloth';
	import { TERMS } from './terms';
	import { IC } from './icons';
	import type { SectionRow } from './types';

	interface Props {
		sections: SectionRow[];
		                                                        
		counts: Map<string, number>;
		                                                                           
		clothOf: (sectionId: string) => string;
		selectedId: string;
		openIds: Set<string>;
		onSelect: (id: string) => void;
		onToggleOpen: (id: string) => void;
		onDropSection: (sectionId: string) => void;
		                                                                    
		deviceIds?: ReadonlySet<string>;
	}

	let { sections, counts, clothOf, selectedId, openIds, onSelect, onToggleOpen, onDropSection, deviceIds }: Props = $props();

	const tops = $derived(sections.filter((s) => !s.parent || !sections.some((x) => x.id === s.parent)));
	const kidsOf = (id: string) => sections.filter((s) => s.parent === id);
	const initial = (name: string) => (name.trim()[0] || '?').toUpperCase();

	let dropId = $state<string | null>(null);
	function dragAttrs(id: string) {
		return {
			ondragover: (e: DragEvent) => {
				if ((e.dataTransfer?.types ?? []).includes('text/plain')) {
					e.preventDefault();
					dropId = id;
				}
			},
			ondragenter: (e: DragEvent) => {
				if ((e.dataTransfer?.types ?? []).includes('text/plain')) {
					e.preventDefault();
					dropId = id;
				}
			},
			ondragleave: () => { if (dropId === id) dropId = null; },
			ondrop: (e: DragEvent) => {
				e.preventDefault();
				dropId = null;
				onDropSection(id);
			}
		};
	}
</script>

<nav class="tree" aria-label={TERMS.shelves}>
	<div class="tree-h">{TERMS.shelves}</div>
	<div class="shelf">
		{#each tops as d (d.id)}
			{@const kids = kidsOf(d.id)}
			{@const open = openIds.has(d.id)}
			<div class="shelfitem">
				<button
					class="desk book"
					style={cx(clothOf(d.id))}
					data-desk={d.id}
					class:drop={dropId === d.id}
					class:ps-dim={d.hidden}
					aria-current={selectedId === d.id ? 'true' : undefined}
					title={d.name}
					onclick={() => onSelect(d.id)}
					{...dragAttrs(d.id)}
				>
					<span class="ini mark-s">{initial(d.name)}</span>
					<span class="dn">{d.name}</span>
					<span class="dc">{counts.get(d.id) ?? 0}</span>
					{#if kids.length}
						<!-- svelte-ignore a11y_click_events_have_key_events -->
						<span
							class="chev"
							data-open={open}
							role="button"
							tabindex="-1"
							aria-label="{open ? 'Collapse' : 'Expand'} {d.name}"
							onclick={(e) => { e.stopPropagation(); onToggleOpen(d.id); }}
						>{@html IC.chev}</span>
					{:else}
						<span class="chev ph"></span>
					{/if}
				</button>
				{#if kids.length && open}
					<div class="slips">
						{#each kids as k (k.id)}
							<button
								class="desk lv1"
								style={cx(clothOf(k.id))}
								data-desk={k.id}
								class:drop={dropId === k.id}
								class:ps-dim={k.hidden}
								class:ps-device={deviceIds?.has(k.id)}
								aria-current={selectedId === k.id ? 'true' : undefined}
								title={deviceIds?.has(k.id) ? `${k.name} (on this device)` : k.name}
								onclick={() => onSelect(k.id)}
								{...dragAttrs(k.id)}
							>
								<span class="dn">{k.name}</span>
								<span class="dc">{counts.get(k.id) ?? 0}</span>
							</button>
						{/each}
					</div>
				{/if}
			</div>
		{/each}
	</div>
</nav>

<style>
	.ps-dim { opacity: 0.55; }
	.ps-device { opacity: 0.8; }
	.ps-device .dn::after { content: ' · device'; font-size: 0.6875rem; opacity: 0.75; }
</style>
