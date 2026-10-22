<script lang="ts">
	import { enhance } from '$app/forms';
	import { onMount } from 'svelte';
	import { buttonClass } from '#lib';
	import PropertyIcon from '../../../../lib/settings/PropertyIcon.svelte';
	import {
		clearName,
		fieldName,
		formFields,
		secretName,
		valueOf,
		withValue,
		type Config,
		type FormField
	} from '../../../../lib/settings/schemaForm';
	import { errorText, settingsValidator } from '../../../../lib/settings/validate';
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();

	const pretty = (value: unknown) => JSON.stringify(value, null, 2);

	const settings = $derived(data.settings);
	const fields = $derived(settings ? formFields(settings.config_schema) : []);
	const labels = $derived(Object.fromEntries(fields.map((f) => [f.name, f.label])));
	const validate = $derived(
		settings ? settingsValidator(settings.config_schema, settings.config) : () => []
	);
	const originalJson = $derived(pretty(settings?.config ?? {}));

	// One config, two views. Both reset to the saved config whenever the page
	// data changes (first load, and after a save).
	let config = $derived<Config>({ ...(settings?.config ?? {}) });
	let jsonText = $derived(originalJson);
	let jsonInvalid = $state(false);
	// Typed secrets live only here and in the password inputs. Never echoed back.
	let secretInputs = $state<Record<string, string>>({});
	let clearFlags = $state<Record<string, boolean>>({});
	let replacing = $state<Record<string, boolean>>({});
	let saving = $state(false);

	// The `</>` toggle needs JavaScript. Until the page hydrates (or without
	// JavaScript at all) both views show, so the plain form post still works.
	// Both views always stay in the form: a hidden view's inputs still submit.
	let hydrated = $state(false);
	let jsonMode = $state(false);
	onMount(() => (hydrated = true));

	const liveErrors = $derived(jsonInvalid ? [] : validate(config));
	const errorsFor = (name: string) => liveErrors.filter((e) => e.field === name);
	const serverErrors = $derived((form && 'errors' in form ? form.errors : undefined) ?? []);
	const canSave = $derived(!jsonInvalid && liveErrors.length === 0);

	function setField(field: FormField, raw: string | boolean) {
		config = withValue(config, field, raw);
		jsonText = pretty(config);
		jsonInvalid = false;
	}

	function setJson(text: string) {
		jsonText = text;
		try {
			const parsed: unknown = JSON.parse(text);
			if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) throw new Error();
			config = parsed as Config;
			jsonInvalid = false;
		} catch {
			jsonInvalid = true;
		}
	}

	function display(field: FormField): string {
		const value = valueOf(field, config);
		return value === undefined || value === null ? '' : String(value);
	}

	// Fetch health (docs/plugins.md §6): a coloured dot plus words, never colour alone.
	const HEALTH: Record<string, { label: string; dot: string }> = {
		ok: { label: 'OK', dot: 'bg-green-600' },
		degraded: { label: 'Degraded: recent fetches failed', dot: 'bg-amber-500' },
		failed: { label: 'Failed: fetching keeps failing', dot: 'bg-red-600' },
		unknown: { label: 'Not fetched yet', dot: 'bg-neutral-400' }
	};
	const health = $derived(HEALTH[settings?.health ?? 'unknown'] ?? HEALTH.unknown);

	const controlClass =
		'w-full rounded border border-transparent bg-transparent px-1.5 py-1 text-sm ' +
		'hover:border-neutral-300 focus:border-neutral-900 focus:outline-2 focus:outline-offset-1 ' +
		'focus:outline-neutral-900 aria-invalid:border-red-600';
</script>

<svelte:head>
	<title>{settings ? `${settings.name} settings` : 'Source settings'} · The Daily Tea</title>
</svelte:head>

