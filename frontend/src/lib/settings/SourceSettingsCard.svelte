<script lang="ts">
	import { applyAction, enhance } from '$app/forms';
	import ConfigFieldRow from './ConfigFieldRow.svelte';
	import SettingsPanels from './SettingsPanels.svelte';
	import SourceQualityBand from './SourceQualityBand.svelte';
	import { intrinsicSize } from './settingsMotion';
	import { onDestroy, onMount, tick, untrack } from 'svelte';
	import PropertyIcon from './PropertyIcon.svelte';
	import { fetchFormat, lastSuccessText } from '../paper/sources';
	import {
		clearName, configWithDefaults, fieldName, formFields, secretName,
		valueOf, withValue, type Config, type FormField, type SourceSettings
	} from './schemaForm';
	import { errorText, settingsValidator, type FieldError } from './validate';

	let {
		settings,
		knownTags = [],
		/** The host page's own row for this source: when its fetch last worked. */
		lastSuccessAt,
		result = null,
		action = '?/save',
		closeHref,
		onclose,
		onsaved
	}: {
		settings: SourceSettings;
		/** Tags the paper already uses, offered while typing. */
		knownTags?: string[];
		/**
		 * `SourceOut.last_success_at`, which the page that opened this card already
		 * holds. Null (never fetched, or the row is gone) reads as "Never".
		 * Required so no surface can open this card and leave the fact out.
		 */
		lastSuccessAt: string | null;
		result?: { message?: string; errors?: FieldError[]; saved?: boolean } | null;
		action?: string;
		closeHref?: string;
		onclose?: (event: MouseEvent) => void;
		onsaved?: (settings: SourceSettings) => void;
	} = $props();

	// Stable across SSR and hydration: derived from the source, not the render.
	let currentSettings = $derived(settings);
	let localResult = $state<typeof result>(null);
	const feedback = $derived(localResult ?? result);
	const uid = $derived(settings.id);
	const pretty = (value: Config) => JSON.stringify(value, null, 2);
	const fields = $derived(formFields(settings.config_schema));
	const identity = $derived(fields.filter((field) => field.readOnly));
	const editable = $derived(fields.filter((field) => !field.readOnly));
	const labels = $derived(Object.fromEntries(fields.map((field) => [field.name, field.label])));
	const validate = $derived(settingsValidator(settings.config_schema, currentSettings.config));
	// The baseline is the whole card document (config plus tags), so the
	// no-JavaScript merge path still sees "unchanged JSON" when only a form
	// field was typed.
	const originalJson = $derived(jsonDocument(settings.config, settings.channels ?? []));
	// Override derived state while editing; refreshed settings reset both views after a save.
	let config = $derived<Config>({ ...currentSettings.config });
	/** The card's own settings that are not part of the plugin config. */
	const TAGS_KEY = 'tags';
	const pluginHasTags = $derived(fields.some((field) => field.name === TAGS_KEY));

	/**
	 * One JSON document for the whole card: the plugin config plus the card's own
	 * settings (the tags). A setting the form can edit is representable here too,
	 * so the two views never disagree.
	 */
	function jsonDocument(value: Config, tags: string[]): string {
		const doc = configWithDefaults(fields, value);
		return pretty(pluginHasTags ? doc : { ...doc, [TAGS_KEY]: tags });
	}

	let jsonInvalid = $state(false);
	let jsonBaseline: Config = {};
	let tagBaseline = '';
	let secretInputs = $state<Record<string, string>>({});
	let clearFlags = $state<Record<string, boolean>>({});
	let replacing = $state<Record<string, boolean>>({});
	let saving = $state(false);
	let jsonMode = $state(false);
	let disposed = false;
	onDestroy(() => { disposed = true; });
	let hydrated = $state(false);

	/**
	 * The reader's tags for this source, saved with the card (TASK-DK0102).
	 * One plain field: a tag is a word, and a section prints the sources that
	 * carry it. Commas separate several.
	 */
	let tagField = $state(untrack(() => (settings.channels ?? []).join(', ')));

	/** The field as tags: trimmed, blank parts dropped, case repeats dropped. */
	function tagsFrom(field: string): string[] {
		const out: string[] = [];
		const seen = new Set<string>();
		for (const part of field.split(',')) {
			const tag = part.trim().replace(/\s+/g, ' ');
			if (!tag) continue;
			const key = tag.toLowerCase();
			if (seen.has(key)) continue;
			seen.add(key);
			out.push(tag);
		}
		return out;
	}

	/** The JSON view of the card: config plus tags, so both views agree. */
	let jsonText = $derived(jsonDocument(config, tagsFrom(tagField)));
	onMount(() => { hydrated = true; });

	const liveErrors = $derived(jsonInvalid ? [] : validate(config));
	// The tags field is part of this save, so typing one is an unsaved change.
	const tagList = $derived(tagsFrom(tagField));
	const tagsDiffer = $derived(
		tagList.join('\u0000') !== (currentSettings.channels ?? []).join('\u0000')
	);
	const dirty = $derived(jsonInvalid || JSON.stringify(config) !== JSON.stringify(currentSettings.config) || tagsDiffer || Object.values(secretInputs).some(Boolean) || Object.values(clearFlags).some(Boolean));
	const canSave = $derived(!jsonInvalid && liveErrors.length === 0);
	const HEALTH: Record<string, { label: string; color: string }> = {
		ok: { label: 'Healthy', color: '#54713f' },
		degraded: { label: 'Degraded: recent fetches failed', color: '#9a670e' },
		failed: { label: 'Failed: fetching keeps failing', color: '#a03228' },
		unknown: { label: 'Not fetched yet', color: 'var(--pp-ink-3)' }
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
		jsonText = jsonDocument(config, tagList);
		jsonInvalid = false;
	}

	function showJson() {
		if (jsonMode) return;
		jsonBaseline = { ...config };
		tagBaseline = tagField;
		jsonMode = true;
	}

	function undoJson() {
		config = { ...jsonBaseline };
		tagField = tagBaseline;
		jsonText = jsonDocument(config, tagList);
		jsonInvalid = false;
	}

	// The editor applies as you type (see setJson), so there is nothing left to
	// apply: one Save covers both views. Undo still reverts to the entry baseline.
	function resetField(field: FormField) {
		const next = { ...config };
		delete next[field.name];
		config = next;
		jsonText = jsonDocument(config, tagList);
		jsonInvalid = false;
	}

	function setJson(text: string) {
		jsonText = text;
		try {
			const parsed: unknown = JSON.parse(text);
			if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) throw new Error();
			const document = { ...(parsed as Config) };
			// The tags ride the same document, so editing them in JSON works too.
			if (!pluginHasTags) {
				const written = document[TAGS_KEY];
				if (written !== undefined) {
					if (!Array.isArray(written) || written.some((one) => typeof one !== 'string')) {
						throw new Error();
					}
					tagField = written.join(', ');
					delete document[TAGS_KEY];
				}
			}
			const next = document;
			// Displayed defaults are not new overrides. Keep omission until explicitly edited.
			for (const field of fields) {
				if (!(field.name in config) && field.default !== undefined && JSON.stringify(next[field.name]) === JSON.stringify(field.default)) delete next[field.name];
			}
			config = next;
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
	{@attach intrinsicSize}
	aria-labelledby={`${uid}-name`}
	use:enhance={({ cancel, formData }) => {
		if (!canSave) { cancel(); return; }
		// The enhanced form submits sparse overrides, not the defaults shown in JSON.
		formData.set('config_json', pretty(config));
		formData.set('original_json', '');
		saving = true;
		return async ({ result: response, update }) => {
			try {
				if (onclose) {
					// The settings action must not overwrite the home page's form state.
					if (response.type === 'success' || response.type === 'failure') {
						localResult = response.data as typeof result;
					} else await applyAction(response);
				} else await update({ reset: false });
				if (response.type === 'success') {
					const fresh = response.data?.settings as SourceSettings | undefined;
					if (fresh) { currentSettings = fresh; if (!disposed) onsaved?.(fresh); }
					jsonBaseline = { ...(fresh?.config ?? config) };
					secretInputs = {}; clearFlags = {}; replacing = {};
					if (fresh?.channels) tagField = fresh.channels.join(', ');
				}
			} finally { saving = false; }
		};
	}}
>
	<div class="card-content">
	<!-- The card carries its own id, so the host route's save action does not need
	     the id in the URL, and a no-JavaScript post keeps working. It lives inside
	     the content because settingsMotion measures the form's first element as the
	     animated content box. -->
	<input type="hidden" name="source_id" value={settings.id} />
	<header class="card-header">
		<span class="health" style:--health={health.color} role="img" aria-label={health.label} title={health.label}></span>
		<h1 id={`${uid}-name`}>{settings.name}</h1>
		<span class="plugin" title={settings.config_schema.title ? String(settings.config_schema.title) : settings.plugin_id}>{settings.plugin_id}</span>
		<div class="header-actions">
			{#if hydrated}
				<div class="view-switch" role="group" aria-label="Configuration view">
					<button type="button" aria-pressed={!jsonMode} aria-controls={`${uid}-properties`} disabled={!canSave} onclick={() => { jsonMode = false; }}>Form</button>
					<button type="button" aria-pressed={jsonMode} aria-controls={`${uid}-json`} onclick={showJson}>{'{ } JSON'}</button>
				</div>
			{/if}
			{#if closeHref}<a class="close" href={closeHref} onclick={onclose} aria-label="Close source settings">×</a>{/if}
		</div>
	</header>

	<SourceQualityBand quality={currentSettings.quality} />

	<!-- The band is never empty: every source states when it last fetched, and
	     one that has never fetched says so rather than showing a blank cell. -->
	<section class="identity-band" aria-label="Source identity">
		{#each identity as field (field.name)}
			<div class="property-row identity-row">
				<PropertyIcon kind={field.kind} readOnly />
				<span class="field-label">{field.label}<span> · read-only</span></span>
				<span class="identity-value">{field.kind === 'secret' ? (currentSettings.secrets[field.name]?.set ? 'Stored' : 'Not set') : display(field) || '—'}</span>
			</div>
		{/each}
		<div class="property-row identity-row">
			<PropertyIcon kind="health" />
			<span class="field-label">Last successful fetch</span>
			<span class="identity-value">{lastSuccessText(lastSuccessAt, fetchFormat)}</span>
		</div>
		<div class="property-row identity-row">
			<PropertyIcon kind="tags" />
			<label class="field-label" for={`${uid}-tags`}>Tags</label>
			<div class="tags-field">
				<input
					id={`${uid}-tags`}
					bind:value={tagField}
					placeholder="e.g. Tech, Local"
					maxlength="320"
					disabled={!hydrated}
					autocomplete="off"
					list={`${uid}-known-tags`}
				/>
				<datalist id={`${uid}-known-tags`}>
					{#each knownTags as tag (tag)}<option value={tag}></option>{/each}
				</datalist>
				<!-- Saved with the card's own save, so one click commits both. -->
				<input type="hidden" name="tags" value={JSON.stringify(tagsFrom(tagField))} />
			</div>
		</div>
	</section>

	<div class="card-body">
		{#if feedback?.message}
			<div role="alert" class="form-message error"><p>{feedback.message}</p>{#each feedback.errors ?? [] as error (error.field + error.code)}<p>{errorText(error, labels)}</p>{/each}</div>
		{:else if feedback?.saved}
			<p role="status" class="form-message">Saved. Takes effect on the next generate.</p>
		{/if}

		<SettingsPanels json={jsonMode} {hydrated}>
		{#snippet formPanel()}
		<div id={`${uid}-properties`} class="property-list">
			{#each editable as field (field.name)}
				{@const id = `${uid}-field-${field.name}`}
				{@const fieldErrors = liveErrors.filter((error) => error.field === field.name)}
				{@const stored = currentSettings.secrets[field.name]?.set ?? false}
				{#if field.kind === 'secret'}
				<div class="property-row">
					<PropertyIcon kind={field.kind} />
					{#if stored && !replacing[field.name] && hydrated}<span class="field-label">{field.label}</span>{:else}<label class="field-label" for={id}>{field.label}</label>{/if}
					<div class="value-cell">
						{#if stored && !replacing[field.name] && hydrated}
							<div class="secret-rest"><span class="secret-dots" aria-label="Stored secret">••••••</span><span class="default-note">set</span><button type="button" class="text-button" aria-label={`Replace ${field.label}`} onclick={() => replaceSecret(field)}>Replace</button></div>
						{:else}
							<input {id} class="secret-input" type="password" name={secretName(field.name)} aria-label={field.label} autocomplete="new-password" placeholder={stored ? 'Leave blank to keep it' : 'Not set'} required={field.required && !stored} bind:value={secretInputs[field.name]} />
						{/if}
						{#if stored && !field.required}<label class="remove-secret"><input type="checkbox" name={clearName(field.name)} checked={clearFlags[field.name] ?? false} onchange={(event) => (clearFlags[field.name] = event.currentTarget.checked)} />Remove the stored value</label>{/if}
						{#if field.description || fieldErrors.length}<div id={`${id}-help`} class="field-help">{#if field.description}<p>{field.description}</p>{/if}{#each fieldErrors as error (error.code)}<p class="error">{errorText(error, labels)}</p>{/each}</div>{/if}
					</div>
				</div>
				{:else}
					<ConfigFieldRow
					{field}
					{id}
					config={config}
					{hydrated}
					{labels}
					errors={fieldErrors}
					namePrefix="cfg."
					onset={(raw) => setField(field, raw)}
					onreset={() => resetField(field)}
					oneditjson={showJson}
				/>
				{/if}
			{/each}
		</div>

		{/snippet}
		{#snippet jsonPanel()}
		<div id={`${uid}-json`} class="json-panel">
			<div class="json-caption"><label for={`${uid}-editor`}>Configuration · secrets excluded</label></div>
			<textarea id={`${uid}-editor`} name="config_json" rows={10} spellcheck="false" aria-invalid={jsonInvalid || liveErrors.length > 0} aria-describedby={`${uid}-json-status`} value={jsonText} oninput={(event) => setJson(event.currentTarget.value)}></textarea>
			<input type="hidden" name="original_json" value={originalJson} />
			<div class="json-bottom">
			<div id={`${uid}-json-status`} class="json-status" aria-live="polite">{#if jsonInvalid}<p class="error">Not valid JSON. It must be one object.</p>{:else if liveErrors.length}{#each liveErrors as error (error.field + error.code)}<p class="error">{errorText(error, labels)}</p>{/each}{:else}<p>Valid configuration</p>{/if}</div>
			{#if hydrated}
				<div class="json-actions">
					<button type="button" class="text-button" onclick={undoJson}>Undo</button>
				</div>
			{/if}
			</div>
		</div>
		{/snippet}
		</SettingsPanels>
	</div>

	<footer class="card-footer">
		<span class="edit-hint" role="status" title="Changes apply from the next generate. Existing editions stay unchanged.">{dirty ? 'Unsaved changes' : 'No unsaved changes'}</span>
		<div class="footer-actions">
			{#if closeHref}<a class="cancel" href={closeHref} onclick={onclose}>Cancel</a>{/if}
			<button type="submit" class="save" disabled={saving || !canSave || (hydrated && !dirty)}>{saving ? 'Saving…' : 'Save changes'}</button>
		</div>
	</footer>
	</div>
</form>

<style>
	.source-settings-card { --card-paper: var(--settings-paper, var(--pp-paper)); --card-ink: var(--settings-ink, var(--pp-ink)); --card-muted: var(--pp-ink-3); --card-line: var(--pp-edge-2); --card-edge: var(--pp-edge-2); --card-accent: var(--pp-coffee); --control-font-size: 12px; width:100%; min-width:0; overflow:hidden; color:var(--card-ink); background:var(--card-paper); border:1px solid var(--card-edge); border-radius:6px; font:13px/1.55 var(--font-ui); }
	.source-settings-card :is(button,a):focus-visible, .source-settings-card :global(:is(input,select,textarea)):focus-visible { outline:2px solid var(--card-accent); outline-offset:2px; }
	.card-header { display:flex; align-items:center; gap:8px; padding:12px 14px; border-bottom:1px solid var(--card-line); }
	h1 { margin:0; min-width:0; overflow-wrap:anywhere; font:600 19px/1.25 var(--font-display); letter-spacing:-0.01em; }
	.health { width:7px; height:7px; flex:none; border-radius:50%; background:var(--health); }
	.plugin { max-width:100px; overflow:hidden; text-overflow:ellipsis; font:10px ui-monospace,monospace; color:var(--card-muted); border:1px solid var(--card-line); border-radius:3px; padding:2px 5px; }
	.header-actions { display:flex; align-items:center; gap:9px; margin-left:auto; flex:none; }
	.view-switch { display:flex; padding:2px; gap:1px; border:1px solid var(--card-line); border-radius:4px; }
	.view-switch button { padding:3px 6px; min-height:25px; background:transparent; border:0; border-radius:2px; color:var(--card-muted); font-size:11px; cursor:pointer; }
	.view-switch button[aria-pressed='true'] { background:var(--pp-deep); color:var(--card-ink); }
	.close { display:grid; place-items:center; width:27px; height:29px; font-size:22px; line-height:1; text-decoration:none; color:var(--card-muted); }
	.identity-band { padding:5px 8px; background:var(--pp-deep); border-bottom:1px solid var(--card-line); }
	.property-row { display:grid; grid-template-columns:16px 128px minmax(0,1fr); gap:9px; align-items:center; padding:5px 6px; min-height:38px; }
	.identity-row { min-height:29px; }
	.field-label { min-width:0; color:var(--card-muted); font-size:12px; overflow-wrap:anywhere; }
	.identity-value { min-width:0; overflow-wrap:anywhere; font:10.5px/1.7 ui-monospace,monospace; }
	.tags-field { display:flex; align-items:center; min-width:0; }
	.tags-field input { font-size:11.5px; padding:3px 6px; width:100%; max-width:260px; border:1px solid var(--card-edge); border-radius:3px; background:none; color:inherit; }
	.card-body { max-height:60dvh; overflow-y:auto; }
	.property-list { padding:7px 8px; } .property-list .property-row:hover { background:color-mix(in srgb, var(--pp-deep) 55%, transparent); border-radius:4px; }
	.value-cell { min-width:0; display:flex; flex-wrap:wrap; align-items:center; gap:3px 7px; }
	/* The secret input keeps its own look here; the schema controls live in ConfigFieldRow. */
	.secret-input { box-sizing:border-box; width:100%; min-width:0; min-height:29px; padding:4px 8px; border:1px solid var(--card-line); border-radius:4px; background:var(--pp-paper); color:var(--card-ink); font:inherit; font-size:var(--control-font-size); line-height:1.4; }
	.secret-input::placeholder { color:var(--card-muted); opacity:1; }
	.secret-input:focus-visible { outline:2px solid var(--card-accent); outline-offset:2px; }
	.default-note { font-size:10px; color:var(--card-muted); }
	.source-settings-card :global(input[type='checkbox']) { appearance:none; width:15px; height:15px; flex:none; border:1px solid var(--pp-ink-3); border-radius:3px; background:var(--pp-paper); display:inline-grid; place-content:center; cursor:pointer; }
	:global(input[type='checkbox'])::before { content:''; width:8px; height:5px; border-left:2px solid var(--card-paper); border-bottom:2px solid var(--card-paper); transform:translateY(-1px) rotate(-45deg); visibility:hidden; }
	:global(input[type='checkbox']):checked { background:var(--card-accent); border-color:var(--card-accent); } :global(input[type='checkbox']):checked::before { visibility:visible; } :global(input[type='checkbox']):hover { outline:2px solid color-mix(in srgb, var(--pp-tea) 35%, transparent); outline-offset:1px; }
	.secret-rest { display:flex; align-items:center; flex-wrap:wrap; gap:9px; min-height:28px; }
	.secret-dots { color:var(--card-muted); letter-spacing:1px; font:12px ui-monospace,monospace; }
	.text-button { font-size:11px; text-decoration:underline; text-underline-offset:3px; color:var(--card-accent); cursor:pointer; }
	.remove-secret { display:flex; gap:6px; align-items:center; width:100%; font-size:10px; color:var(--card-muted); cursor:pointer; }
	.remove-secret :global(:is(input,button)) { width:12px; height:12px; }
	.field-help { width:100%; color:var(--card-muted); font-size:10px; line-height:1.5; } .field-help p,.form-message p,.json-status p { margin:0; }
	.error { color:var(--pp-red); } .form-message { padding:10px 14px; font-size:11px; border-bottom:1px solid var(--card-line); }
	.json-panel { padding:11px 14px; }
	.json-bottom { display:flex; justify-content:space-between; align-items:center; gap:8px; margin-top:8px; }
	.json-actions { display:flex; align-items:center; gap:8px; }
	.json-caption { display:flex; justify-content:space-between; flex-wrap:wrap; gap:8px; font-size:11px; }
	.source-settings-card :global(textarea) { display:block; width:100%; min-height:200px; max-height:45dvh; padding:10px; border:1px solid var(--card-edge); border-radius:4px; background:var(--pp-paper); resize:vertical; font:11px/1.7 ui-monospace,monospace; }
	.source-settings-card :global([aria-invalid='true']) { border-color:var(--pp-red)!important; } .json-status { margin-top:7px; font-size:11px; color:var(--card-muted); }
	.card-footer { display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:9px; padding:10px 14px; border-top:1px solid var(--card-line); background:var(--pp-deep); }
	.edit-hint { color:var(--card-muted); font-size:10px; }
	.footer-actions { display:flex; align-items:center; gap:6px; margin-left:auto; }
	.cancel { color:var(--card-muted); font-size:12px; text-decoration:none; } .cancel:hover { text-decoration:underline; }
	.save { padding:6px 10px; min-height:30px; border:1px solid var(--card-accent); border-radius:4px; background:var(--pp-coffee); color:var(--pp-paper); font-size:12px; cursor:pointer; } .save:hover { background:var(--pp-tea); } .save:disabled { opacity:.55; cursor:not-allowed; }
	@media(max-width:420px) { .card-header { padding:11px 10px; } .plugin { display:none; } .property-row { grid-template-columns:14px minmax(0,108px) minmax(0,1fr); gap:6px; } .field-label { font-size:11px; } .identity-row { grid-template-columns:14px minmax(0,1fr); } .identity-value,.tags-field { grid-column:2; }  }
	@media(forced-colors:active) { :global(input[type='checkbox']) { appearance:auto; } :global(input[type='checkbox'])::before { display:none; } }
</style>
