<script lang="ts">
	let { playing, onskip }: { playing: boolean; onskip: () => void } = $props();
</script>

<svelte:window
	onkeydown={(event) => {
		if (playing && event.key === 'Escape') onskip();
	}}
	onpointerdown={(event) => {
		if (playing && event.button === 0) onskip();
	}}
/>
