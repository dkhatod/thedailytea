<script lang="ts">
	import { tick } from 'svelte';

	/**
	 * A committed-value field: type, press Enter, the word becomes a chip.
	 * Backspace on an empty field takes the last chip back. Commas and new
	 * lines split, so pasted lists arrive as separate chips.
	 */
	let {
		values,
		label,
		placeholder = 'Add…',
		suggestions = [],
		onChange
	}: {
		values: string[];
		label: string;
		placeholder?: string;
		suggestions?: string[];
		onChange: (values: string[]) => void;
	} = $props();

	let draft = $state('');
	let field = $state<HTMLInputElement>();
	const available = $derived(
		suggestions.filter((value) => !values.includes(value) && (!draft || value.toLocaleLowerCase().includes(draft.toLocaleLowerCase()))).slice(0, 6)
	);

	function add(value: string) {
		if (!value.trim()) return;
		onChange([...new Set([...values, ...value.split(/[,\n]/).map((part) => part.trim()).filter(Boolean)])]);
		draft = '';
	}

	async function remove(index: number) {
		onChange(values.filter((_, i) => i !== index));
		await tick();
		field?.focus({ preventScroll: true });
	}

	function keydown(event: KeyboardEvent) {
		if (event.key === 'Enter' || event.key === ',') {
			event.preventDefault();
			if (draft.trim()) add(draft);
			else if (available[0]) add(available[0]);
			return;
		}
		if (event.key === 'Backspace' && !draft && values.length) {
			event.preventDefault();
			void remove(values.length - 1);
		}
		if (event.key === 'Escape' && draft) {
			event.preventDefault();
			draft = '';
		}
	}
</script>

<div class="token-field">
	<ul class="tokens" aria-label={label}>
		{#each values as value, index (value)}
			<li class="token">
				<span>{value}</span>
				<button type="button" aria-label="Remove {value}" onclick={() => void remove(index)}>×</button>
			</li>
		{/each}
		<li class="token-entry">
			<input
				bind:this={field}
				bind:value={draft}
				aria-label={label}
				{placeholder}
				autocomplete="off"
				onkeydown={keydown}
				oninput={(event) => { const value = event.currentTarget.value; if (value.includes(',')) add(value); }}
				onblur={() => draft.trim() && add(draft)}
			/>
		</li>
	</ul>
	{#if draft && available.length}
		<div class="token-suggestions" role="group" aria-label="Matching values">
			{#each available as value (value)}<button type="button" onclick={() => add(value)}>{value}</button>{/each}
		</div>
	{/if}
</div>

<style>
	.token-field { min-width: 0; }
	.tokens { display: flex; flex-wrap: wrap; gap: 4px; align-items: center; margin: 0; padding: 3px; border: 1px solid var(--n-line); border-radius: 7px; background: var(--n-note); list-style: none; }
	.token { display: inline-flex; align-items: center; gap: 2px; padding: 2px 2px 2px 7px; border-radius: 5px; background: var(--n-panel); font: 11px/1.6 system-ui, sans-serif; color: var(--n-fg); }
	.token button { width: 18px; height: 18px; padding: 0; border: 0; border-radius: 4px; background: transparent; color: var(--n-muted); font-size: 12px; line-height: 1; cursor: pointer; }
	.token button:hover { background: #211e191a; color: var(--n-fg); }
	.token-entry { flex: 1; min-width: 90px; }
	.token-entry input { width: 100%; padding: 3px 4px; border: 0; background: transparent; color: var(--n-fg); font: 11px/1.6 system-ui, sans-serif; }
	.token-entry input:focus-visible { outline: none; }
	.token-suggestions { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 5px; }
	.token-suggestions button { padding: 2px 7px; border: 1px solid var(--n-line); border-radius: 999px; background: transparent; color: var(--n-muted); font: 11px system-ui, sans-serif; cursor: pointer; }
</style>
