<script lang="ts">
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
			{#if field.name in config}<span class="default-note">yours</span>{/if}
			{#if hydrated && field.name in config}
				<button type="button" class="reset" aria-label={`Reset ${field.label}`} onclick={() => onreset?.()}>Reset</button>
			{/if}
		{/if}
		{#if field.description || fieldErrors.length}<div id={helpId} class="field-help">{#if field.description}<p>{field.description}</p>{/if}{#each fieldErrors as error (error.code)}<p class="error">{errorText(error, labels)}</p>{/each}</div>{/if}
	</div>
</div>

<style>
	/*
	 * One property of a source, in the paper's own furniture (ADR-0043 §Design;
	 * TASK-DK0104): the label is a small-caps margin note, the value is set in
	 * the body face, and the control is a rule under the value rather than a
	 * boxed field. Shared with the setup card, so the two surfaces agree.
	 */
	.property-row {
		display: grid;
		grid-template-columns: minmax(7rem, 9.5rem) minmax(0, 1fr);
		gap: 0.5rem 1rem;
		align-items: baseline;
		padding: 0.5rem 0;
		border-bottom: 1px solid var(--card-line, var(--pp-edge-2));
	}
	.field-label {
		min-width: 0;
		font-family: var(--font-ui);
		font-size: 0.62rem;
		letter-spacing: 0.14em;
		text-transform: uppercase;
		color: var(--card-muted, var(--pp-ink-3));
		overflow-wrap: anywhere;
	}
	.value-cell {
		min-width: 0;
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: 0.3rem 0.5rem;
	}
	.control-field { position: relative; min-width: 0; flex: 1 1 8rem; }
	.control-field :global(:is(input, select)) {
		box-sizing: border-box;
		width: 100%;
		min-width: 0;
		min-height: 30px;
		padding: 0.15rem 0;
		border: 0;
		border-bottom: 1px solid var(--card-line, var(--pp-edge-2));
		border-radius: 0;
		background: none;
		color: var(--card-ink, var(--pp-ink));
		font-family: var(--font-body);
		font-size: 0.95rem;
		line-height: 1.4;
	}
	.control-field :global(:is(input, select)):hover { border-bottom-color: var(--card-muted, var(--pp-ink-3)); }
	.control-field :global(:is(input, select))::placeholder {
		color: var(--card-muted, var(--pp-ink-3));
		opacity: 1;
		font-style: italic;
	}
	.control-field :global(:is(input, select)):focus-visible {
		outline: 2px solid var(--card-accent, var(--pp-coffee));
		outline-offset: 2px;
		border-bottom-color: var(--card-accent, var(--pp-coffee));
	}
	.control-field :global(:is(input, select)[aria-invalid='true']) { border-bottom-color: var(--pp-red); }
	.control-field :global(:is(input, select)[aria-invalid='true']):focus-visible { outline-color: var(--pp-red); }
	.number-field :global(input[type='number']) { appearance: textfield; }
	.number-field :global(input[type='number'])::-webkit-inner-spin-button { appearance: none; margin: 0; }
	.number-field { flex: 0 1 5rem; }
	.select-field { flex: 0 1 9rem; }

	.reset {
		border: 0;
		border-bottom: 1px solid transparent;
		background: transparent;
		color: var(--card-accent, var(--pp-coffee));
		padding: 0;
		font-family: var(--font-body);
		font-size: 0.78rem;
		font-style: italic;
		cursor: pointer;
	}
	.reset:hover { border-bottom-color: currentColor; }
	.default-note {
		font-family: var(--font-body);
		font-size: 0.76rem;
		font-style: italic;
		color: var(--card-muted, var(--pp-ink-3));
	}

	.check-value {
		display: inline-flex;
		align-items: center;
		gap: 0.55rem;
		min-height: 30px;
		cursor: pointer;
		font-family: var(--font-body);
		font-size: 0.95rem;
	}
	/* A drawn square with an ink tick, not a tinted pill. */
	:global(input[type='checkbox']) {
		appearance: none;
		width: 15px;
		height: 15px;
		flex: none;
		border: 1px solid var(--pp-ink-3);
		background: var(--pp-paper);
		display: inline-grid;
		place-content: center;
		cursor: pointer;
	}
	:global(input[type='checkbox'])::before {
		content: '';
		width: 8px;
		height: 5px;
		border-left: 2px solid var(--pp-paper);
		border-bottom: 2px solid var(--pp-paper);
		transform: translateY(-1px) rotate(-45deg);
		visibility: hidden;
	}
	:global(input[type='checkbox']):checked {
		background: var(--card-accent, var(--pp-coffee));
		border-color: var(--card-accent, var(--pp-coffee));
	}
	:global(input[type='checkbox']):checked::before { visibility: visible; }
	:global(input[type='checkbox']):focus-visible {
		outline: 2px solid var(--card-accent, var(--pp-coffee));
		outline-offset: 2px;
	}

	.json-value {
		display: flex;
		align-items: baseline;
		gap: 0.5rem;
		width: 100%;
		min-width: 0;
		min-height: 30px;
		padding: 0.15rem 0;
		border: 0;
		border-bottom: 1px solid var(--card-line, var(--pp-edge-2));
		background: none;
		text-align: left;
		cursor: pointer;
		color: inherit;
		font-family: var(--font-body);
		font-size: 0.9rem;
	}
	.json-value code {
		min-width: 0;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.json-value span { margin-left: auto; color: var(--card-muted, var(--pp-ink-3)); }
	.json-value:hover { border-bottom-color: var(--card-accent, var(--pp-coffee)); }

	.field-help {
		width: 100%;
		color: var(--card-muted, var(--pp-ink-3));
		font-family: var(--font-body);
		font-size: 0.78rem;
		line-height: 1.45;
	}
	.field-help p { margin: 0; }
	.error { color: var(--pp-red); }
	:global(.json-status p) { margin: 0; }

	@media (max-width: 460px) {
		.property-row { grid-template-columns: minmax(0, 1fr); gap: 0.2rem; }
	}
	@media (forced-colors: active) {
		:global(input[type='checkbox']) { appearance: auto; }
		:global(input[type='checkbox'])::before { display: none; }
	}
</style>
