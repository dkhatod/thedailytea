<script lang="ts">
	/**
	 * Paper settings, in a dialog (ADR-0043; TASK-DK0104).
	 *
	 * The same surface the page renders, in the same `SettingsSurface` component:
	 * this file adds the container and the read, nothing else. That is the point
	 * of the ADR's first decision — a popup that reimplemented the page would
	 * drift from it the first time a control changed.
	 */
	import { untrack } from 'svelte';
	import SettingsSurface from './SettingsSurface.svelte';
	import { modalAttach } from './modal';
	import type { PaperSettingsData } from './data';

	let {
		slug,
		section = null,
		onclose
	}: {
		/** The paper being edited. */
		slug: string;
		/** The section to open with, e.g. from a link. */
		section?: string | null;
		onclose: () => void;
	} = $props();

	// Raw, not deep-state: the surface clones this layout, and a Svelte proxy is
	// not structured-cloneable.
	let data = $state.raw<PaperSettingsData | null>(null);
	let failure = $state<string | null>(null);
	/** The open section, owned here because a dialog has no URL of its own. */
	let open = $state<string | null>(untrack(() => section));

	$effect(() => {
		const controller = new AbortController();
		const url = `/papers/${encodeURIComponent(slug)}/settings/draft`;
		(async () => {
			try {
				const response = await fetch(url, { signal: controller.signal });
				if (!response.ok) throw new Error('unavailable');
				data = (await response.json()) as PaperSettingsData;
			} catch (error) {
				if (controller.signal.aborted) return;
				failure = 'The paper could not be read just now. Try again in a moment.';
			}
		})();
		return () => controller.abort();
	});

	const saveUrl = $derived(`/papers/${encodeURIComponent(slug)}/settings/draft`);
	const resetUrl = $derived(`/papers/${encodeURIComponent(slug)}/settings/draft?action=reset`);
</script>

<dialog
	open
	class="paper-dialog"
	aria-label="Paper settings"
	{@attach modalAttach}
	oncancel={(event) => {
		event.preventDefault();
		onclose();
	}}
>
	{#if data}
		<SettingsSurface
			{data}
			variant="dialog"
			saveUrl={saveUrl}
			resetUrl={resetUrl}
			openSection={open}
			onopen={(key) => (open = key)}
			{onclose}
		/>
	{:else}
		<div class="dialog-wait" role="status">
			{#if failure}
				<p class="wait-title">{failure}</p>
				<button type="button" class="wait-close" onclick={onclose}>Close</button>
			{:else}
				<p class="wait-title">Fetching your paper…</p>
				<p class="wait-note">It is one compose of the draft you saved.</p>
			{/if}
		</div>
	{/if}
</dialog>

<style>
	.paper-dialog {
		position: fixed;
		inset: 0;
		margin: auto;
		padding: 0;
		width: min(1120px, calc(100vw - 2rem));
		max-width: none;
		max-height: calc(100dvh - 2rem);
		background: var(--pp-paper);
		color: var(--pp-ink);
		border: 1px solid var(--pp-edge-2);
		border-radius: 0;
		box-shadow:
			0 24px 60px rgb(47 39 28 / 0.18),
			0 2px 6px rgb(47 39 28 / 0.06);
		overflow: auto;
		overscroll-behavior: contain;
	}
	.paper-dialog::backdrop {
		background: rgb(42 26 16 / 0.28);
	}
	.dialog-wait {
		padding: 4rem 2rem;
		text-align: center;
	}
	.wait-title {
		margin: 0;
		font-family: var(--font-headline);
		font-size: 1.1rem;
	}
	.wait-note {
		margin: 0.4rem 0 0;
		font-size: 0.85rem;
		color: var(--pp-ink-2);
	}
	.wait-close {
		margin-top: 1.2rem;
		border: 1px solid var(--pp-coffee);
		background: none;
		color: var(--pp-coffee);
		padding: 0.45rem 0.9rem;
		font-family: var(--font-ui);
		font-size: 0.7rem;
		letter-spacing: 0.16em;
		text-transform: uppercase;
		cursor: pointer;
	}
	@media (max-width: 720px) {
		.paper-dialog {
			width: 100vw;
			max-height: 100dvh;
			border: 0;
		}
	}
</style>
