<script lang="ts">
	import { enhance } from '$app/forms';
	import { buttonClass, inputClass, labelClass, linkClass } from '#lib';
	import { sourceSettingsPath } from './routes';
	import {
		asSourceResult,
		errorNote,
		feedHost,
		lastSuccessText,
		statusLabel,
		type ActionResultLike
	} from './sources';
	import type { Source, StarterSource } from './types';

	/**
	 * The paper's sources: add (from a starter name, a handle or a link), see
	 * each one's status, fetch it now, remove it. Used by home and by setup; the
	 * page that mounts it must have the `addSource`, `fetchNow` and
	 * `removeSource` actions (`lib/server/sourceActions.ts`).
	 */
	let {
		sources,
		catalog,
		form,
		actionPath = '',
		onsettings,
		onsettingsdown,
		onsettinghover,
		onsettinghoverleave
	}: {
		sources: Source[];
		catalog: StarterSource[];
		form?: ActionResultLike | null;
		/** The route that owns the actions: '' for the current page, '/sources' from another. */
		actionPath?: string;
		/** Omit to leave the Settings links as plain navigation. */
		onsettings?: (event: MouseEvent) => void;
		/** Opens on press. A later click from the same pointer is ignored. */
		onsettingsdown?: (event: PointerEvent) => void;
		onsettinghover?: (event: PointerEvent) => void;
		onsettinghoverleave?: (event: PointerEvent) => void;
	} = $props();

	let adding = $state(false);
	/** The source whose "Fetch now" is waiting for the worker. */
	let fetching = $state<string | null>(null);
	let removing = $state<string | null>(null);

	const result = $derived(asSourceResult(form));
	const addError = $derived(result?.action === 'addSource' && 'message' in result ? result : null);
	// The draft is component state, not a re-applied value attribute: opening or
	// closing the settings popup re-runs the load and re-renders this view, and
	// the reader's unsaved text has to survive that. It starts from a rejected
	// entry the server sent back, so a page without JavaScript keeps it too.
	// svelte-ignore state_referenced_locally
	let draft = $state(addError?.source ?? '');
	// Later rejections restore the field the same way.
	$effect(() => {
		if (addError?.source) draft = addError.source;
	});
	const added = $derived(result?.action === 'addSource' && 'added' in result ? result : null);
	const removed = $derived(result?.action === 'removeSource' && 'removed' in result ? result : null);
	/** A fetch-now or remove message, shown under its own row. */
	const rowMessage = $derived(
		(result?.action === 'fetchNow' || result?.action === 'removeSource') && 'id' in result
			? result
			: null
	);

	const timeFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'long', timeStyle: 'short' });
	const fetchFormat = (d: Date) => timeFormat.format(d);
</script>

