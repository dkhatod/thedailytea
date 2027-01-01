<script lang="ts">
	interface Props {
		canPrint: boolean;
		href: string;
	}

	let { canPrint, href }: Props = $props();
</script>

{#if canPrint}
	<button
		type="button"
		onclick={() => window.print()}
		class="font-label border border-(--rule-strong) px-4 py-2 text-[13px] font-semibold hover:bg-(--ink) hover:text-(--paper)"
	>
		Print this edition
	</button>
{:else}
	<a
		{href}
		class="font-label border border-(--rule-strong) px-4 py-2 text-[13px] font-semibold hover:bg-(--ink) hover:text-(--paper)"
	>
		Print this edition
	</a>
{/if}
