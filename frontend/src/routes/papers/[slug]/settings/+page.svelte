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

<main class="surface-page">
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
	 * The layout gives a `desk` route no top padding and relies on a full-bleed
	 * screen (`.paper-screen`) to add the masthead's room back. This page is not
	 * one of those, so it reserves the space itself, or the press-room strip
	 * prints over the app's masthead.
	 */
	.surface-page {
		box-sizing: border-box;
		max-width: 1180px;
		margin-inline: auto;
		padding: calc(var(--masthead-space, 14rem) + 1.5rem) 1rem 4rem;
	}
	@media (min-width: 900px) {
		.surface-page {
			padding-inline: 2rem;
		}
	}
</style>
