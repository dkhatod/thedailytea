<script lang="ts">
	import { enhance } from '$app/forms';
	import SourceManager from '../../lib/paper/SourceManager.svelte';
	import { readerPath } from '../../lib/paper/routes';
	import { pageLimitMessage } from '../../lib/paper/composeErrors';
	import type { PaperOverview } from '../../lib/paper/types';

	/** The reader-visible sources page; the route owns the head and the actions. */
	/** Every action on the sources route shares one `form`; this view only reads the
	 * add/generate ones, so it accepts the union structurally and narrows by field. */
	type ActionData = { action: string; message?: string; [key: string]: unknown } | null;

	let {
		data,
		form = null,
		onsettings,
		onsettingsdown,
		onsettinghover,
		onsettinghoverleave, actionPath = '/sources'
	}: {
		data: PaperOverview;
		form?: ActionData; actionPath?: string;
		/** Omit to leave the Settings links as plain navigation. */
		onsettings?: (event: MouseEvent) => void;
		/** Opens on press. A later click from the same pointer is ignored. */
		onsettingsdown?: (event: PointerEvent) => void;
		onsettinghover?: (event: PointerEvent) => void;
		onsettinghoverleave?: (event: PointerEvent) => void;
	} = $props();

	let leaving = $state(false);

	const working = $derived(data.job?.status === 'pending' || data.job?.status === 'running');
	const jobFailed = $derived(data.job?.status === 'failed' || data.job?.status === 'dead');
	const generateError = $derived(form?.action === 'generate' && 'message' in form ? form : null);
	const latestHref = $derived(
		data.paper && data.latest ? readerPath(data.paper.id, data.latest.number) : null
	);

	const timeFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'long', timeStyle: 'short' });
</script>

