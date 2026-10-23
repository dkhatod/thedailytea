<script lang="ts">
	import { beforeNavigate, goto } from '$app/navigation';
	import { onDestroy } from 'svelte';
	import { page } from '$app/state';
	import HomeOverview from './HomeOverview.svelte';
	import SettingsPopup from '../../lib/settings/SettingsPopup.svelte';
	import SourceSettingsCard from '../../lib/settings/SourceSettingsCard.svelte';
	import { type SourceSettings } from '../../lib/settings/schemaForm';
	import type { FieldError } from '../../lib/settings/validate';
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();
	let loadingSettings = $state(false);
	let pendingSettings: AbortController | undefined;
	beforeNavigate((navigation) => { if (!navigation.shallow) pendingSettings?.abort(); });
	onDestroy(() => pendingSettings?.abort());
	// The card opens from `?settings=<id>`: server-rendered on a reload or a shared
	// link, and held in navigation state when it is opened in place.
	const popupSettings = $derived(
		(typeof window !== 'undefined' ? page.state.sourceSettings : undefined) ?? data.openSettings ?? undefined
	);
	const settingsOpen = $derived(Boolean(popupSettings) || data.settingsError !== null);
	const working = $derived(data.job?.status === 'pending' || data.job?.status === 'running');
	// `form` carries every action on this route. Save results are the only ones
	// with `saved` or `errors`, so detect them by field rather than by action name.
	const saveResult = $derived(
		form && ('saved' in form || 'errors' in form)
			? (form as { message?: string; errors?: FieldError[]; saved?: boolean })
			: null
	);

	async function openSettings(event: MouseEvent) {
		if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
		event.preventDefault();
		if (loadingSettings) return;
		const trigger = event.currentTarget as HTMLAnchorElement;
		trigger.focus({ preventScroll: true }); // WebKit does not focus clicked links.
		const href = trigger.href;
		loadingSettings = true;
		const controller = new AbortController();
		pendingSettings = controller;
		try {
			// The BFF read is explicitly private/no-store, unlike a reusable route preload.
			const sourceId = new URL(href).searchParams.get('settings') ?? '';
			const loaded = await fetch(`/api/sources/${encodeURIComponent(sourceId)}/settings`, { cache: 'no-store', signal: controller.signal });
			if (loaded.ok) {
				const settings = await loaded.json() as SourceSettings;
				await goto(href, { shallow: true, state: { sourceSettings: settings, inPlace: true } });
			} else await goto(href);
		} catch { if (!controller.signal.aborted) await goto(href); }
		finally {
			if (pendingSettings === controller) { pendingSettings = undefined; loadingSettings = false; }
		}
	}

	function closeSettings(event?: MouseEvent) {
		event?.preventDefault();
		// Opened in place: step back to the bare paper. Opened from a link or a
		// reload — and after a save, which carries state over — replace the entry
		// and refetch. A shallow goto skips that fetch, so the data that
		// server-rendered the card survives and the card never closes.
		if (page.state.sourceSettings && page.state.inPlace) history.back();
		else void goto('/home', { replace: true });
	}

	function savedSettings(settings: SourceSettings) {
		if (page.state.sourceSettings?.id !== settings.id) return;
		void goto(window.location.href, {
			shallow: true,
			replace: true,
			state: { sourceSettings: settings, inPlace: page.state.inPlace }
		});
	}
</script>

<svelte:head>
	<title>Your paper · The Daily Tea</title>
	{#if working && !loadingSettings && !settingsOpen}
		<!-- Poll the generate job without JavaScript: reload until it finishes. -->
		<meta http-equiv="refresh" content="2" />
	{/if}
</svelte:head>

<HomeOverview {data} {form} onsettings={openSettings} />

{#if settingsOpen}
	<SettingsPopup onclose={closeSettings}>
		{#if popupSettings}
			{#key popupSettings.id}
				<SourceSettingsCard
					settings={popupSettings}
					action={`?settings=${encodeURIComponent(popupSettings.id)}&/save`}
					result={saveResult}
					closeHref="/home"
					onclose={closeSettings}
					onsaved={savedSettings}
				/>
			{/key}
		{:else}
			<div class="settings-error">
				<p role="alert">{data.settingsError}</p>
				<a href="/home" class="text-sm font-semibold underline">Close</a>
			</div>
		{/if}
	</SettingsPopup>
{/if}

<style>
	.settings-error { padding: 18px; font: 13px/1.5 system-ui, -apple-system, 'Segoe UI', sans-serif; color: #302c25; }
	.settings-error p { margin: 0 0 14px; }
</style>
