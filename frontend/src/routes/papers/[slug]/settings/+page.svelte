<script lang="ts">
/**
 * Paper settings, as a page (ADR-0043; TASK-DK0104).
 *
 * The surface is one component; this route gives it a page, a URL for the open
 * section, and the paper's own ends of the save path.
 */
import { replaceState } from '$app/navigation';
import { page } from '$app/state';
import SettingsSurface from '../../../../lib/settings/SettingsSurface.svelte';
import type { PageProps } from './$types';

let { data, form }: PageProps = $props();

const slug = $derived(data.slug);
/** The open section lives in the URL, so it reloads and shares. */
const requested = $derived(page.url.searchParams.get('section'));

function openSection(key: string | null) {
	const url = new URL(page.url.href);
	if (key) url.searchParams.set('section', key);
	else url.searchParams.delete('section');
	// The open section is view state, not a route: `replaceState` rewrites the
	// URL without a navigation, so a click cannot re-load the paper or steal
	// focus from the row the reader just used.
	replaceState(url, {});
}
</script>

<svelte:head>
	<title>Paper settings · The Daily Tea</title>
</svelte:head>

<main class="surface-page paper-ground">
	<SettingsSurface
		{data}
		{form}
		saveUrl={`/papers/${encodeURIComponent(slug)}/settings/draft`}
		resetUrl={`/papers/${encodeURIComponent(slug)}/settings/draft?action=reset`}
		formAction="?/save"
		resetFormAction="?/reset"
		openSection={requested}
		onopen={openSection}
	/>
</main>

<style>
	/*
	 * Settings stands on the newsstand's ground (`.paper-ground`): the light above
	 * the masthead comes from the page, not from a flat fill, so a reader moving
	 * from /home to here does not change the paper under them. The layout hands
	 * the masthead's room to a full-bleed surface, so this page reserves it.
	 */
	.surface-page {
		box-sizing: border-box;
		margin: 0;
		padding: 0 0 4rem;
	}
	@media (width >= 1200px) {
		:global(html[data-js]) .surface-page { padding-bottom: 0; }
	}
</style>
