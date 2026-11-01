<script lang="ts">
	import type { Snippet } from 'svelte';
	let { children, onclose }: { children: Snippet; onclose: () => void } = $props();
	function modal(node: HTMLDialogElement) {
		const trigger = document.activeElement as HTMLElement | null;
		const root = document.documentElement;
		const overflow = root.style.overflow;
		const gutter = root.style.scrollbarGutter;
		root.style.scrollbarGutter = 'stable';
		root.style.overflow = 'hidden';
		// SSR's open dialog is the native no-JS fallback, promoted after hydration.
		node.close();
		node.showModal();
		return () => {
			node.close();
			root.style.overflow = overflow;
			root.style.scrollbarGutter = gutter;
			if (trigger?.isConnected) trigger.focus({ preventScroll: true });
		};
	}
</script>

<!--
	A real element, not ::backdrop. The server renders <dialog open>, which is
	non-modal, and a backdrop cannot exist until showModal() runs — so a refresh
	showed the card on bare white before the dim arrived. Page content paints
	below the top layer, so this sits behind the dialog in both states.
-->
<div class="veil" aria-hidden="true"></div>

<dialog open class="popup" aria-label="Source settings" {@attach modal} oncancel={(event) => { event.preventDefault(); onclose(); }}>
	{@render children()}
</dialog>

<style>
	.veil { position: fixed; inset: 0; background: var(--veil); pointer-events: none; }
	/* inset:0 + margin:auto centres the dialog in both states, so the card does
	   not move when showModal() promotes it. It also stops the engines disagreeing
	   about where a non-modal <dialog> sits. */
	.popup { position: fixed; inset: 0; margin: auto; padding: 0; width: min(520px, calc(100% - 24px)); max-width: none; max-height: calc(100dvh - 24px); background: var(--pp-paper); border: 0; box-shadow: 0 18px 48px rgb(47 39 28 / 0.14), 0 2px 6px rgb(47 39 28 / 0.07); border-radius: 6px; overflow: auto; overscroll-behavior: contain; }
	/* The veil above is the only dim; a native backdrop would stack on top of it. */
	.popup::backdrop { background: transparent; }
	@media (max-width: 420px) { .popup { width: calc(100% - 16px); } }
</style>