<section aria-labelledby="sources" class="mt-8">
	<h2 id="sources" class="border-b border-(--pp-edge-2) pb-2 font-display text-2xl font-bold">Sources</h2>

	<form
		method="POST"
		action={`${actionPath}?/addSource`}
		class="mt-3 grid gap-x-3 gap-y-2 sm:grid-cols-[auto_12rem_auto_minmax(0,1fr)_auto] sm:items-center"
		use:enhance={() => {
			adding = true;
			return async ({ result, update }) => {
				// Clears the field after an add; an error keeps what was typed.
				await update();
				if (result.type === 'success') draft = '';
				adding = false;
			};
		}}
	>
		<label for="add-from" class={labelClass}>From</label>
		<select id="add-from" name="from" class={inputClass} value={addError?.from ?? 'substack'}>
			<option value="substack">Substack</option>
			<option value="feed">Website feed (RSS or Atom)</option>
		</select>
		<label for="add-source" class={labelClass}>Add</label>
		<input
			id="add-source"
			name="source"
			required
			maxlength="2048"
			list="starter-sources"
			autocomplete="off"
			autocapitalize="none"
			placeholder="Search sources, or paste a handle or link"
			aria-invalid={addError !== null}
			aria-describedby="add-help"
			bind:value={draft}
			class={inputClass}
		/>
		<datalist id="starter-sources">
			{#each catalog as entry (entry.alias)}
				<option value={entry.name}>{entry.genre}</option>
			{/each}
		</datalist>
		<button disabled={adding} class={buttonClass + ' sm:w-auto'}>
			{adding ? 'Adding…' : 'Add'}
		</button>
		<p id="add-help" class="text-sm sm:col-span-5 sm:col-start-1">
			{#if addError}
				<span role="alert" class="text-(--pp-red)">{addError.message}</span>
			{:else if added}
				<span role="status" class="text-(--pp-ink-2)">
					{added.created ? 'Following' : 'Already following'}
					<strong>{added.added}</strong>. It is fetched before your next edition, or use Fetch
					now.
				</span>
			{:else if removed}
				<span role="status" class="text-(--pp-ink-2)">
					Removed <strong>{removed.removed}</strong>. Its posts will not appear in your next
					edition.
				</span>
			{:else}
				<span class="text-(--pp-ink-3)">
					Pick a suggested source, or paste a Substack handle or a link to a feed.
				</span>
			{/if}
		</p>
	</form>

	{#if sources.length}
		<!-- `relative` keeps the screen-reader-only header text inside the scroll box. -->
		<div class="relative mt-4 overflow-x-auto">
			<table class="w-full min-w-[34rem] border-collapse text-left text-sm">
				<thead>
					<tr class="border-b border-(--pp-ink-3)">
						<th scope="col" class="py-2 pr-3 {labelClass}">Source</th>
						<th scope="col" class="py-2 pr-3 {labelClass}">Status</th>
						<th scope="col" class="py-2 pr-3 {labelClass} whitespace-nowrap">Last successful fetch</th>
						<th scope="col" class="py-2 font-semibold"><span class="sr-only">Actions</span></th>
					</tr>
				</thead>
				<tbody>
					{#each sources as source (source.id)}
						{@const note = errorNote(source)}
						{@const message = rowMessage?.id === source.id ? rowMessage : null}
						<tr class="border-b border-(--pp-edge) align-top">
							<th scope="row" class="py-2 pr-3 font-normal">
								<span class="font-semibold">{source.name}</span>
								<span class="block text-xs text-(--pp-ink-3)">{feedHost(source.feed_url)}</span>
							</th>
							<td class="py-2 pr-3">
								<span class="border border-(--pp-ink-3) px-1.5 py-0.5 font-ui whitespace-nowrap text-[10px] font-semibold tracking-[0.12em] uppercase">
									{statusLabel(source)}
								</span>
							</td>
							<td class="py-2 pr-3">
								{lastSuccessText(source.last_success_at, fetchFormat)}
							</td>
							<td class="py-2 text-right whitespace-nowrap">
								<form
									method="POST"
									action={`${actionPath}?/fetchNow`}
									class="inline"
									use:enhance={() => {
										fetching = source.id;
										return async ({ update }) => {
											await update({ reset: false });
											fetching = null;
										};
									}}
								>
									<input type="hidden" name="id" value={source.id} />
									<button disabled={fetching === source.id} class={linkClass}>
										{fetching === source.id ? 'Fetching…' : 'Fetch now'}
									</button>
								</form>
								<span aria-hidden="true"> · </span>
								<!-- The settings-only prefetch owns this link; do not preload the whole route. -->
								<a
									class={linkClass}
									href={sourceSettingsPath(source.id)}
									data-sveltekit-preload-data="off"
									onclick={onsettings}
									onpointerdown={onsettingsdown}
									onpointerenter={onsettinghover}
									onpointerleave={onsettinghoverleave}
									aria-label={`Settings for ${source.alias}`}
								>
									Settings
								</a>
								<span aria-hidden="true"> · </span>
								<details class="inline">
									<summary class={`${linkClass} inline cursor-pointer`}>Remove</summary>
									<form
										method="POST"
										action={`${actionPath}?/removeSource`}
										class="mt-2 w-72 max-w-full rounded-md border border-(--pp-edge-2) bg-(--pp-deep) p-3 text-left whitespace-normal"
										use:enhance={() => {
											removing = source.id;
											return async ({ update }) => {
												await update({ reset: false });
												removing = null;
											};
										}}
									>
										<input type="hidden" name="id" value={source.id} />
										<input type="hidden" name="name" value={source.name} />
										<p>
											Remove <strong>{source.name}</strong>? Its posts will not appear in your next
											edition. Editions you already have are not changed.
										</p>
										<button disabled={removing === source.id} class={`${linkClass} mt-2`}>
											Remove
										</button>
										<span class="text-xs text-(--pp-ink-3)"> or select Remove above to cancel.</span>
									</form>
								</details>
							</td>
						</tr>
						{#if note || (message && ('message' in message || !message.finished))}
							<tr class="border-b border-(--pp-edge)">
								<td colspan="4" class="pb-2 text-sm">
									{#if message && 'message' in message}
										<p role="alert" class="text-(--pp-red)">{message.message}</p>
									{:else if message && 'finished' in message && !message.finished}
										<p role="status" class="text-(--pp-ink-2)">
											Still fetching. This can take a minute; reload to see the result.
										</p>
									{/if}
									{#if note}
										<p class="text-(--pp-ink-2)">Last error: {note}</p>
									{/if}
								</td>
							</tr>
						{/if}
					{/each}
				</tbody>
			</table>
		</div>
	{:else}
		<p class="mt-3 text-sm text-(--pp-ink-3)">No sources yet. Add one above.</p>
	{/if}
</section>
