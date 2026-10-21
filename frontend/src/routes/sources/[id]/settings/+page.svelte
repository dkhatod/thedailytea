<script lang="ts">
	import { enhance } from '$app/forms';
	import { buttonClass, inputClass } from '#lib';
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
	let saving = $state(false);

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
		<header class="mt-4 border-b-4 border-double border-neutral-800 pb-4">
			<p class="text-xs tracking-[0.3em] text-neutral-500 uppercase">Source settings</p>
			<h1 class="mt-1 text-3xl font-bold tracking-tight">{settings.name}</h1>
			<p class="mt-1 text-sm text-neutral-600">
				{settings.config_schema.title ?? settings.plugin_id}. Changes apply from the next generate;
				editions already made stay as they are.
			</p>
		</header>

		<form
			method="POST"
			action="?/save"
			class="mt-6 flex flex-col gap-6"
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

			<fieldset class="flex flex-col gap-4">
				<legend class="border-b border-neutral-400 pb-1 text-xl font-bold">Settings</legend>
				{#each fields as field (field.name)}
					{@const id = `field-${field.name}`}
					{@const fieldErrors = errorsFor(field.name)}
					<div class="flex flex-col gap-1.5 text-sm">
						{#if field.kind === 'checkbox'}
							<label class="flex items-center gap-2 font-semibold">
								<input
									{id}
									type="checkbox"
									name={fieldName(field.name)}
									checked={valueOf(field, config) === true}
									disabled={field.readOnly}
									onchange={(e) => setField(field, e.currentTarget.checked)}
								/>
								{field.label}
							</label>
						{:else}
							<label for={id} class="font-semibold">
								{field.label}
								{#if field.readOnly}<span class="font-normal text-neutral-500">(cannot be changed)</span
									>{/if}
							</label>
							{#if field.kind === 'secret'}
								{@const stored = settings.secrets[field.name]?.set ?? false}
								<input
									{id}
									type="password"
									name={secretName(field.name)}
									autocomplete="new-password"
									placeholder={stored ? 'Stored. Leave blank to keep it.' : 'Not set'}
									required={field.required && !stored}
									bind:value={secretInputs[field.name]}
									class={inputClass}
								/>
								{#if stored && !field.required}
									<label class="flex items-center gap-2 text-neutral-700">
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
									disabled={field.readOnly}
									onchange={(e) => setField(field, e.currentTarget.value)}
									class={inputClass}
								>
									{#if !field.required}<option value="">Default</option>{/if}
									{#each field.options as option (option)}
										<option value={option}>{option}</option>
									{/each}
								</select>
							{:else if field.kind === 'json'}
								<p class="text-neutral-600">Edit this setting in the JSON view below.</p>
							{:else}
								<input
									{id}
									type={field.kind === 'url' ? 'url' : field.kind === 'number' ? 'number' : 'text'}
									step={field.integer ? 1 : 'any'}
									name={fieldName(field.name)}
									value={display(field)}
									readonly={field.readOnly}
									required={field.required}
									aria-invalid={fieldErrors.length > 0}
									oninput={(e) => setField(field, e.currentTarget.value)}
									class="{inputClass} read-only:bg-neutral-100 read-only:text-neutral-600"
								/>
							{/if}
						{/if}
						{#if field.description}
							<p class="text-neutral-600">{field.description}</p>
						{/if}
						{#each fieldErrors as e (e.code)}
							<p class="text-red-700">{errorText(e, labels)}</p>
						{/each}
					</div>
				{/each}
			</fieldset>

			<fieldset class="flex flex-col gap-2">
				<legend class="border-b border-neutral-400 pb-1 text-xl font-bold">JSON</legend>
				<label for="config-json" class="text-sm text-neutral-600">
					The same settings as JSON. Edits here update the form, and the other way round. Secrets
					are never shown here.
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
					class="{inputClass} font-mono text-sm"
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
			</fieldset>

			<button disabled={saving || !canSave} class={buttonClass}>
				{saving ? 'Saving…' : 'Save settings'}
			</button>
		</form>
	{/if}
</main>