<main class="mx-auto max-w-3xl px-4 py-10 font-serif text-neutral-900">
	<p class="text-sm"><a class="font-semibold underline" href="/home">← Back to your paper</a></p>

	{#if !settings}
		<p role="alert" class="mt-8 rounded border-2 border-red-600 bg-red-50 p-3 text-red-800">
			{data.error}
		</p>
	{:else}
		<form
			method="POST"
			action="?/save"
			class="mt-6 flex flex-col gap-4"
			use:enhance={({ cancel }) => {
				if (!canSave) {
					cancel();
					return;
				}
				saving = true;
				return async ({ result, update }) => {
					// No reset: it would restore each control's HTML default, not the saved value.
					await update({ reset: false });
					if (result.type === 'success') {
						secretInputs = {};
						clearFlags = {};
						replacing = {};
					}
					saving = false;
				};
			}}
		>
			{#if form && 'message' in form}
				<div role="alert" class="rounded border-2 border-red-600 bg-red-50 p-3 text-sm text-red-800">
					<p>{form.message}</p>
					{#if serverErrors.length}
						<ul class="mt-1 list-disc pl-5">
							{#each serverErrors as e (e.field + e.code)}
								<li>{errorText(e, labels)}</li>
							{/each}
						</ul>
					{/if}
				</div>
			{:else if form && 'saved' in form}
				<p role="status" class="text-sm text-neutral-700">Saved. Takes effect on the next generate.</p>
			{/if}

			<section
				aria-labelledby="source-name"
				class="rounded-lg border border-neutral-300 bg-white shadow-sm"
			>
				<header class="flex items-start justify-between gap-3 border-b border-neutral-200 px-4 py-3">
					<div class="min-w-0">
						<p class="text-xs tracking-[0.2em] text-neutral-500 uppercase">
							{settings.config_schema.title ?? settings.plugin_id}
						</p>
						<h1 id="source-name" class="truncate text-2xl font-bold tracking-tight">
							{settings.name}
						</h1>
					</div>
					{#if hydrated}
						<button
							type="button"
							aria-pressed={jsonMode}
							aria-label={jsonMode ? 'Show as properties' : 'Edit as JSON'}
							title={jsonMode ? 'Show as properties' : 'Edit as JSON'}
							onclick={() => (jsonMode = !jsonMode)}
							class="shrink-0 rounded border border-neutral-300 p-1.5 text-neutral-700 hover:bg-neutral-100 aria-pressed:border-neutral-900 aria-pressed:bg-neutral-900 aria-pressed:text-white"
						>
							<svg
								aria-hidden="true"
								viewBox="0 0 16 16"
								class="size-4"
								fill="none"
								stroke="currentColor"
								stroke-width="2"
								stroke-linecap="round"
								stroke-linejoin="round"
							>
								<path d="m4.5 4.5-3.5 3.5 3.5 3.5M11.5 4.5l3.5 3.5-3.5 3.5M9.5 3l-3 10" />
							</svg>
						</button>
					{/if}
				</header>

				<section aria-labelledby="about-heading" class="border-b border-neutral-200 px-4 py-3">
					<h2 id="about-heading" class="text-sm font-semibold text-neutral-600">
						About this source
					</h2>
					<table class="mt-2 w-full table-fixed border-collapse text-sm">
						<tbody>
							<tr>
								<th scope="row" class="w-2/5 py-1 pr-3 text-left font-normal text-neutral-600">
									<span class="flex items-center gap-2"><PropertyIcon kind="plugin" />Plugin</span>
								</th>
								<td class="px-1.5 py-1 font-mono text-xs text-neutral-800">{settings.plugin_id}</td>
							</tr>
							<tr>
								<th scope="row" class="py-1 pr-3 text-left font-normal text-neutral-600">
									<span class="flex items-center gap-2"><PropertyIcon kind="tags" />Tags</span>
								</th>
								<td class="px-1.5 py-1">
									{#if settings.tags.length}
										<span class="flex flex-wrap gap-1">
											{#each settings.tags as tag (tag)}
												<span class="rounded bg-neutral-100 px-1.5 py-0.5 text-xs text-neutral-700">
													{tag}
												</span>
											{/each}
										</span>
									{:else}
										<span class="text-neutral-500">None</span>
									{/if}
								</td>
							</tr>
							<tr>
								<th scope="row" class="py-1 pr-3 text-left font-normal text-neutral-600">
									<span class="flex items-center gap-2"><PropertyIcon kind="health" />Health</span>
								</th>
								<td class="px-1.5 py-1">
									<span class="inline-flex items-center gap-1.5 text-neutral-800">
										<span aria-hidden="true" class="size-2 rounded-full {health.dot}"></span>
										{health.label}
									</span>
								</td>
							</tr>
						</tbody>
					</table>
				</section>

				<details open class="group px-4 py-3" hidden={hydrated && jsonMode}>
					<summary
						class="flex cursor-pointer list-none items-center gap-1 text-sm font-semibold text-neutral-600 [&::-webkit-details-marker]:hidden"
					>
						Properties
						<svg
							aria-hidden="true"
							viewBox="0 0 16 16"
							class="size-3.5 -rotate-90 transition-transform group-open:rotate-0"
							fill="none"
							stroke="currentColor"
							stroke-width="2"
							stroke-linecap="round"
							stroke-linejoin="round"
						>
							<path d="m4 6 4 4 4-4" />
						</svg>
					</summary>

					<table class="mt-2 w-full table-fixed border-collapse text-sm">
						<tbody>
							{#each fields as field (field.name)}
								{@const id = `field-${field.name}`}
								{@const fieldErrors = errorsFor(field.name)}
								{@const stored = settings.secrets[field.name]?.set ?? false}
								<tr class="align-top">
									<th scope="row" class="w-2/5 py-1.5 pr-3 text-left font-normal text-neutral-600">
										<span class="flex items-center gap-2 pt-1">
											<PropertyIcon kind={field.kind} readOnly={field.readOnly} />
											{#if field.kind === 'json' || (field.readOnly && field.kind !== 'checkbox')}
												<span class="min-w-0 break-words">{field.label}</span>
											{:else}
												<label for={id} class="min-w-0 break-words">
													{field.label}
												</label>
											{/if}
										</span>
									</th>
									<td class="min-w-0 py-1.5">
										{#if field.kind === 'checkbox'}
											<input
												{id}
												type="checkbox"
												name={fieldName(field.name)}
												checked={valueOf(field, config) === true}
												disabled={field.readOnly}
												onchange={(e) => setField(field, e.currentTarget.checked)}
												class="mt-1.5 ml-1.5 size-4"
											/>
										{:else if field.readOnly}
											<span class="block truncate px-1.5 py-1 text-neutral-700" title={display(field)}>
												{display(field) || '—'}
											</span>
										{:else if field.kind === 'secret'}
											{#if stored && !replacing[field.name] && hydrated}
												<span class="flex flex-wrap items-center gap-x-3 px-1.5 py-1">
													<span class="text-neutral-700">•••••• set</span>
													<button
														type="button"
														class="text-xs font-semibold underline"
														onclick={() => (replacing[field.name] = true)}
													>
														Replace
													</button>
												</span>
											{:else}
												<input
													{id}
													type="password"
													name={secretName(field.name)}
													autocomplete="new-password"
													placeholder={stored ? 'Stored. Leave blank to keep it.' : 'Not set'}
													required={field.required && !stored}
													bind:value={secretInputs[field.name]}
													class={controlClass}
												/>
											{/if}
											{#if stored && !field.required}
												<label class="flex items-center gap-2 px-1.5 text-xs text-neutral-600">
													<input
														type="checkbox"
														name={clearName(field.name)}
														bind:checked={clearFlags[field.name]}
													/>
													Remove the stored value
												</label>
											{/if}
										{:else if field.kind === 'select'}
											<select
												{id}
												name={fieldName(field.name)}
												value={display(field)}
												onchange={(e) => setField(field, e.currentTarget.value)}
												class={controlClass}
											>
												{#if !field.required}<option value="">Default</option>{/if}
												{#each field.options as option (option)}
													<option value={option}>{option}</option>
												{/each}
											</select>
										{:else if field.kind === 'json'}
											{#if hydrated}
												<button
													type="button"
													class="px-1.5 py-1 text-xs font-semibold underline"
													onclick={() => (jsonMode = true)}
												>
													Edit in JSON
												</button>
											{:else}
												<span class="block px-1.5 py-1 text-neutral-600">Edit in the JSON below.</span>
											{/if}
										{:else}
											<input
												{id}
												type={field.kind === 'url' ? 'url' : field.kind === 'number' ? 'number' : 'text'}
												step={field.integer ? 1 : 'any'}
												name={fieldName(field.name)}
												value={display(field)}
												required={field.required}
												aria-invalid={fieldErrors.length > 0}
												placeholder={field.default === undefined ? '' : `Default: ${field.default}`}
												oninput={(e) => setField(field, e.currentTarget.value)}
												class={controlClass}
											/>
										{/if}
										{#if field.description}
											<p class="px-1.5 text-xs text-neutral-500">{field.description}</p>
										{/if}
										{#each fieldErrors as e (e.code)}
											<p class="px-1.5 text-xs text-red-700">{errorText(e, labels)}</p>
										{/each}
									</td>
								</tr>
							{/each}
						</tbody>
					</table>
				</details>

				<div class="flex flex-col gap-2 px-4 py-3" hidden={hydrated && !jsonMode}>
					<label for="config-json" class="text-sm text-neutral-600">
						These settings as JSON. Secrets are never shown here.
					</label>
					<textarea
						id="config-json"
						name="config_json"
						rows="10"
						spellcheck="false"
						aria-invalid={jsonInvalid || liveErrors.length > 0}
						aria-describedby="json-status"
						value={jsonText}
						oninput={(e) => setJson(e.currentTarget.value)}
						class="w-full rounded border border-neutral-300 bg-neutral-50 p-3 font-mono text-sm focus:border-neutral-900 focus:outline-2 focus:outline-offset-1 focus:outline-neutral-900 aria-invalid:border-red-600"
					></textarea>
					<input type="hidden" name="original_json" value={originalJson} />
					<div id="json-status" aria-live="polite" class="text-sm">
						{#if jsonInvalid}
							<p class="text-red-700">Not valid JSON. It must be one object, like {'{"name": "value"}'}.</p>
						{:else if liveErrors.length}
							<ul class="text-red-700">
								{#each liveErrors as e (e.field + e.code)}
									<li>{errorText(e, labels)}</li>
								{/each}
							</ul>
						{:else}
							<p class="text-neutral-600">Valid.</p>
						{/if}
					</div>
				</div>
			</section>

			<p class="text-sm text-neutral-600">
				Changes apply from the next generate; editions already made stay as they are.
			</p>
			<button disabled={saving || !canSave} class={buttonClass}>
				{saving ? 'Saving…' : 'Save settings'}
			</button>
		</form>
	{/if}
</main>
