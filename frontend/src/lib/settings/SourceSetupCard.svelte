<script lang="ts">
	import { enhance } from '$app/forms';
	import PropertyIcon from './PropertyIcon.svelte';
	import ConfigFieldRow from './ConfigFieldRow.svelte';
	import { setupInputFor } from './pluginSetup';
	import { intrinsicSize } from './settingsMotion';
	import {
		formFields,
		SETUP_FIELD_PREFIX,
		withValue,
		type Config,
		type FormField
	} from './schemaForm';
	import type { FieldError } from './validate';
	import type { PluginOut } from '../paper/types';

	/**
	 * The setup card: the source-settings card in create mode.
	 *
	 * The **identity** control is the plugin's own affordance (`pluginSetup`:
	 * "paste the city link, or type the city"), and it sets the schema's first
	 * `readOnly` field. Every other property renders through the same
	 * `ConfigFieldRow` the settings card uses, so the two surfaces cannot drift
	 * and a new plugin field needs no edit here.
	 *
	 * Saving creates the source and runs its verify fetch; the action answers
	 * with a redirect, so a created source closes the card and appears in the
	 * list. Canceling creates nothing.
	 */
	let {
		plugin,
		link = '',
		result = null,
		action,
		closeHref,
		onclose
	}: {
		plugin: PluginOut;
		link?: string;
		result?: { message?: string; errors?: FieldError[] } | null;
		action: string;
		closeHref: string;
		onclose?: (event: MouseEvent) => void;
	} = $props();

	const input = $derived(setupInputFor(plugin));
	// The schema's fields, minus the identity: the link field owns it.
	const fields = $derived(
		formFields(plugin.config_schema).filter((field) => field.name !== input.field)
	);
	const labels = $derived(Object.fromEntries(fields.map((field) => [field.name, field.label])));

	const uid = 'setup';
	let config = $state<Config>({});
	// `link` is the prop the card opened with (the pasted link from the add
	// field): a seed for the draft, not a live binding. The parent keys the
	// card on the open, so a new open mounts a fresh draft.
	// svelte-ignore state_referenced_locally
	let identityDraft = $state(link);
	/** Tags typed here; blank leaves the source under the plugin's own id. */
	let tagsDraft = $state('');
	// A rejected save keeps what was typed, like the settings card keeps a draft.
	let localResult = $state<typeof result>(null);
	let identityError = $state('');
	let saving = $state(false);

	const identityErrors = $derived(
		result?.errors?.filter((error) => error.field === input.field) ?? []
	);

	function setField(field: FormField, raw: string | boolean) {
		config = withValue(config, field, raw);
	}

	function fieldErrors(field: FormField): FieldError[] {
		return (result?.errors ?? []).filter((error) => error.field === field.name);
	}
</script>

<form
	method="POST"
	{action}
	class="source-setup-card"
	{@attach intrinsicSize}
	aria-labelledby={`${uid}-name`}
	use:enhance={({ cancel }) => {
		if (!identityDraft.trim()) {
			cancel();
			identityError = `Type the ${input.label.toLowerCase()} first.`;
			return;
		}
		saving = true;
		return async ({ result: response, update }) => {
			try {
				if (response.type === 'failure') {
					localResult = (response.data as typeof result) ?? null;
				} else await update();
			} finally {
				saving = false;
			}
		};
	}}
