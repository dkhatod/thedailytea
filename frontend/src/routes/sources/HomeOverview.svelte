<script lang="ts">
	import { enhance } from '$app/forms';
	import { buttonClass, inputClass } from '#lib';
	import { readerPath, settingsPath, sourceSettingsPath } from '../../lib/paper/routes';
	import { sourceErrorText, type PaperOverview } from '../../lib/paper/types';

	/**
	 * The paper overview: the content of the sources page. The route owns the head,
	 * the popup and the actions; this owns only what the reader sees.
	 */
	/** Every action on the sources route shares one `form`; this view only reads the
	 * add/generate ones, so it accepts the union structurally and narrows by field. */
	type ActionData = {
		action: string;
		message?: string;
		handle?: string;
		added?: string;
		created?: boolean;
	} | null;

	let {
		data,
		form = null,
		onsettings,
		onsettingsdown,
		onsettinghover,
		onsettinghoverleave
	}: {
		data: PaperOverview;
		form?: ActionData;
		/** Omit to leave the Settings links as plain navigation. */
		onsettings?: (event: MouseEvent) => void;
		/** Opens on press. A later click from the same pointer is ignored. */
		onsettingsdown?: (event: PointerEvent) => void;
		onsettinghover?: (event: PointerEvent) => void;
		onsettinghoverleave?: (event: PointerEvent) => void;
	} = $props();

	let adding = $state(false);
	// The draft is component state, not a re-applied value attribute: closing the
	// settings popup navigates, which re-runs the load and re-renders this page.
	// A user's unsaved text has to survive that, so the input owns its value.
	let handleDraft = $state('');
	let leaving = $state(false);

	const working = $derived(data.job?.status === 'pending' || data.job?.status === 'running');
	const jobFailed = $derived(data.job?.status === 'failed' || data.job?.status === 'dead');
	const addError = $derived(form?.action === 'addSubstack' && 'message' in form ? form : null);
	// A rejected handle comes back from the server; restore it to the field once.
	$effect(() => { if (addError?.handle) handleDraft = addError.handle; });
	const added = $derived(form?.action === 'addSubstack' && 'added' in form ? form : null);
	const generateError = $derived(form?.action === 'generate' && 'message' in form ? form : null);
	const latestHref = $derived(
		data.paper && data.latest ? readerPath(data.paper.id, data.latest.number) : null
	);

	const timeFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'long', timeStyle: 'short' });
</script>

