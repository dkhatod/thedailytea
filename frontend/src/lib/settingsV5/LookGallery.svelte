<script lang="ts">
	import { LOOKS } from './generated/styleRows';

	let { paperName }: { paperName: string } = $props();
</script>

<p class="ps-help ps-look-help">Look is a preview from the style. Choosing a look is not saved yet.</p>
<div class="ps-gallery">
	{#each LOOKS as look (look.id)}
		<div
			class="ps-look-card"
			style:--ps-look-stock={look.stock}
			style:--ps-look-ink={look.ink}
			style:--ps-look-accent={look.accent}
			style:--ps-look-second={look.second}
			aria-disabled="true"
			title="Reference only; choosing this look is not saved yet."
		>
			<div class="ps-look-lead" style:font-weight={look.weight}>
				<span class="ps-look-ms">{paperName}</span>
				<span class="ps-look-plate" class:type={look.lead === 'type'} class:split={look.lead === 'split'}></span>
				<strong>The paper the valley kept</strong>
			</div>
			<div class="ps-look-caption">
				<span class="ps-look-name">{look.name}</span>
				<span class="ps-look-sentence">{look.sentence}</span>
			</div>
		</div>
	{/each}
</div>
