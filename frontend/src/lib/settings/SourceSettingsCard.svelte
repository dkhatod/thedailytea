<script lang="ts">
	import { enhance } from '$app/forms';
	import { onMount, tick } from 'svelte';
	import PropertyIcon from './PropertyIcon.svelte';
	import {
		clearName, configWithDefaults, fieldName, formFields, secretName,
		valueOf, withValue, type Config, type FormField, type SourceSettings
	} from './schemaForm';
	import { errorText, settingsValidator, type FieldError } from './validate';

	let {
		settings,
		result = null,
		action = '?/save',
		closeHref
	}: {
		settings: SourceSettings;
		result?: { message?: string; errors?: FieldError[]; saved?: boolean } | null;
		action?: string;
		closeHref?: string;
	} = $props();

	// Stable across SSR and hydration: derived from the source, not the render.
	const uid = $derived(settings.id);
	const pretty = (value: Config) => JSON.stringify(value, null, 2);
	const fields = $derived(formFields(settings.config_schema));
	const identity = $derived(fields.filter((field) => field.readOnly));
	const editable = $derived(fields.filter((field) => !field.readOnly));
	const labels = $derived(Object.fromEntries(fields.map((field) => [field.name, field.label])));
	const validate = $derived(settingsValidator(settings.config_schema, settings.config));
	const originalJson = $derived(pretty(configWithDefaults(fields, settings.config)));
	// Override derived state while editing; refreshed settings reset both views after a save.
	let config = $derived<Config>({ ...settings.config });
	let jsonText = $derived(originalJson);
	let jsonInvalid = $state(false);
	let secretInputs = $state<Record<string, string>>({});
	let clearFlags = $state<Record<string, boolean>>({});
	let replacing = $state<Record<string, boolean>>({});
	let saving = $state(false);
	let jsonMode = $state(false);
	let hydrated = $state(false);
	onMount(() => { hydrated = true; });

	const liveErrors = $derived(jsonInvalid ? [] : validate(config));
	const canSave = $derived(!jsonInvalid && liveErrors.length === 0);
	const HEALTH: Record<string, { label: string; color: string }> = {
		ok: { label: 'Healthy', color: '#54713f' },
		degraded: { label: 'Degraded: recent fetches failed', color: '#9a670e' },
		failed: { label: 'Failed: fetching keeps failing', color: '#a03228' },
		unknown: { label: 'Not fetched yet', color: '#6c6558' }
	};
	const health = $derived(HEALTH[settings.health] ?? HEALTH.unknown);
	const display = (field: FormField) => {
		const value = valueOf(field, config);
		return value === undefined || value === null ? '' : typeof value === 'object' ? JSON.stringify(value) : String(value);
	};

	function replaceSecret(field: FormField) {
		replacing = { ...replacing, [field.name]: true };
		void tick().then(() => document.getElementById(`${uid}-field-${field.name}`)?.focus());
	}

	function setField(field: FormField, raw: string | boolean) {
		config = withValue(config, field, raw);
		jsonText = pretty(configWithDefaults(fields, config));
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
</script>

<form
	method="POST"
	{action}
	class="source-settings-card"
	aria-labelledby={`${uid}-name`}
	use:enhance={({ cancel }) => {
		if (!canSave) { cancel(); return; }
		saving = true;
		return async ({ result: response, update }) => {
			try {
				await update({ reset: false });
				if (response.type === 'success') {
					secretInputs = {}; clearFlags = {}; replacing = {};
				}
			} finally { saving = false; }
		};
	}}
>
	<header class="card-header">
		<span class="health" style:--health={health.color} role="img" aria-label={health.label} title={health.label}></span>
		<h1 id={`${uid}-name`}>{settings.name}</h1>
		<span class="plugin" title={settings.config_schema.title ? String(settings.config_schema.title) : settings.plugin_id}>{settings.plugin_id}</span>
		<div class="header-actions">
			{#if hydrated}
				<button type="button" class="json-toggle" aria-pressed={jsonMode} aria-controls={`${uid}-json`} aria-label={jsonMode ? 'Show as properties' : 'Edit as JSON'} title={jsonMode ? 'Show as properties' : 'Edit as JSON'} onclick={() => { jsonMode = !jsonMode; }}>&lt;/&gt;</button>
			{/if}
			{#if closeHref}<a class="close" href={closeHref} aria-label="Close source settings">×</a>{/if}
		</div>
	</header>

	{#if identity.length || settings.tags.length}
		<section class="identity-band" aria-label="Source identity">
			{#each identity as field (field.name)}
				<div class="property-row identity-row">
					<PropertyIcon kind={field.kind} readOnly />
					<span class="field-label">{field.label}<span class="sr-only"> · read-only</span></span>
					<span class="identity-value">{field.kind === 'secret' ? (settings.secrets[field.name]?.set ? 'Stored' : 'Not set') : display(field) || '—'}</span>
				</div>
			{/each}
			{#if settings.tags.length}
				<div class="property-row identity-row"><PropertyIcon kind="tags" /><span class="field-label">Tags</span><span class="tags">{#each settings.tags as tag (tag)}<span>{tag}</span>{/each}</span></div>
			{/if}
		</section>
	{/if}

	<div class="card-body">
		{#if result?.message}
			<div role="alert" class="form-message error"><p>{result.message}</p>{#each result.errors ?? [] as error (error.field + error.code)}<p>{errorText(error, labels)}</p>{/each}</div>
		{:else if result?.saved}
			<p role="status" class="form-message">Saved. Takes effect on the next generate.</p>
		{/if}

		<div class="property-list" hidden={hydrated && jsonMode}>
			{#each editable as field (field.name)}
				{@const id = `${uid}-field-${field.name}`}
				{@const fieldErrors = liveErrors.filter((error) => error.field === field.name)}
				{@const stored = settings.secrets[field.name]?.set ?? false}
				<div class="property-row">
					<PropertyIcon kind={field.kind} />
					{#if field.kind === 'json' || (field.kind === 'secret' && stored && !replacing[field.name] && hydrated)}<span class="field-label">{field.label}</span>{:else}<label class="field-label" for={id}>{field.label}</label>{/if}
					<div class="value-cell">
						{#if field.kind === 'checkbox'}
							<label class="check-value"><input {id} type="checkbox" name={fieldName(field.name)} aria-label={field.label} checked={valueOf(field, config) === true} aria-describedby={field.description || fieldErrors.length ? `${id}-help` : undefined} onchange={(event) => setField(field, event.currentTarget.checked)} /><span>{valueOf(field, config) === true ? 'On' : 'Off'}</span></label>
						{:else if field.kind === 'secret'}
							{#if stored && !replacing[field.name] && hydrated}
								<div class="secret-rest"><span class="secret-dots" aria-label="Stored secret">••••••</span><span class="default-note">set</span><button type="button" class="text-button" aria-label={`Replace ${field.label}`} onclick={() => replaceSecret(field)}>Replace</button></div>
							{:else}
								<input {id} class="secret-input" type="password" name={secretName(field.name)} aria-label={field.label} autocomplete="new-password" placeholder={stored ? 'Leave blank to keep it' : 'Not set'} required={field.required && !stored} bind:value={secretInputs[field.name]} />
							{/if}
							{#if stored && !field.required}<label class="remove-secret"><input type="checkbox" name={clearName(field.name)} bind:checked={clearFlags[field.name]} />Remove the stored value</label>{/if}
						{:else if field.kind === 'json'}
							{#if hydrated}<button class="json-value" type="button" aria-label={`Edit ${field.label} in JSON`} onclick={() => { jsonMode = true; }}><code>{display(field) || '—'}</code><span aria-hidden="true">&lt;/&gt;</span></button>{:else}<span class="default-note">Edit in the JSON below.</span>{/if}
						{:else}
							<div class="rest-field {field.kind !== 'select' ? 'with-pencil' : ''}">
								{#if field.kind === 'select'}
									<select {id} name={fieldName(field.name)} value={display(field)} aria-invalid={fieldErrors.length > 0} aria-describedby={field.description || fieldErrors.length ? `${id}-help` : undefined} onchange={(event) => setField(field, event.currentTarget.value)}>{#if !field.required}<option value="">Default</option>{/if}{#each field.options as option (option)}<option value={option}>{option}</option>{/each}</select>
								{:else}
									<input {id} type={field.kind === 'url' ? 'url' : field.kind === 'number' ? 'number' : 'text'} step={field.integer ? 1 : 'any'} name={fieldName(field.name)} value={display(field)} required={field.required} aria-invalid={fieldErrors.length > 0} aria-describedby={field.description || fieldErrors.length ? `${id}-help` : undefined} placeholder={field.default === undefined ? 'Click to set…' : `Default: ${field.default}`} oninput={(event) => setField(field, event.currentTarget.value)} />
									<svg class="pencil" aria-hidden="true" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4"><path d="m10 3 3 3M3 10l7.5-7.5a1.8 1.8 0 0 1 2.5 2.5L5.5 12.5l-3 1z" /></svg>
								{/if}
							</div>
							{#if !(field.name in config) && field.default !== undefined}<span class="default-note">Default</span>{/if}
						{/if}
						{#if field.description || fieldErrors.length}<div id={`${id}-help`} class="field-help">{#if field.description}<p>{field.description}</p>{/if}{#each fieldErrors as error (error.code)}<p class="error">{errorText(error, labels)}</p>{/each}</div>{/if}
					</div>
				</div>
			{/each}
		</div>

		<div id={`${uid}-json`} class="json-panel" hidden={hydrated && !jsonMode}>
			<div class="json-caption"><label for={`${uid}-editor`}>These settings as JSON</label><span>Defaults included</span></div>
			<p class="json-help">Secrets are never shown here. Source identity is read-only.</p>
			<textarea id={`${uid}-editor`} name="config_json" rows="10" spellcheck="false" aria-invalid={jsonInvalid || liveErrors.length > 0} aria-describedby={`${uid}-json-status`} value={jsonText} oninput={(event) => setJson(event.currentTarget.value)}></textarea>
			<input type="hidden" name="original_json" value={originalJson} />
			<div id={`${uid}-json-status`} class="json-status" aria-live="polite">{#if jsonInvalid}<p class="error">Not valid JSON. It must be one object.</p>{:else if liveErrors.length}{#each liveErrors as error (error.field + error.code)}<p class="error">{errorText(error, labels)}</p>{/each}{:else}<p>Valid.</p>{/if}</div>
		</div>
	</div>

	<footer class="card-footer"><span class="edit-hint">Click a value to edit <span title="Changes apply from the next generate. Existing editions stay unchanged.">· next generate</span></span><div class="footer-actions">{#if closeHref}<a class="cancel" href={closeHref}>Cancel</a>{/if}<button type="submit" class="save" disabled={saving || !canSave}>{saving ? 'Saving…' : 'Save settings'}</button></div></footer>
</form>

<style>
	.source-settings-card { --card-paper: var(--settings-paper, #fffdf7); --card-ink: var(--settings-ink, #302c25); --card-muted: #665f52; --card-line: #ded8c9; --card-edge: #c8c0ae; --card-accent: #665332; width:100%; min-width:0; overflow:hidden; color:var(--card-ink); background:var(--card-paper); border:1px solid var(--card-edge); border-radius:8px; font:13px/1.5 system-ui,-apple-system,'Segoe UI',sans-serif; }
	.source-settings-card :is(button,input,select,textarea,a):focus-visible { outline:2px solid var(--card-accent); outline-offset:2px; }
	.card-header { display:flex; align-items:center; gap:8px; padding:12px 14px; border-bottom:1px solid var(--card-line); }
	h1 { margin:0; min-width:0; overflow-wrap:anywhere; font:600 19px/1.2 'Source Serif 4',Georgia,serif; }
	.health { width:7px; height:7px; flex:none; border-radius:50%; background:var(--health); }
	.plugin { max-width:100px; overflow:hidden; text-overflow:ellipsis; font:10px ui-monospace,monospace; color:var(--card-muted); border:1px solid var(--card-line); border-radius:3px; padding:2px 5px; }
	.header-actions { display:flex; align-items:center; gap:9px; margin-left:auto; flex:none; }
	.json-toggle { border:1px solid var(--card-edge); padding:4px 7px; border-radius:4px; font:12px ui-monospace,monospace; cursor:pointer; }
	.json-toggle:hover { background:#eeeadd; } .json-toggle[aria-pressed='true'] { background:var(--card-accent); color:var(--card-paper); }
	.close { display:grid; place-items:center; width:25px; height:27px; font-size:22px; line-height:1; text-decoration:none; color:var(--card-muted); }
	.identity-band { padding:5px 8px; background:#eeeade; border-bottom:1px solid var(--card-line); }
	.property-row { display:grid; grid-template-columns:16px minmax(0,138px) minmax(0,1fr); gap:9px; align-items:center; padding:5px 6px; min-height:38px; }
	.identity-row { min-height:29px; }
	.field-label { min-width:0; color:var(--card-muted); font-size:12px; overflow-wrap:anywhere; }
	.identity-value { min-width:0; overflow-wrap:anywhere; font:10.5px/1.7 ui-monospace,monospace; }
	.tags { display:flex; gap:5px; flex-wrap:wrap; } .tags span { font-size:10px; padding:0 5px; border:1px solid var(--card-edge); border-radius:3px; overflow-wrap:anywhere; max-width:100%; }
	.card-body { max-height:60dvh; overflow-y:auto; }
	.property-list { padding:7px 8px; } .property-list .property-row:hover { background:#eeeadb55; border-radius:4px; }
	.value-cell { min-width:0; display:flex; flex-wrap:wrap; align-items:center; gap:3px 7px; }
	.rest-field { position:relative; min-width:0; flex:1; }
	.rest-field :is(input,select) { width:100%; min-width:0; min-height:29px; padding:4px 7px; border:1px solid transparent; border-bottom:1px dashed #afa48e; border-radius:4px 4px 2px 2px; background:transparent; font-size:12px; }
	.with-pencil input { padding-right:24px; } .rest-field input[type='number'] { appearance:textfield; } .rest-field input[type='number']::-webkit-inner-spin-button { appearance:none; }
	.rest-field :is(input,select):hover { background:#f3f0e5; border-color:var(--card-edge); }
	.rest-field :is(input,select):focus { background:#fffefa; border-color:var(--card-accent); border-style:solid; box-shadow:inset 0 1px 2px #42371d0a; }
	.pencil { position:absolute; right:7px; top:8px; width:12px; height:12px; color:#7d7056; pointer-events:none; }
	.rest-field:focus-within .pencil { opacity:0; }
	.default-note { font-size:10px; color:var(--card-muted); }
	.check-value { display:inline-flex; align-items:center; gap:7px; min-height:28px; cursor:pointer; font-size:12px; }
	input[type='checkbox'] { appearance:none; width:15px; height:15px; flex:none; border:1px solid #9e927c; border-radius:3px; background:#fcfaf1; display:inline-grid; place-content:center; cursor:pointer; }
	input[type='checkbox']::before { content:''; width:8px; height:5px; border-left:2px solid var(--card-paper); border-bottom:2px solid var(--card-paper); transform:translateY(-1px) rotate(-45deg); visibility:hidden; }
	input[type='checkbox']:checked { background:var(--card-accent); border-color:var(--card-accent); } input[type='checkbox']:checked::before { visibility:visible; } input[type='checkbox']:hover { outline:2px solid #b1a28055; outline-offset:1px; }
	.secret-rest { display:flex; align-items:center; flex-wrap:wrap; gap:9px; min-height:28px; }
	.secret-dots { color:var(--card-muted); letter-spacing:1px; font:12px ui-monospace,monospace; }
	.text-button { font-size:11px; text-decoration:underline; text-underline-offset:3px; color:var(--card-accent); cursor:pointer; }
	.secret-input { width:100%; min-height:29px; padding:4px 7px; border:1px solid var(--card-edge); border-radius:4px; background:#f5f2e8; font-size:12px; }
	.remove-secret { display:flex; gap:6px; align-items:center; width:100%; font-size:10px; color:var(--card-muted); cursor:pointer; }
	.remove-secret input { width:12px; height:12px; }
	.json-value { display:flex; align-items:center; gap:8px; width:100%; min-width:0; min-height:29px; padding:4px 7px; border-bottom:1px dashed #afa48e; text-align:left; cursor:pointer; font-size:11px; }
	.json-value code { min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; } .json-value span { margin-left:auto; }
	.json-value:hover { background:#f3f0e5; }
	.field-help { width:100%; color:var(--card-muted); font-size:10px; line-height:1.5; } .field-help p,.form-message p,.json-status p { margin:0; }
	.error { color:#9e3027; } .form-message { padding:10px 14px; font-size:11px; border-bottom:1px solid var(--card-line); }
	.json-panel { padding:12px 14px; }
	.json-caption { display:flex; justify-content:space-between; flex-wrap:wrap; gap:8px; font-size:11px; } .json-caption span { font-size:10px; color:var(--card-muted); }
	.json-help { font-size:10px; color:var(--card-muted); margin:4px 0 9px; }
	textarea { display:block; width:100%; min-height:200px; max-height:45dvh; padding:10px; border:1px solid var(--card-edge); border-radius:4px; background:#f5f3e9; resize:vertical; font:11px/1.7 ui-monospace,monospace; }
	[aria-invalid='true'] { border-color:#9e3027!important; } .json-status { margin-top:7px; font-size:11px; color:var(--card-muted); }
	.card-footer { display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:9px; padding:10px 14px; border-top:1px solid var(--card-line); background:#f9f7ee; }
	.edit-hint { color:var(--card-muted); font-size:10px; } .edit-hint span { white-space:nowrap; }
	.footer-actions { display:flex; align-items:center; gap:12px; margin-left:auto; }
	.cancel { color:var(--card-muted); font-size:12px; text-decoration:none; } .cancel:hover { text-decoration:underline; }
	.save { padding:6px 11px; min-height:32px; border:1px solid var(--card-accent); border-radius:4px; background:var(--card-accent); color:var(--card-paper); font-size:12px; cursor:pointer; } .save:hover { background:#514025; } .save:disabled { opacity:.55; cursor:not-allowed; }
	@media(max-width:420px) { .card-header { padding:11px 10px; } .plugin { display:none; } .property-row { grid-template-columns:14px minmax(0,108px) minmax(0,1fr); gap:6px; } .field-label { font-size:11px; } .identity-row { grid-template-columns:14px minmax(0,1fr); } .identity-value,.tags { grid-column:2; } .edit-hint span { display:none; } }
	@media(forced-colors:active) { input[type='checkbox'] { appearance:auto; } input[type='checkbox']::before { display:none; } }
</style>