<main class="mx-auto max-w-3xl px-4 py-10 font-serif text-neutral-900">
	<header class="border-b-4 border-double border-neutral-800 pb-4 text-center">
		<p class="text-xs tracking-[0.3em] text-neutral-500 uppercase">The Daily Tea</p>
		<h1 class="mt-1 text-4xl font-bold tracking-tight">{data.paper?.name ?? 'Your paper'}</h1>
	</header>

	<nav aria-label="Main navigation" class="mt-3 flex gap-4 text-sm">
		<a href="/home" class="underline">Home</a>
		<a href="/sources" aria-current="page" class="font-semibold underline">Sources</a>
	</nav>

	{#if data.paper}
		<p class="mt-3 text-right text-sm">
			<a href={settingsPath(data.paper.id)} class="underline">Schedule and settings</a>
		</p>
	{/if}

	{#if data.error}
		<p role="alert" class="mt-8 rounded border-2 border-red-600 bg-red-50 p-3 text-red-800">
			{data.error}
		</p>
	{:else}
		<section aria-labelledby="controls" class="mt-6 grid gap-6 sm:grid-cols-2">
			<h2 id="controls" class="sr-only">Paper controls</h2>

			<form
				method="POST"
				action="/sources?/addSubstack"
				class="flex flex-col gap-2"
				use:enhance={() => {
					adding = true;
					return async ({ update }) => {
						await update();
						adding = false;
					};
				}}
			>
				<label class="flex flex-col gap-1.5 text-sm font-semibold">
					Add a Substack
					<input
						name="handle"
						required
						maxlength="512"
						placeholder="astralcodexten or https://name.substack.com"
						autocapitalize="none"
						aria-invalid={addError !== null}
						bind:value={handleDraft}
						class={inputClass}
					/>
				</label>
				<button disabled={adding} class={buttonClass}>Follow</button>
				{#if addError}
					<p role="alert" class="text-sm text-red-700">{addError.message}</p>
				{:else if added}
					<p role="status" class="text-sm text-neutral-700">
						{added.created ? 'Following' : 'Already following'}
						<strong>{added.added}</strong>. Their posts appear in your next edition.
					</p>
				{/if}
			</form>

			<form method="POST" action="/sources?/generate" class="flex flex-col justify-end gap-2">
				<p class="text-sm font-semibold">Generate now</p>
				<button disabled={working} class={buttonClass}>
					{working ? 'Composing your paper…' : 'Generate my paper'}
				</button>
				{#if working}
					<p role="status" class="text-sm text-neutral-700">
						Fetching your sources and composing. This page updates by itself.
					</p>
				{:else if jobFailed}
					<p role="alert" class="text-sm text-red-700">
						Your paper could not be composed. Try again.
					</p>
				{:else if generateError}
					<p role="alert" class="text-sm text-red-700">{generateError.message}</p>
				{/if}
			</form>
		</section>

		<section aria-labelledby="sources" class="mt-8">
			<h2 id="sources" class="border-b border-neutral-400 pb-1 text-xl font-bold">Sources</h2>
			{#if data.sources.length}
				<ul class="mt-2 flex flex-col gap-1 text-sm">
					{#each data.sources as source (source.id)}
						<li>
							<span class="font-semibold">{source.alias}</span>
							<span class="text-neutral-500">{source.feed_url}</span>
							{#if source.last_run_status === 'failed'}
								<span class="text-red-700">— {sourceErrorText(source.last_run_error)}</span>
							{:else if !source.last_run_status}
								<span class="text-neutral-500">— not fetched yet</span>
							{/if}
						<!-- The settings-only prefetch owns this link; do not preload the whole sources route. -->
						<a
							class="ml-1 inline-grid size-5 place-items-center text-neutral-500 hover:text-neutral-900"
							href={sourceSettingsPath(source.id)}
							data-sveltekit-preload-data="off"
							onclick={onsettings}
							onpointerdown={onsettingsdown}
							onpointerenter={onsettinghover}
							onpointerleave={onsettinghoverleave}
							aria-label={`Settings for ${source.alias}`}
							title="Settings"
						>
							<svg viewBox="0 0 24 24" class="size-4" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
								<path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z" />
								<circle cx="12" cy="12" r="3" />
							</svg>
						</a>
						</li>
					{/each}
				</ul>
			{:else}
				<p class="mt-2 text-sm text-neutral-600">No sources yet. Add a Substack above.</p>
			{/if}
		</section>

		<section aria-labelledby="latest" class="mt-8">
			<h2 id="latest" class="border-b border-neutral-400 pb-1 text-xl font-bold">
				Latest edition
			</h2>
			{#if data.latest}
				<p class="mt-2 text-sm">
					{#if latestHref}
						<a class="font-semibold underline" href={latestHref}>No. {data.latest.number}</a>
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
					<a class="mt-1 inline-block text-sm font-semibold underline" href={latestHref}>
						Read it
					</a>
				{/if}

			{:else if !working}
				<p class="mt-2 text-sm text-neutral-600">No editions yet. Generate your paper.</p>
			{/if}
		</section>
	{/if}

	<form
		method="POST"
		action="/sources?/logout"
		class="mt-12 border-t border-neutral-300 pt-4 text-center"
		use:enhance={() => {
			leaving = true;
			return async ({ update }) => {
				await update();
				leaving = false;
			};
		}}
	>
		<button disabled={leaving} class="text-sm font-semibold underline">Log out</button>
	</form>
</main>