>
	<div class="card-content">
		<input type="hidden" name="plugin_id" value={plugin.id} />
		<header class="card-header">
			<h1 id={`${uid}-name`}>Set up {plugin.name}</h1>
			<span class="plugin" title={plugin.id}>{plugin.id}</span>
			<div class="header-actions">
				<a class="close" href={closeHref} onclick={onclose} aria-label="Close setup">×</a>
			</div>
		</header>

		{#if localResult?.message}
			<div role="alert" class="form-message error">
				<p>{localResult.message}</p>
				{#each identityErrors as error (error.code)}
					<p>{error.code}</p>
				{/each}
			</div>
		{/if}

		<div class="card-body">
			<div class="property-list">
				<div class="property-row">
					<PropertyIcon kind="url" />
					<label class="field-label" for={`${uid}-field-identity`}>{input.label}</label>
					<div class="value-cell">
						<div class="control-field link-field">
							<input
								id={`${uid}-field-identity`}
								name="identity"
								type="text"
								required
								autocomplete="off"
								autocapitalize="none"
								placeholder={input.placeholder}
								aria-invalid={identityErrors.length > 0}
								aria-describedby={`${uid}-identity-help`}
								bind:value={identityDraft}
							/>
						</div>
						{#if identityError}
							<div class="field-help"><p class="error">{identityError}</p></div>
						{/if}
						<div id={`${uid}-identity-help`} class="field-help">
							<p>{input.help}</p>
						</div>
					</div>
				</div>
				<div class="property-row">
					<PropertyIcon kind="tags" />
					<label class="field-label" for={`${uid}-field-tags`}>Tags</label>
					<div class="value-cell">
						<div class="control-field link-field">
							<input
								id={`${uid}-field-tags`}
								name="tags"
								type="text"
								autocomplete="off"
								autocapitalize="none"
								placeholder={plugin.id}
								aria-describedby={`${uid}-tags-help`}
								bind:value={tagsDraft}
							/>
						</div>
						<div id={`${uid}-tags-help`} class="field-help">
							<p>Comma separated. Blank uses {plugin.id}.</p>
						</div>
					</div>
				</div>
				{#each fields as field (field.name)}
					{@const id = `${uid}-field-${field.name}`}
					<ConfigFieldRow
						{field}
						{id}
						config={config}
						{labels}
						errors={fieldErrors(field)}
						namePrefix={SETUP_FIELD_PREFIX}
						onset={(raw) => setField(field, raw)}
					/>
				{/each}
			</div>
		</div>

		<footer class="card-footer">
			<span class="edit-hint" title="Saving checks the source with one fetch; a value nothing can read is refused.">
				Saving checks the source with one fetch.
			</span>
			<div class="footer-actions">
				<a class="cancel" href={closeHref} onclick={onclose}>Cancel</a>
				<button type="submit" class="save" disabled={saving}>{saving ? 'Checking…' : 'Add source'}</button>
			</div>
		</footer>
	</div>
</form>

<style>
	.source-setup-card { --card-paper: var(--settings-paper, var(--pp-paper)); --card-ink: var(--settings-ink, var(--pp-ink)); --card-muted: var(--pp-ink-3); --card-line: var(--pp-edge-2); --card-edge: var(--pp-edge-2); --card-accent: var(--pp-coffee); --control-font-size: 12px; width:100%; min-width:0; overflow:hidden; color:var(--card-ink); background:var(--card-paper); border:1px solid var(--card-edge); border-radius:6px; font:13px/1.55 var(--font-ui); }
	.source-setup-card :is(button,a):focus-visible, .source-setup-card :global(:is(input,select,textarea)):focus-visible { outline:2px solid var(--card-accent); outline-offset:2px; }
	.card-header { display:flex; align-items:center; gap:8px; padding:12px 14px; border-bottom:1px solid var(--card-line); }
	h1 { margin:0; min-width:0; overflow-wrap:anywhere; font:600 19px/1.25 var(--font-display); letter-spacing:-0.01em; }
	.plugin { max-width:100px; overflow:hidden; text-overflow:ellipsis; font:10px ui-monospace,monospace; color:var(--card-muted); border:1px solid var(--card-line); border-radius:3px; padding:2px 5px; }
	.header-actions { display:flex; align-items:center; gap:9px; margin-left:auto; flex:none; }
	.close { display:grid; place-items:center; width:27px; height:29px; font-size:22px; line-height:1; text-decoration:none; color:var(--card-muted); }
	.card-body { max-height:60dvh; overflow-y:auto; }
	.property-list { padding:7px 8px; } .property-list .property-row:hover { background:color-mix(in srgb, var(--pp-deep) 55%, transparent); border-radius:4px; }
	.form-message { padding:10px 14px; font-size:11px; border-bottom:1px solid var(--card-line); } .form-message p { margin:0; }
	.error { color:var(--pp-red); }
	.card-footer { display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:9px; padding:10px 14px; border-top:1px solid var(--card-line); background:var(--pp-deep); }
	.edit-hint { color:var(--card-muted); font-size:10px; }
	.footer-actions { display:flex; align-items:center; gap:6px; margin-left:auto; }
	.cancel { color:var(--card-muted); font-size:12px; text-decoration:none; } .cancel:hover { text-decoration:underline; }
	.save { padding:6px 10px; min-height:30px; border:1px solid var(--card-accent); border-radius:4px; background:var(--pp-coffee); color:var(--pp-paper); font-size:12px; cursor:pointer; } .save:hover { background:var(--pp-tea); } .save:disabled { opacity:.55; cursor:not-allowed; }
</style>
