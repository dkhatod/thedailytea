<script lang="ts">
	import { warmRoute } from './preload';

	/** One way back, wherever the reader came from.
	 *
	 * The destination and its words belong to the host: settings returns Home, the
	 * notebook returns to the article or paper it was opened from. What the hosts
	 * share is the link itself — the arrow, the eager code fetch, and the optional
	 * warm of that route — so the behaviour cannot drift apart between them.
	 *
	 * The arrow is decoration: the accessible name is the words alone. */
	let {
		href,
		label,
		class: className = '',
		warm = false
	}: { href: string; label: string; class?: string; warm?: boolean } = $props();

	// This click is almost certainly next, so its code and data are fetched early.
	$effect(() => {
		if (warm) warmRoute(href);
	});
</script>

<a class={className} {href} data-sveltekit-preload-code="eager"><span aria-hidden="true">←</span> {label}</a>
