<script lang="ts">
	import { tick } from 'svelte';
	import { studySources } from './fixtures';

	let { sources, onChange, onOpen }: {
		sources: string[];
		onChange: (sources: string[]) => void;
		onOpen: (sourceId: string) => void;
	} = $props();
	const available = $derived(studySources.filter((s) => !sources.includes(s.item.title!)));

	async function removeSource(title: string, button: HTMLButtonElement) {
		const container = button.closest('.sources-property');
		const index = sources.indexOf(title);
		onChange(sources.filter((s) => s !== title));
		await tick();
		const remaining = container?.querySelectorAll<HTMLButtonElement>('.remove-source');
		const next = remaining?.[Math.min(index, remaining.length - 1)] ?? container?.querySelector<HTMLSelectElement>('select');
		next?.focus({ preventScroll: true });
	}
</script>

<div class="sources-property">
	<ul aria-label="Attached sources">
		{#each sources as title (title)}
			{@const source = studySources.find((s) => s.item.title === title)}
			<li>
				{#if source}<button class="source-title" type="button" onclick={() => onOpen(source.id)}>{title}</button>
				{:else}<span>{title}</span>{/if}
				<button class="icon-button remove-source" type="button" aria-label="Remove source {title}" title="Remove from this note’s Sources" onclick={(event) => removeSource(title, event.currentTarget)}>×</button>
			</li>
		{/each}
	</ul>
	<label><span class="sr-only">Add source</span><select value="" disabled={!available.length} onchange={(event) => {
		const title = event.currentTarget.value;
		if (title && !sources.includes(title)) onChange([...sources, title]);
		event.currentTarget.value = '';
	}}><option value="" disabled>{available.length ? '＋ Add source…' : 'All sample sources attached'}</option>{#each available as source (source.id)}<option value={source.item.title}>{source.item.title}</option>{/each}</select></label>
</div>
