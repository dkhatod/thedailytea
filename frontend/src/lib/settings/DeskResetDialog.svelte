<script lang="ts">
	import { untrack } from 'svelte';

	/**
	 * Replacing the layout is a sheet of paper like every other surface, and it says
	 * what it replaces before it does it.
	 *
	 * The dialog element belongs to the caller: the page setup panel opens it, and
	 * the container closes it after a successful reset.
	 */
	let {
		onready,
		action,
		sectionCount,
		blockTotal,
		resetting,
		buttonClass,
		onsubmit
	}: {
		onready: (element: HTMLDialogElement | null) => void;
		action: string;
		sectionCount: number;
		blockTotal: number;
		resetting: boolean;
		buttonClass: string;
		onsubmit: (event: SubmitEvent) => void;
	} = $props();

	let element = $state<HTMLDialogElement | null>(null);
	$effect(() => {
		const node = element;
		untrack(() => onready(node));
	});
</script>

<dialog bind:this={element} class="reset-dialog" aria-labelledby="reset-title" data-testid="reset-dialog">
	<form method="POST" {action} {onsubmit}>
		<h2 id="reset-title">Replace this layout?</h2>
		<p>
			This replaces {sectionCount} {sectionCount === 1 ? 'section' : 'sections'} and {blockTotal}
			{blockTotal === 1 ? 'block' : 'blocks'} with the Front page preset. Your schedule stays.
		</p>
		<div class="reset-actions">
			<button type="button" class="reset-cancel text-sm underline" onclick={() => element?.close()}
				>Keep my layout</button
			>
			<button class={buttonClass} disabled={resetting}>Replace layout</button>
		</div>
	</form>
</dialog>
