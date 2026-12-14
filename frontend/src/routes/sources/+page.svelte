<script lang="ts">
	import { beforeNavigate, goto, invalidateAll } from '$app/navigation';
	import { onDestroy } from 'svelte';
	import { page } from '$app/state';
	import HomeOverview from './HomeOverview.svelte';
	import SettingsPopup from '../../lib/settings/SettingsPopup.svelte';
	import SourceSettingsCard from '../../lib/settings/SourceSettingsCard.svelte';
	import SourceSetupCard from '../../lib/settings/SourceSetupCard.svelte';
	import SourceLookMenu from '../../lib/settings/SourceLookMenu.svelte';
	import { type SourceSettings } from '../../lib/settings/schemaForm';
	import { lastSuccessOf } from '../../lib/paper/sources';
	import { type FieldError } from '../../lib/settings/validate';
	import {
		abortPrefetches,
		cachedSettings,
		invalidateSettings,
		prefetchSettings
	} from '../../lib/settings/prefetch';
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();
	let loadingSettings = $state(false);
	beforeNavigate((navigation) => { if (!navigation.shallow) stopSettingsReads(); });
	onDestroy(stopSettingsReads);
	// The card opens from `?settings=<id>`: server-rendered on a reload or a shared
	// link, and held in navigation state when it is opened in place.
	const popupSettings = $derived(
		(typeof window !== 'undefined' ? page.state.sourceSettings : undefined) ?? data.openSettings ?? undefined
	);
	// The setup card opens from `?setup=<plugin>` (the AllEvents card's Add
	// button, or a pasted allevents link): create mode for the settings card.
	const setupOpen = $derived(Boolean(data.openSetup));
	const settingsOpen = $derived(Boolean(popupSettings) || setupOpen || data.settingsError !== null);
	const working = $derived(data.job?.status === 'pending' || data.job?.status === 'running');
	// The pour covers this page while it runs, so it must not reload the document
	// under the sheet: it asks for fresh data instead, and the scene follows it.
	const pouring = $derived(Boolean(data.reveal));
	$effect(() => {
		if (!pouring || !working) return;
		const timer = setInterval(() => void invalidateAll(), 2000);
		return () => clearInterval(timer);
	});
	// `form` carries every action on this route. Save results are the only ones
	// with `saved` or `errors`, so detect them by field rather than by action name.
	const saveResult = $derived(
		form && ('saved' in form || 'errors' in form)
			? (form as { message?: string; errors?: FieldError[]; saved?: boolean })
			: null
	);
	// The setup card's own result shape (a failed create keeps its drafts).
	// Where the open card's source prints, from the page's one layout read. A card
	// opened in place uses the same map as one opened from `?settings=`.
	const lookResult = $derived(
		form && form.action === 'blockLook' ? (form as { message?: string }) : null
	);
	const setupResult = $derived(
		form && form.action === 'setupSource' ? (form as { message?: string; errors?: FieldError[] }) : null
	);

	// --- opening the card -------------------------------------------------
	// Press opens (pointerdown), a 120 ms hover dwell starts the read early,
	// and a click after either finds a warm cache entry. Keyboard activation
	// arrives as a click with detail 0; pointer clicks are ignored here.
	const hoverDwellMs = 120;
	let hoverTimer: ReturnType<typeof setTimeout> | undefined;

	function sourceIdOf(trigger: HTMLAnchorElement): string {
		return new URL(trigger.href).searchParams.get('settings') ?? '';
	}

	/** The read the cache, the hover prefetch and the open share; concurrent
	 * calls dedupe to one fetch. */
	function readSettings(trigger: HTMLAnchorElement) {
		const sourceId = sourceIdOf(trigger);
		// The BFF read is explicitly private/no-store, unlike a reusable route preload.
		return prefetchSettings(sourceId, (signal) =>
			fetch(`/api/sources/${encodeURIComponent(sourceId)}/settings`, { cache: 'no-store', signal })
		);
	}

	async function openCard(trigger: HTMLAnchorElement) {
		if (loadingSettings) return;
		const href = trigger.href;
		const hit = cachedSettings(sourceIdOf(trigger));
		if (hit) {
			await goto(href, { shallow: true, state: { sourceSettings: hit, inPlace: true } });
			return;
		}
		loadingSettings = true;
		try {
			const result = await readSettings(trigger);
			if (result.kind === 'ok') {
				await goto(href, { shallow: true, state: { sourceSettings: result.settings, inPlace: true } });
			} else if (result.kind === 'failed') await goto(href);
			// aborted: a navigation or unmount already took the wheel.
		} finally {
			loadingSettings = false;
		}
	}

	async function openSettings(event: MouseEvent) {
		if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
		event.preventDefault();
		if (event.detail !== 0) return; // Suppress navigation: pointerdown already opened.
		const trigger = event.currentTarget as HTMLAnchorElement;
		trigger.focus({ preventScroll: true }); // WebKit does not focus clicked links.
		await openCard(trigger);
	}

	function openSettingsDown(event: PointerEvent) {
		if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
		event.preventDefault();
		const trigger = event.currentTarget as HTMLAnchorElement;
		trigger.focus({ preventScroll: true }); // WebKit does not focus pressed links.
		void openCard(trigger);
	}

	function settingHover(event: PointerEvent) {
		// Real hover media only: touch has no dwell, and a fly-over must not
		// spend a pooler round-trip.
		if (event.pointerType !== 'mouse' || !window.matchMedia('(hover: hover)').matches) return;
		clearTimeout(hoverTimer);
		const trigger = event.currentTarget as HTMLAnchorElement;
		hoverTimer = setTimeout(() => void readSettings(trigger), hoverDwellMs);
	}

	function settingHoverLeave() {
		clearTimeout(hoverTimer);
	}

	function stopSettingsReads() {
		settingHoverLeave();
		abortPrefetches();
	}

	function closeSettings(event?: MouseEvent) {
		event?.preventDefault();
		// Opened in place: step back to the bare paper. Opened from a link or a
		// reload — and after a save, which carries state over — replace the entry
		// and refetch. A shallow goto skips that fetch, so the data that
		// server-rendered the card survives and the card never closes.
		if (page.state.sourceSettings && page.state.inPlace) history.back();
		else void goto('/sources', { replace: true });
	}

	function savedSettings(settings: SourceSettings) {
		if (page.state.sourceSettings?.id !== settings.id) return;
		invalidateSettings(settings.id); // the prefetched copy is stale
		void goto(window.location.href, {
			shallow: true,
			replace: true,
			state: { sourceSettings: settings, inPlace: page.state.inPlace }
		});
	}
