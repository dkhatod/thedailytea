<script lang="ts">
	import PropertyIcon from './PropertyIcon.svelte';
	import { valueOf, type Config, type FormField } from './schemaForm';
	import { errorText, type FieldError } from './validate';

	/**
	 * One editable, non-secret settings row, generated from the plugin's config
	 * schema. Shared by the source settings card and the setup card, so the two
	 * surfaces cannot drift: checkbox, select, number, text and url controls,
	 * plus the JSON-view button for object and array properties.
	 *
	 * The parent owns the config document and the dirty state; this row reports
	 * input. Secrets and read-only identity rows stay in their hosts (their
	 * state feeds the host's dirty computation).
	 */
	let {
		field,
		id,
		config,
		hydrated = true,
		labels = {},
		errors = [],
		onset,
		onreset,
		oneditjson,
		/**
		 * The form-name prefix for the control. The settings card posts through
		 * its `cfg.`-prefixed update path; the setup card posts plain names.
		 */
		namePrefix = ''
	}: {
		field: FormField;
		id: string;
		config: Config;
		hydrated?: boolean;
		labels?: Record<string, string>;
		errors?: FieldError[];
		onset?: (raw: string | boolean) => void;
		onreset?: () => void;
		oneditjson?: () => void;
		namePrefix?: string;
	} = $props();

	/** What the control shows; the value's text form, or the empty string. */
	function displayOf(f: FormField, c: Config): string {
		const value = valueOf(f, c);
		return value === undefined || value === null
			? ''
			: typeof value === 'object'
				? JSON.stringify(value)
				: String(value);
	}
	const display = $derived(displayOf(field, config));
	const fieldErrors = $derived(errors.filter((error) => error.field === field.name));
	const helpId = $derived(`${id}-help`);
</script>