<main class="sources-desk font-serif">
	<div class="wrap">
		<header class="head">
			<div>
				<p class="eyebrow">{data.paper?.name ?? 'Your paper'}</p>
				<h1>Your sources</h1>
				<a class="recipe-link" href="/recipes">Recipe box <span aria-hidden="true">→</span></a>
			</div>

			{#if !data.error}
				<form method="POST" action={`${actionPath}?/generate`} class="generate">
					<button class="btn" disabled={working}>
						{working ? 'Composing your paper…' : 'Generate my paper'}
					</button>
					{#if working}
						<p role="status">Fetching your sources and composing. This page updates by itself.</p>
					{:else if jobFailed}
						<p role="alert" class="err">{pageLimitMessage(data.job?.error?.code) ?? 'Your paper could not be composed. Try again.'}</p>
					{:else if generateError}
						<p role="alert" class="err">{generateError.message}</p>
					{:else if data.pageLimitFailure}
						<p role="alert" class="err">{pageLimitMessage('edition_page_limit')}</p>
					{/if}
				</form>
			{/if}
		</header>

		{#if data.error}
			<p role="alert" class="banner">{data.error}</p>
		{:else}
			{#if data.paper}
				<p class="where" data-testid="where-things-live">
					Add or remove what you read here. To change when the paper arrives, its look or its
					sections, open <a href={`/papers/${encodeURIComponent(data.paper.id)}/settings`}>Paper settings</a>.
				</p>
			{/if}
			<SourceManager
				sources={data.sources}
				catalog={data.catalog}
				plugins={data.plugins}
				providers={data.providers}
				connections={data.connections}
				notice={data.notice}
				{form}
				actionPath={actionPath}
				showHeading={false}
				{onsettings}
				{onsettingsdown}
				{onsettinghover}
				{onsettinghoverleave}
			/>

			<section aria-labelledby="latest" class="latest">
				<h2 id="latest">Latest edition</h2>
				{#if data.latest}
					<p>
						{#if latestHref}
							<a class="link" href={latestHref}>No. {data.latest.number}</a>
						{:else}
							No. {data.latest.number}
						{/if}
						{#if data.latest.composed_at}
							· composed {timeFormat.format(new Date(data.latest.composed_at))}
						{/if}
						{#if data.latest.item_count !== undefined}
							· {data.latest.item_count} item{data.latest.item_count === 1 ? '' : 's'}
						{/if}
					</p>
					{#if latestHref}
						<a class="btn ghost" href={latestHref}>Read it</a>
					{/if}
				{:else if !working}
					<p class="quiet">No editions yet. Generate your paper.</p>
				{/if}
			</section>
		{/if}

		<form
			method="POST"
			action="/sources?/logout"
			class="logout"
			use:enhance={() => {
				leaving = true;
				return async ({ update }) => {
					await update();
					leaving = false;
				};
			}}
		>
			<button disabled={leaving} class="link">Log out</button>
		</form>
	</div>
</main>

<style>
	.where { margin: 0 0 1rem; font-size: 0.9rem; color: #5b5147; }
	.where a { color: inherit; text-decoration: underline; }
	.wrap {
		max-width: 62rem;
		margin: 0 auto;
		padding: 0 4px 24px;
		color: #2a1a10;
	}
	.head {
		display: flex;
		flex-wrap: wrap;
		align-items: flex-end;
		justify-content: space-between;
		gap: 16px 24px;
		padding-top: 6px;
	}
	.eyebrow {
		margin: 0 0 6px;
		font: 600 11px 'Inter', system-ui, sans-serif;
		letter-spacing: 0.16em;
		text-transform: uppercase;
		color: #6b5848;
	}
	h1 {
		margin: 0;
		font: 800 clamp(34px, 6vw, 48px) / 1.05 'TDT Playfair', Georgia, serif;
	}
	.recipe-link {
		display: inline-block;
		margin-top: 7px;
		color: #5c4a3d;
		font: 600 10px/1 'Inter', system-ui, sans-serif;
		letter-spacing: 0.12em;
		text-decoration: none;
		text-transform: uppercase;
		text-underline-offset: 4px;
	}
	.recipe-link:hover {
		color: #2c4a3b;
		text-decoration: underline;
		text-decoration-color: #2c4a3b;
	}
	.generate {
		display: flex;
		flex-direction: column;
		align-items: flex-end;
		gap: 8px;
		font-size: 14px;
		color: #5c4a3d;
	}
	.generate p {
		margin: 0;
	}
	.btn {
		display: inline-block;
		cursor: pointer;
		border: 0;
		border-radius: 6px;
		background: #3f2417;
		color: #f6f2ea;
		padding: 13px 18px;
		font: 600 11px/1 'Inter', system-ui, sans-serif;
		letter-spacing: 0.16em;
		text-transform: uppercase;
		text-decoration: none;
		transition: background-color 0.2s;
	}
	.btn:hover {
		background: #8e5f2e;
	}
	.btn:disabled {
		opacity: 0.55;
		cursor: default;
	}
	.btn.ghost {
		background: transparent;
		color: #3f2417;
		border: 1.5px solid #3f2417;
	}
	.btn.ghost:hover {
		background: #3f2417;
		color: #f6f2ea;
	}
	.err {
		color: #a4472d;
		font-weight: 700;
	}
	.banner {
		margin-top: 28px;
		padding: 12px 14px;
		border: 1px solid #a4472d;
		border-radius: 8px;
		color: #a4472d;
	}
	.latest {
		margin-top: 36px;
		padding-top: 14px;
		border-top: 1px solid #d9cdb9;
	}
	.latest h2 {
		margin: 0 0 8px;
		font: 700 24px/1.1 'TDT Playfair', Georgia, serif;
	}
	.latest p {
		margin: 0 0 12px;
		color: #5c4a3d;
	}
	.quiet {
		font-style: italic;
	}
	.link {
		cursor: pointer;
		border: 0;
		background: none;
		padding: 0;
		font: 600 14px 'Source Serif 4', Georgia, serif;
		color: #3f2417;
		text-decoration: underline;
		text-decoration-color: #8e5f2e;
		text-underline-offset: 4px;
	}
	.logout {
		margin-top: 40px;
		padding-top: 14px;
		border-top: 1px solid #d9cdb9;
		text-align: center;
	}
</style>
