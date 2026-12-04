<script lang="ts">
	import { groupSources } from '../../lib/paper/sources';
	import type { Source } from '../../lib/paper/types';

	let { sources, selected }: { sources: Source[]; selected?: string[] } = $props();
	const groups = $derived(groupSources(sources));
</script>

<fieldset class="source-picker">
	<legend>Choose your sources</legend>
	<p class="hint">Add any extra sources first. Uncheck what you don’t want; your choices are saved when you create the paper.</p>
	<input type="hidden" name="selection_present" value="1" />
	<!-- svelte-ignore a11y_no_noninteractive_tabindex: keyboard users must be able to scroll the list -->
	<div class="source-list" role="region" aria-label="Choose your sources" tabindex="0">
		{#each groups as group (group.key)}
			<section aria-label={group.label}>
				<h3>{group.label}</h3>
				<ul>
					{#each group.sources as source (source.id)}
						<li>
							<input type="hidden" name="shown_source" value={source.id} />
							<label>
								<input type="checkbox" name="selected_source" value={source.id} checked={selected === undefined || selected.includes(source.id)} />
								<span>{source.name}</span>
							</label>
						</li>
					{/each}
				</ul>
			</section>
		{:else}
			<p class="empty">No sources yet. Add one above, or create an empty paper.</p>
		{/each}
	</div>
</fieldset>

<style>
	.source-picker { border: 0; padding: 0; margin: 0 0 1.75rem; min-width: 0; }
	legend { font-family: var(--font-display, inherit); font-size: 1.4rem; font-weight: 700; }
	.hint { margin: .35rem 0 .9rem; color: var(--pp-ink-2); font-size: .95rem; }
	.source-list { max-height: 24rem; overflow-y: auto; overscroll-behavior: contain; border-block: 1px solid var(--pp-ink); padding: .3rem .65rem .75rem; }
	.source-list:focus-visible { outline: 2px solid var(--pp-ink); outline-offset: 3px; }
	section + section { border-top: 1px solid var(--pp-rule, #d9cdb9); }
	h3 { margin: .85rem 0 .25rem; font-size: .75rem; letter-spacing: .08em; text-transform: uppercase; }
	ul { list-style: none; padding: 0; margin: 0; }
	label { display: flex; align-items: center; gap: .7rem; min-height: 2.65rem; cursor: pointer; }
	input[type='checkbox'] { width: 1.05rem; height: 1.05rem; accent-color: var(--pp-ink); flex: none; }
	.empty { margin: 1rem 0; }
</style>