<div class="property-row">
	<PropertyIcon kind={field.kind} />
	{#if field.kind === 'json'}<span class="field-label">{field.label}</span>{:else}<label class="field-label" for={id}>{field.label}</label>{/if}
	<div class="value-cell">
		{#if field.kind === 'checkbox'}
			<label class="check-value"><input {id} type="checkbox" name={namePrefix + field.name} aria-label={field.label} checked={valueOf(field, config) === true} aria-describedby={field.description || fieldErrors.length ? helpId : undefined} onchange={(event) => onset?.(event.currentTarget.checked)} /><span>{valueOf(field, config) === true ? 'On' : 'Off'}</span></label>
		{:else if field.kind === 'json'}
			{#if hydrated}<button class="json-value" type="button" aria-label={`Edit ${field.label} in JSON`} onclick={() => oneditjson?.()}><code>{display || '—'}</code><span aria-hidden="true">&lt;/&gt;</span></button>{:else}<span class="default-note">Edit in the JSON below.</span>{/if}
		{:else}
			<div class="control-field" class:number-field={field.kind === 'number'} class:select-field={field.kind === 'select'}>
				{#if field.kind === 'select'}
					<select {id} name={namePrefix + field.name} value={display} aria-invalid={fieldErrors.length > 0} aria-describedby={field.description || fieldErrors.length ? helpId : undefined} onchange={(event) => onset?.(event.currentTarget.value)}>{#if !field.required}<option value="">Default</option>{/if}{#each field.options as option (option)}<option value={option}>{option}</option>{/each}</select>
				{:else}
					<input {id} type={field.kind === 'url' ? 'url' : field.kind === 'number' ? 'number' : 'text'} step={field.integer ? 1 : 'any'} name={namePrefix + field.name} value={display} required={field.required} aria-invalid={fieldErrors.length > 0} aria-describedby={field.description || fieldErrors.length ? helpId : undefined} placeholder={field.default === undefined ? 'Click to set…' : `Default: ${field.default}`} oninput={(event) => onset?.(event.currentTarget.value)} />
				{/if}
			</div>
		{/if}
		{#if field.default !== undefined}
			<span class="default-note">{field.name in config ? 'Custom' : 'Default'}</span>
			{#if hydrated && field.name in config}
				<button type="button" class="reset" aria-label={`Reset ${field.label}`} onclick={() => onreset?.()}>Reset</button>
			{/if}
		{/if}
		{#if field.description || fieldErrors.length}<div id={helpId} class="field-help">{#if field.description}<p>{field.description}</p>{/if}{#each fieldErrors as error (error.code)}<p class="error">{errorText(error, labels)}</p>{/each}</div>{/if}
	</div>
</div>

<style>
	.property-row { display:grid; grid-template-columns:16px 128px minmax(0,1fr); gap:9px; align-items:center; padding:5px 6px; min-height:38px; }
	.field-label { min-width:0; color:var(--card-muted); font-size:12px; overflow-wrap:anywhere; }
	.value-cell { min-width:0; display:flex; flex-wrap:wrap; align-items:center; gap:3px 7px; }
	.control-field { position:relative; min-width:0; flex:1; }
	.control-field :global(:is(input,select)) { box-sizing:border-box; width:100%; min-width:0; min-height:29px; padding:4px 8px; border:1px solid var(--card-line, var(--pp-edge-2)); border-radius:4px; background:var(--pp-paper); color:var(--card-ink); font:inherit; font-size:var(--control-font-size); line-height:1.4; }
	.control-field :global(:is(input,select))::placeholder { color:var(--card-muted); opacity:1; }
	.control-field :global(:is(input,select)):hover:not(:disabled) { border-color:var(--card-accent); }
	.control-field :global(:is(input,select)):focus-visible { outline:2px solid var(--card-accent); outline-offset:2px; }
	.control-field :global(:is(input,select))[aria-invalid='true'] { border-color:#a03228; }
	.control-field :global(:is(input,select)[aria-invalid='true']):focus-visible { outline-color:#a03228; }
	.number-field :global(input[type='number']) { appearance:textfield; }
	.number-field :global(input[type='number'])::-webkit-inner-spin-button { appearance:none; margin:0; }
	.number-field { flex:0 1 66px; } .select-field { flex:0 1 115px; }
	.reset { border:0; border-bottom:1px solid var(--card-edge); background:transparent; color:var(--card-accent); padding:0; font-size:10px; cursor:pointer; }
	.default-note { font-size:10px; color:var(--card-muted); }
	.check-value { display:inline-flex; align-items:center; gap:7px; min-height:28px; cursor:pointer; font-size:12px; }
	:global(input[type='checkbox']) { appearance:none; width:15px; height:15px; flex:none; border:1px solid var(--pp-ink-3); border-radius:3px; background:var(--pp-paper); display:inline-grid; place-content:center; cursor:pointer; }
	:global(input[type='checkbox'])::before { content:''; width:8px; height:5px; border-left:2px solid var(--card-paper); border-bottom:2px solid var(--card-paper); transform:translateY(-1px) rotate(-45deg); visibility:hidden; }
	:global(input[type='checkbox']):checked { background:var(--card-accent); border-color:var(--card-accent); } :global(input[type='checkbox']):checked::before { visibility:visible; }
	:global(input[type='checkbox']):hover { outline:2px solid color-mix(in srgb, var(--pp-tea) 35%, transparent); outline-offset:1px; }
	.json-value { display:flex; align-items:center; gap:8px; width:100%; min-width:0; min-height:29px; padding:4px 7px; border:1px solid var(--card-line, var(--pp-edge-2)); border-radius:4px; background:var(--pp-paper); text-align:left; cursor:pointer; font-size:11px; }
	.json-value code { min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; } .json-value span { margin-left:auto; }
	.json-value:hover { background:var(--pp-deep); }
	.field-help { width:100%; color:var(--card-muted); font-size:10px; line-height:1.5; } .field-help p { margin:0; }
	.error { color:var(--pp-red); }
	:global(.json-status p) { margin:0; }
	@media(max-width:420px) { .property-row { grid-template-columns:14px minmax(0,108px) minmax(0,1fr); gap:6px; } .field-label { font-size:11px; } }
	@media(forced-colors:active) { :global(input[type='checkbox']) { appearance:auto; } :global(input[type='checkbox'])::before { display:none; } }
</style>
