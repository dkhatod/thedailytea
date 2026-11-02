<script lang="ts">
	import { applyAction, enhance } from '$app/forms';
	import ConfigFieldRow from './ConfigFieldRow.svelte';
	import SettingsPanels from './SettingsPanels.svelte';
	import { intrinsicSize } from './settingsMotion';
	import { onDestroy, onMount, tick, untrack } from 'svelte';
	import PropertyIcon from './PropertyIcon.svelte';
	import {
		clearName, configWithDefaults, fieldName, formFields, secretName,
		valueOf, withValue, type Config, type FormField, type SourceSettings
	} from './schemaForm';
	import { errorText, settingsValidator, type FieldError } from './validate';

	let {
		settings,
		knownTags = [],
		result = null,
		action = '?/save',
		closeHref,
		onclose,
		onsaved
	}: {
		settings: SourceSettings;
		/** Tags the paper already uses, offered while typing. */
		knownTags?: string[];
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

	/** The plugin in the reader's words, from the id the API stores. */
	const pluginName = $derived(settings.plugin_id.replace(/[-_]+/g, ' '));

	/** The config fields the specimen reads, by name, when the plugin has them. */
	const fieldNamed = (name: string) => fields.find((field) => field.name === name);
	const maxField = $derived(fieldNamed('max_items'));
	const fullTextField = $derived(fieldNamed('full_text'));
	const imagesField = $derived(fieldNamed('include_images'));

	/**
	 * What this source will print, in one sentence (TASK-DK0104).
	 *
	 * The card used to state the schema — "Max items: 20", "Full article text:
	 * On" — and leave the reader to imagine the paper. This reads the same draft
	 * back as a sentence, so a tick is a change you can see the point of.
	 */
	const specimen = $derived.by(() => {
		const max = maxField
			? valueOf(maxField, config) ?? maxField.default
			: undefined;
		const items =
			typeof max === 'number' && max > 0 ? `up to ${max} items` : 'every item in the feed';
		const full = fullTextField && valueOf(fullTextField, config) === true;
		const images = imagesField && valueOf(imagesField, config) === true;
		const tagged = tagList.length
			? `, filed under ${tagList.length === 1 ? tagList[0] : `${tagList.slice(0, -1).join(', ')} and ${tagList.at(-1)}`}`
			: ', in every section that takes everything';
		const shape = full && images
			? 'with full text and pictures'
			: full
				? 'with full text'
				: images
					? 'with pictures and a summary'
					: 'as headlines';
		return `Prints ${items} ${shape}${tagged}.`;
	});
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
	<input type="hidden" name="source_id" value={settings.id} />

	<header class="masthead">
		<div class="title-row">
			<h1 id={`${uid}-name`}>{settings.name}</h1>
			{#if closeHref}<a class="close" href={closeHref} onclick={onclose} aria-label="Close source settings">×</a>{/if}
		</div>
		<p class="kicker">
			<span class="health">
				<span class="dot" style:--health={health.color} aria-hidden="true"></span>
				{health.label}
			</span>
			<span aria-hidden="true">·</span>
			<span>{pluginName}</span>
		</p>
		<p class="specimen" data-testid="source-specimen">{specimen}</p>
		{#if hydrated}
			<div class="view-switch" role="group" aria-label="Configuration view">
				<button type="button" aria-pressed={!jsonMode} aria-controls={`${uid}-properties`} disabled={!canSave} onclick={() => { jsonMode = false; }}>Form</button>
				<button type="button" aria-pressed={jsonMode} aria-controls={`${uid}-json`} onclick={showJson}>{'{ } JSON'}</button>
			</div>
		{/if}
	</header>

	<div class="card-body">
		{#if feedback?.message}
			<div role="alert" class="form-message error"><p>{feedback.message}</p>{#each feedback.errors ?? [] as error (error.field + error.code)}<p>{errorText(error, labels)}</p>{/each}</div>
		{:else if feedback?.saved}
			<p role="status" class="form-message">Saved. Takes effect on the next generate.</p>
		{/if}

		<SettingsPanels json={jsonMode} {hydrated}>
		{#snippet formPanel()}
		<div id={`${uid}-properties`}>
			{#if identity.length}
				<section class="group" aria-label="Source identity">
					<h2 class="group-title">This source</h2>
					{#each identity as field (field.name)}
						<div class="property-row">
							<span class="field-label">{field.label}</span>
							<span class="identity-value">{field.kind === 'secret' ? (currentSettings.secrets[field.name]?.set ? 'Stored' : 'Not set') : display(field) || '—'}</span>
						</div>
					{/each}
					<div class="property-row">
						<label class="field-label" for={`${uid}-tags`}>Tags</label>
						<div class="value-cell">
							<input
								id={`${uid}-tags`}
								class="line-input"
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
							<input type="hidden" name="tags" value={JSON.stringify(tagsFrom(tagField))} />
							<p class="row-note">Commas between tags. Sections take every source that carries one.</p>
						</div>
					</div>
				</section>
			{/if}

			<section class="group" aria-label="How it arrives">
				<h2 class="group-title">How it arrives</h2>
				<div class="property-list">
				{#each editable as field (field.name)}
					{@const id = `${uid}-field-${field.name}`}
					{@const fieldErrors = liveErrors.filter((error) => error.field === field.name)}
					{@const stored = currentSettings.secrets[field.name]?.set ?? false}
					{#if field.kind === 'secret'}
					<div class="property-row">
						{#if stored && !replacing[field.name] && hydrated}<span class="field-label">{field.label}</span>{:else}<label class="field-label" for={id}>{field.label}</label>{/if}
						<div class="value-cell">
							{#if stored && !replacing[field.name] && hydrated}
								<div class="secret-rest"><span class="secret-dots" aria-label="Stored secret">••••••</span><button type="button" class="text-button" aria-label={`Replace ${field.label}`} onclick={() => replaceSecret(field)}>Replace</button></div>
							{:else}
								<input {id} class="line-input" type="password" name={secretName(field.name)} aria-label={field.label} autocomplete="new-password" placeholder={stored ? 'Leave blank to keep it' : 'Not set'} required={field.required && !stored} bind:value={secretInputs[field.name]} />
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
			</section>
		</div>
		{/snippet}
		{#snippet jsonPanel()}
		<div id={`${uid}-json`} class="json-panel">
			<div class="json-caption"><label for={`${uid}-editor`}>The whole source as JSON, secrets excluded</label></div>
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
	/*
	 * A leaf of the paper, not a card (ADR-0043 §Design; TASK-DK0104).
	 *
	 * The card used to be the SaaS kit: a 6px radius, a dark band at the top and
	 * the bottom, a monospace chip, and an icon column. This surface is the same
	 * paper the reader prints on: one ground, hairlines instead of fills, the
	 * body serif for what a reader reads, and small caps in the margin for what
	 * names it. The one memorable element is the specimen sentence.
	 */
	.source-settings-card {
		--card-paper: var(--pp-paper);
		--card-ink: var(--pp-ink);
		--card-muted: var(--pp-ink-3);
		--card-line: var(--pp-edge-2);
		--card-accent: var(--pp-coffee);
		width: 100%;
		min-width: 0;
		color: var(--card-ink);
		background: var(--card-paper);
		font: 15px/1.5 var(--font-body);
	}
	.source-settings-card :is(button, a):focus-visible,
	.source-settings-card :global(:is(input, select, textarea)):focus-visible {
		outline: 2px solid var(--card-accent);
		outline-offset: 2px;
	}

	/* --- the masthead of one source ------------------------------------- */
	.masthead {
		padding: 1.1rem 1.4rem 0.9rem;
		border-bottom: 3px double var(--card-ink);
	}
	.title-row {
		display: flex;
		align-items: flex-start;
		gap: 0.75rem;
	}
	h1 {
		margin: 0;
		min-width: 0;
		overflow-wrap: anywhere;
		font-family: var(--font-display);
		font-size: 1.5rem;
		font-weight: 700;
		line-height: 1.15;
		letter-spacing: -0.01em;
	}
	.close {
		margin-left: auto;
		border-radius: 50%;
		display: grid;
		place-items: center;
		width: 2rem;
		height: 2rem;
		flex: none;
		font-family: var(--font-body);
		font-size: 1.4rem;
		line-height: 1;
		text-decoration: none;
		color: var(--card-muted);
	}
	.close:hover { color: var(--card-ink); }
	.kicker {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.45rem;
		margin: 0.4rem 0 0;
		font-family: var(--font-ui);
		font-size: 0.62rem;
		letter-spacing: 0.16em;
		text-transform: uppercase;
		color: var(--card-muted);
	}
	.health { display: inline-flex; align-items: center; gap: 0.35rem; }
	.dot {
		width: 0.4rem;
		height: 0.4rem;
		border-radius: 50%;
		background: var(--health);
	}

	/* The hero: what these settings add up to, in one sentence. */
	.specimen {
		margin: 0.7rem 0 0;
		max-width: 46ch;
		font-size: 1rem;
		font-style: italic;
		line-height: 1.45;
		color: var(--card-ink);
		text-wrap: pretty;
	}

	.view-switch {
		display: flex;
		gap: 1rem;
		margin-top: 0.85rem;
		border-top: 1px solid var(--card-line);
		padding-top: 0.55rem;
	}
	.view-switch button {
		padding: 0.2rem 0;
		min-height: 26px;
		border: 0;
		border-bottom: 1px solid transparent;
		background: none;
		color: var(--card-muted);
		font-family: var(--font-ui);
		font-size: 0.66rem;
		letter-spacing: 0.14em;
		text-transform: uppercase;
		cursor: pointer;
	}
	.view-switch button[aria-pressed='true'] {
		color: var(--card-ink);
		border-bottom-color: var(--card-accent);
	}
	.view-switch button:disabled { opacity: 0.4; cursor: default; }

	/* --- groups and rows ------------------------------------------------- */
	.card-body { max-height: 62dvh; overflow-y: auto; }
	.group { padding: 0.5rem 1.4rem 0.9rem; }
	.group-title {
		margin: 0.75rem 0 0.35rem;
		font-family: var(--font-ui);
		font-size: 0.62rem;
		font-weight: 600;
		letter-spacing: 0.18em;
		text-transform: uppercase;
		color: var(--card-muted);
	}
	.property-list { display: block; }
	.property-row {
		display: grid;
		grid-template-columns: minmax(7rem, 9.5rem) minmax(0, 1fr);
		gap: 0.5rem 1rem;
		align-items: baseline;
		padding: 0.5rem 0;
		border-bottom: 1px solid var(--card-line);
	}
	.property-row:last-child { border-bottom: 0; }
	.field-label {
		min-width: 0;
		font-family: var(--font-ui);
		font-size: 0.62rem;
		letter-spacing: 0.14em;
		text-transform: uppercase;
		color: var(--card-muted);
		overflow-wrap: anywhere;
	}
	.identity-value {
		min-width: 0;
		overflow-wrap: anywhere;
		font-size: 0.92rem;
		line-height: 1.45;
		color: var(--card-ink);
	}
	.value-cell { min-width: 0; display: flex; flex-direction: column; gap: 0.3rem; }
	.row-note {
		margin: 0;
		font-family: var(--font-body);
		font-size: 0.78rem;
		font-style: italic;
		color: var(--card-muted);
	}
	.line-input {
		box-sizing: border-box;
		width: 100%;
		min-width: 0;
		min-height: 30px;
		padding: 0.15rem 0;
		border: 0;
		border-bottom: 1px solid var(--card-line);
		background: none;
		color: var(--card-ink);
		font: inherit;
		font-size: 0.95rem;
	}
	.line-input:hover { border-bottom-color: var(--card-muted); }
	.line-input:focus-visible { border-bottom-color: var(--card-accent); }
	.line-input::placeholder { color: var(--card-muted); opacity: 1; font-style: italic; }

	.secret-rest { display: flex; align-items: center; gap: 0.6rem; min-height: 30px; }
	.secret-dots { color: var(--card-muted); letter-spacing: 0.1em; }
	.text-button {
		font-family: var(--font-body);
		font-size: 0.85rem;
		font-style: italic;
		color: var(--card-accent);
		border: 0;
		background: none;
		padding: 0;
		text-decoration: underline;
		text-decoration-thickness: 1px;
		text-underline-offset: 3px;
		cursor: pointer;
	}
	.remove-secret {
		display: flex;
		align-items: center;
		gap: 0.45rem;
		font-family: var(--font-body);
		font-size: 0.8rem;
		color: var(--card-muted);
		cursor: pointer;
	}
	.remove-secret :global(:is(input, button)) { width: 13px; height: 13px; }
	.field-help {
		color: var(--card-muted);
		font-family: var(--font-body);
		font-size: 0.78rem;
		line-height: 1.45;
	}
	.field-help p, .form-message p, .json-status p { margin: 0; }
	.error { color: var(--pp-red); }
	.form-message {
		padding: 0.7rem 1.4rem;
		font-size: 0.85rem;
		border-bottom: 1px solid var(--card-line);
	}

	/* --- the code face, where a value really is code --------------------- */
	.json-panel { padding: 0.9rem 1.4rem 1.1rem; }
	.json-caption { font-family: var(--font-ui); font-size: 0.62rem; letter-spacing: 0.14em; text-transform: uppercase; color: var(--card-muted); }
	.json-bottom { display: flex; justify-content: space-between; align-items: center; gap: 0.5rem; margin-top: 0.5rem; }
	.json-actions { display: flex; align-items: center; gap: 0.5rem; }
	.source-settings-card :global(textarea) {
		display: block;
		width: 100%;
		min-height: 12rem;
		max-height: 42dvh;
		margin-top: 0.4rem;
		padding: 0.7rem;
		border: 1px solid var(--card-line);
		background: var(--pp-paper);
		color: var(--card-ink);
		resize: vertical;
		font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
		font-size: 0.78rem;
		line-height: 1.6;
	}
	.source-settings-card :global([aria-invalid='true']) { border-color: var(--pp-red) !important; }
	.json-status { font-family: var(--font-body); font-size: 0.8rem; color: var(--card-muted); }

	/* --- one save, and the edition it reaches ---------------------------- */
	.card-footer {
		display: flex;
		align-items: center;
		justify-content: space-between;
		flex-wrap: wrap;
		gap: 0.6rem;
		padding: 0.75rem 1.4rem;
		border-top: 1px solid var(--card-line);
		background: var(--card-paper);
	}
	.edit-hint {
		font-family: var(--font-body);
		font-size: 0.82rem;
		font-style: italic;
		color: var(--card-muted);
	}
	.footer-actions { display: flex; align-items: center; gap: 0.9rem; margin-left: auto; }
	.cancel {
		font-family: var(--font-body);
		font-size: 0.88rem;
		color: var(--card-muted);
		text-decoration: none;
	}
	.cancel:hover { color: var(--card-ink); text-decoration: underline; text-underline-offset: 3px; }
	.save {
		min-height: 34px;
		padding: 0.45rem 1.1rem;
		border: 1px solid var(--card-accent);
		background: var(--card-accent);
		color: var(--pp-paper);
		font-family: var(--font-ui);
		font-size: 0.68rem;
		font-weight: 600;
		letter-spacing: 0.16em;
		text-transform: uppercase;
		cursor: pointer;
	}
	.save:hover:not(:disabled) { background: var(--pp-deep); border-color: var(--pp-deep); }
	.save:disabled {
		background: none;
		border-color: var(--card-line);
		color: var(--card-muted);
		cursor: not-allowed;
	}

	@media (max-width: 460px) {
		.masthead, .group, .card-footer, .json-panel, .form-message { padding-inline: 1rem; }
		.property-row { grid-template-columns: minmax(0, 1fr); gap: 0.2rem; }
		h1 { font-size: 1.3rem; }
	}
	@media (prefers-reduced-motion: reduce) {
		.source-settings-card * { transition: none !important; }
	}
</style>
