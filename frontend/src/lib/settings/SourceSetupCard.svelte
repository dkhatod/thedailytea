<script lang="ts">
	import { enhance } from '$app/forms';
	import PropertyIcon from './PropertyIcon.svelte';
	import ConfigFieldRow from './ConfigFieldRow.svelte';
	import { intrinsicSize } from './settingsMotion';
	import { formFields, withValue, type Config, type FormField } from './schemaForm';
	import type { FieldError } from './validate';
	import type { components } from '../api/generated/client';

type PluginOut = components['schemas']['PluginOut'];

	/**
	 * The setup card: the source-settings card in create mode. The link field
	 * takes the city — a pasted allevents.in link or a typed slug — and the
	 * schema's other properties (the window, the limit) render through the same
	 * `ConfigFieldRow` the settings card uses, so the two surfaces cannot
	 * drift. Saving creates the source and runs its verify fetch; canceling
	 * creates nothing.
	 */
	let {
		plugin,
		link = '',
		result = null,
		action,
		closeHref,
		onclose,
		onsaved
	}: {
		plugin: PluginOut;
		link?: string;
		result?: { message?: string; errors?: FieldError[] } | null;
		action: string;
		closeHref: string;
		onclose?: (event: MouseEvent) => void;
		onsaved?: () => void;
	} = $props();

	// The schema's fields, minus the city: the link field owns it.
	const fields = $derived(
		formFields(plugin.config_schema).filter((field) => field.name !== 'city')
	);
	const labels = $derived(Object.fromEntries(fields.map((field) => [field.name, field.label])));

	const uid = 'setup';
	let config = $state<Config>({});
	// `link` is the prop the card opened with (the pasted link from the add
	// field): a seed for the draft, not a live binding. The parent keys the
	// card on the open, so a new open mounts a fresh draft.
	// svelte-ignore state_referenced_locally
	let linkDraft = $state(link);
	// A rejected save keeps what was typed, like the settings card keeps a draft.
	let localResult = $state<typeof result>(null);
	let linkError = $state('');
	let saving = $state(false);

	const linkErrors = $derived(result?.errors?.filter((error) => error.field === 'link') ?? []);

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
		if (!linkDraft.trim()) {
			cancel();
			linkError = 'Paste the city link, or type the city.';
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
			if (response.type === 'success') onsaved?.();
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
				{#each linkErrors as error (error.code)}
					<p>{error.code}</p>
				{/each}
			</div>
		{/if}

		<div class="card-body">
			<div class="property-list">
				<div class="property-row">
					<PropertyIcon kind="url" />
					<label class="field-label" for={`${uid}-field-link`}>City</label>
					<div class="value-cell">
						<div class="control-field link-field">
							<input
								id={`${uid}-field-link`}
								name="link"
								type="text"
								required
								autocomplete="off"
								autocapitalize="none"
								placeholder="https://allevents.in/blacksburg — or just blacksburg"
								aria-invalid={linkErrors.length > 0}
								aria-describedby={`${uid}-link-help`}
								bind:value={linkDraft}
							/>
						</div>
						<div id={`${uid}-link-help`} class="field-help">
							<p>Open the city on allevents.in, copy the link, and paste it here. The city is the part after the slash.</p>
						</div>
					</div>
				</div>
				{#each fields as field (field.name)}
					{@const id = `${uid}-field-${field.name}`}
					<ConfigFieldRow {field} {id} config={config} labels={labels} errors={fieldErrors(field)} onset={(raw) => setField(field, raw)} />
				{/each}
			</div>
		</div>

		<footer class="card-footer">
			<span class="edit-hint" title="Saving checks the link with one fetch; a link nothing can read is refused.">
				Saving checks the link with one fetch.
			</span>
			<div class="footer-actions">
				<a class="cancel" href={closeHref} onclick={onclose}>Cancel</a>
				<button type="submit" class="save" disabled={saving}>{saving ? 'Checking…' : 'Add source'}</button>
			</div>
		</footer>
	</div>
</form>

<style>
	.source-setup-card { --card-paper: var(--settings-paper, #fffdf6); --card-ink: var(--settings-ink, #302c25); --card-muted: #6c6558; --card-line: #ded8c9; --card-edge: #c8c0ae; --card-accent: #665332; --control-font-size: 12px; width:100%; min-width:0; overflow:hidden; color:var(--card-ink); background:var(--card-paper); border:1px solid var(--card-edge); border-radius:8px; font:13px/1.5 system-ui,-apple-system,'Segoe UI',sans-serif; }
	.source-setup-card :is(button,a):focus-visible, .source-setup-card :global(:is(input,select,textarea)):focus-visible { outline:2px solid var(--card-accent); outline-offset:2px; }
	.card-header { display:flex; align-items:center; gap:8px; padding:12px 14px; border-bottom:1px solid var(--card-line); }
	h1 { margin:0; min-width:0; overflow-wrap:anywhere; font:600 19px/1.25 Georgia,'Times New Roman',serif; }
	.plugin { max-width:100px; overflow:hidden; text-overflow:ellipsis; font:10px ui-monospace,monospace; color:var(--card-muted); border:1px solid var(--card-line); border-radius:3px; padding:2px 5px; }
	.header-actions { display:flex; align-items:center; gap:9px; margin-left:auto; flex:none; }
	.close { display:grid; place-items:center; width:27px; height:29px; font-size:22px; line-height:1; text-decoration:none; color:var(--card-muted); }
	.card-body { max-height:60dvh; overflow-y:auto; }
	.property-list { padding:7px 8px; } .property-list .property-row:hover { background:#eeeadb55; border-radius:4px; }
	.form-message { padding:10px 14px; font-size:11px; border-bottom:1px solid var(--card-line); } .form-message p { margin:0; }
	.error { color:#9e3027; }
	.card-footer { display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:9px; padding:10px 14px; border-top:1px solid var(--card-line); background:#f9f7ee; }
	.edit-hint { color:var(--card-muted); font-size:10px; }
	.footer-actions { display:flex; align-items:center; gap:6px; margin-left:auto; }
	.cancel { color:var(--card-muted); font-size:12px; text-decoration:none; } .cancel:hover { text-decoration:underline; }
	.save { padding:6px 10px; min-height:30px; border:1px solid var(--card-accent); border-radius:4px; background:var(--card-accent); color:var(--card-paper); font-size:12px; cursor:pointer; } .save:hover { background:#514025; } .save:disabled { opacity:.55; cursor:not-allowed; }
</style>
