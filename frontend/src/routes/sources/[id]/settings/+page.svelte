<script lang="ts">
	import SourceSettingsCard from '../../../../lib/settings/SourceSettingsCard.svelte';
	import type { PageProps } from './$types';

	let { data, form, params }: PageProps = $props();
	const settings = $derived(data.settings);
</script>

<svelte:head>
	<title>{settings ? `${settings.name} settings` : 'Source settings'} · The Daily Tea</title>
</svelte:head>

<div class="desk">
	<p class="back-link">
		<a href="/home">← Back to your paper</a>
	</p>

	{#if !settings}
		<dialog open class="popup error-popup" aria-label="Source settings">
			<p role="alert">{data.error}</p>
			<div class="popup-actions"><a class="cancel" href="/home">Close</a></div>
		</dialog>
	{:else}
		<dialog open class="popup" aria-label="Source settings">
			<SourceSettingsCard settings={settings} result={form} closeHref="/home" />
		</dialog>
	{/if}
</div>

<style>
	.desk {
		min-height: 100dvh;
		display: grid;
		place-content: start center;
		gap: 10px;
		padding: 28px 16px 40px;
		box-sizing: border-box;
		background:
			radial-gradient(120% 90% at 50% 0%, #efeadd 0%, #e5dfd0 60%, #d8d0bc 100%);
		font: 13px/1.5 system-ui, -apple-system, 'Segoe UI', sans-serif;
	}
	.back-link { margin: 0; }
	.back-link a {
		font-size: 12px;
		font-weight: 600;
		text-decoration: underline;
		text-underline-offset: 3px;
		color: #55503f;
	}
	/* The card (a form) is the content; the dialog is only the popup shell.
	 * `open` without showModal() keeps it a plain element, so without
	 * JavaScript the same card sits on the desk and posts the form. */
	.popup {
		margin: 0;
		padding: 0;
		width: min(520px, 100%);
		background: transparent;
		border: 0;
		box-shadow:
			0 1px 2px rgba(46, 38, 21, 0.12),
			0 12px 32px rgba(46, 38, 21, 0.22),
			0 28px 64px rgba(46, 38, 21, 0.18);
		border-radius: 8px;
		overflow: hidden;
	}
	.error-popup {
		padding: 18px;
		background: #fffdf7;
		border: 1px solid #c8c0ae;
		color: #302c25;
	}
	.error-popup p { margin: 0; }
	.popup-actions { display: flex; justify-content: flex-end; margin-top: 14px; }
	.cancel { font-size: 12px; color: #665f52; text-decoration: none; }
	.cancel:hover { text-decoration: underline; }
	@media (max-width: 420px) {
		.desk { padding: 14px 8px 24px; gap: 8px; }
		.popup { width: 100%; }
	}
</style>
