<script lang="ts">
	import type { FieldKind } from './schemaForm';

	/** A row's type at a glance. Decorative: the row's label carries the meaning.
	 * `plugin`, `tags` and `health` are the read-only "about the source" rows. */
	let {
		kind,
		readOnly = false
	}: { kind: FieldKind | 'plugin' | 'tags' | 'health'; readOnly?: boolean } = $props();
</script>

<svg
	aria-hidden="true"
	viewBox="0 0 16 16"
	class="size-4 shrink-0 text-neutral-500"
	fill="none"
	stroke="currentColor"
	stroke-width="1.5"
	stroke-linecap="round"
	stroke-linejoin="round"
>
	{#if kind === 'plugin'}
		<path d="M6 2.5h4v2a1.5 1.5 0 0 0 3 0v-2" /><rect x="2.5" y="4.5" width="11" height="9" rx="1.5" />
	{:else if kind === 'tags'}
		<path d="M2.5 2.5h5.5l5.5 5.5-5.5 5.5-5.5-5.5z" /><circle cx="5.5" cy="5.5" r="1" />
	{:else if kind === 'health'}
		<path d="M1.5 8.5h3l1.5-4 3 8 1.5-4h4" />
	{:else if readOnly}
		<rect x="3.5" y="7" width="9" height="6.5" rx="1" /><path d="M5.5 7V5a2.5 2.5 0 0 1 5 0v2" />
	{:else if kind === 'checkbox'}
		<rect x="2.5" y="2.5" width="11" height="11" rx="2" /><path d="m5.5 8 2 2 3-4" />
	{:else if kind === 'number'}
		<path d="M6 2.5 5 13.5M11 2.5l-1 11M2.5 6h11M2.5 10h11" />
	{:else if kind === 'url'}
		<path d="M7 9a3 3 0 0 0 4.2 0l2-2a3 3 0 0 0-4.2-4.2L8 3.8" />
		<path d="M9 7a3 3 0 0 0-4.2 0l-2 2A3 3 0 0 0 7 13.2l1-1" />
	{:else if kind === 'select'}
		<path d="M2.5 4h1M2.5 8h1M2.5 12h1M6 4h7.5M6 8h7.5M6 12h7.5" />
	{:else if kind === 'secret'}
		<circle cx="5.5" cy="10.5" r="3" /><path d="m7.6 8.4 5.9-5.9M11.5 4.5l1.5 1.5" />
	{:else if kind === 'json'}
		<path d="M5.5 2.5c-1.5 0-2 .7-2 2v1.5c0 1-.5 2-1.5 2 1 0 1.5 1 1.5 2v1.5c0 1.3.5 2 2 2" />
		<path d="M10.5 2.5c1.5 0 2 .7 2 2v1.5c0 1 .5 2 1.5 2-1 0-1.5 1-1.5 2v1.5c0 1.3-.5 2-2 2" />
	{:else}
		<path d="M2.5 4h11M2.5 8h11M2.5 12h7" />
	{/if}
</svg>
