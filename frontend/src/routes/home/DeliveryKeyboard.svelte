<script lang="ts">
	let { playing, onskip }: { playing: boolean; onskip: () => void } = $props();
</script>

<svelte:window onkeydown={(event) => {
	if (!playing) return;
	if (event.key === 'Escape') onskip();
	if (event.key === 'Tab') {
		event.preventDefault();
		document.querySelector<HTMLButtonElement>('.delivery-scene .skip')?.focus();
	}
}} />