</script>

<svelte:head>
	<title>Your paper · The Daily Tea</title>
	{#if working && !pouring && !loadingSettings && !settingsOpen}
		<!-- Poll the generate job without JavaScript: reload until it finishes.
		     The pour keeps its own beat (below) so the sheet never restarts. -->
		<meta http-equiv="refresh" content="2" />
	{/if}
</svelte:head>

<HomeOverview
	{data}
	{form}
	onsettings={openSettings}
	onsettingsdown={openSettingsDown}
	onsettinghover={settingHover}
	onsettinghoverleave={settingHoverLeave}
/>

{#if settingsOpen}
	<SettingsPopup onclose={closeSettings}>
		{#if popupSettings}
			{#key popupSettings.id}
				<SourceSettingsCard
					settings={popupSettings}
					knownTags={data.tags}
					lastSuccessAt={lastSuccessOf(data.sources, popupSettings.id)}
					action={`?settings=${encodeURIComponent(popupSettings.id)}&/save`}
					result={saveResult}
					closeHref="/sources"
					onclose={closeSettings}
					onsaved={savedSettings}
				/>
				<!-- A sibling of the card, not a child: the card is one <form>, and a
				     form inside a form is invalid HTML. The parser drops the inner one,
				     so the server's markup and the hydrated DOM would disagree. -->
				<SourceLookMenu
					appearances={data.appearances[popupSettings.id] ?? []}
					sourceId={popupSettings.id}
					sourceName={popupSettings.name}
					action={`?settings=${encodeURIComponent(popupSettings.id)}&/blockLook`}
					result={lookResult}
				/>
			{/key}
		{:else if setupOpen && data.openSetup}
			{#key `${data.openSetup.id}:${data.setupLink ?? ''}`}
				<SourceSetupCard
					plugin={data.openSetup}
					link={data.setupLink ?? ''}
					section={page.url.searchParams.get('section') ?? ''}
					result={setupResult}
					action="?/setupSource"
					closeHref="/sources"
					onclose={closeSettings}
				/>
			{/key}
		{:else}
			<div class="settings-error">
				<p role="alert">{data.settingsError}</p>
				<a href="/sources" class="text-sm font-semibold underline">Close</a>
			</div>
		{/if}
	</SettingsPopup>
{/if}

<style>
	.settings-error { padding: 18px; font: 13px/1.5 system-ui, -apple-system, 'Segoe UI', sans-serif; color: #302c25; }
	.settings-error p { margin: 0 0 14px; }
</style>
