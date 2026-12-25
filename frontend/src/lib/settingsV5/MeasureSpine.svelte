<script lang="ts">
	import { deskInk } from './directions';
	import type { DeskDraft, Room } from './deskChoices';
	import { roomMeasure } from './measure';

	let { drafts }: { drafts: DeskDraft[] } = $props();
	const measure = $derived(roomMeasure(drafts));
	const roomLabel = (room: Room) => (room === 'less' ? 'Less room' : room === 'more' ? 'More room' : 'Usual room');
</script>

<section class="ps-spine" aria-label="Room measure">
	<header class="ps-spine-head">
		<span class="ps-spine-title">Room measure</span>
		<span class="ps-spine-count">{measure.shown} of {drafts.length} sections shown</span>
	</header>
	{#if measure.segments.length}
		<div class="ps-spine-ribbon">
			{#each measure.segments as seg (seg.id)}
				<a
					class="ps-spine-seg"
					href={`#section-${seg.id}`}
					data-ink={deskInk(seg.id)}
					style={`flex-grow:${seg.weight}`}
					title={`${seg.name}: ${roomLabel(seg.room)}`}
				>
					<span class="ps-spine-label">{seg.name}</span>
					<span class="ps-spine-room">{seg.room}</span>
					{#if seg.children.length}
						<span class="ps-spine-sub" aria-hidden="true">
							{#each seg.children as child (child.id)}
								<span class="ps-spine-subseg" data-ink={deskInk(child.id)} style={`flex-grow:${child.weight}`}></span>
							{/each}
						</span>
					{/if}
				</a>
			{/each}
		</div>
	{:else}
		<p class="ps-spine-empty">No sections are shown. Choose Show on a section to bring it back into the measure.</p>
	{/if}
	{#if measure.hiddenDesks.length}
		<div class="ps-spine-shelf" role="group" aria-label="Held back from the next edition">
			<span class="ps-shelf-label">Held back</span>
			{#each measure.hiddenDesks as desk (desk.id)}
				<a class="ps-shelf-item" href={`#section-${desk.id}`} data-ink={deskInk(desk.id)}>{desk.name}</a>
			{/each}
		</div>
	{/if}
</section>
