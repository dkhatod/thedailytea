<script lang="ts">
	let { notice, pending, onSwitch, onRetry }: {
		notice: string | null;
		pending: boolean;
		onSwitch: () => void;
		onRetry: () => void;
	} = $props();
</script>

{#if notice}
	<div class="frame-notice" role="status">
		<span>{notice}</span>
		{#if pending}
			<button type="button" onclick={onSwitch}>Switch from start</button>
		{:else}
			<button type="button" onclick={onRetry}>Retry</button>
		{/if}
	</div>
{/if}

<style>
	.frame-notice {
		position: fixed;
		z-index: 100;
		left: 1rem;
		bottom: 1rem;
		background: #fff;
		color: #111;
		padding: 0.75rem;
		border: 1px solid #777;
		display: flex;
		gap: 0.75rem;
		align-items: center;
	}
	@media print {
		.frame-notice { display: none; }
	}
</style>
