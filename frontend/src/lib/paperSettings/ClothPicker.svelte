<script lang="ts">
	   
                                                                         
                                                                        
                                                                     
                                                           
    
	import { untrack } from 'svelte';
	import { CLOTH_KEYS, cx, isHex } from './cloth';

	let {
		value,
		onPick,
		onLive
	}: { value: string; onPick: (key: string) => void; onLive?: (hex: string) => void } = $props();

	const custom = $derived(isHex(value));
	const colorValue = $derived(custom ? value.toLowerCase() : '#7d2a3a');

	                                                                                                 
	let hexText = $state(untrack(() => (custom ? value : '')));
	let hexInvalid = $state(false);
	                                                                                           
	let seenValue = $state(untrack(() => value));
	$effect(() => {
		if (value !== seenValue) {
			seenValue = value;
			hexText = isHex(value) ? value : '';
			hexInvalid = false;
		}
	});

	const commitHex = () => {
		let v = hexText.trim();
		if (/^[0-9a-f]{6}$/i.test(v)) v = '#' + v;
		if (isHex(v)) {
			hexInvalid = false;
			onPick(v.toLowerCase());
		} else {
			hexInvalid = true;
		}
	};
</script>

<div class="ps-clothpick">
	<div class="cloths ps-clothgrid" role="group" aria-label="Cloth colour">
		{#each CLOTH_KEYS as key (key)}
			<button
				type="button"
				class="cloth ps-clothbtn {value === key ? 'on' : ''}"
				style={cx(key)}
				aria-label={key}
				aria-pressed={value === key}
				onclick={() => onPick(key)}
			></button>
		{/each}
		<label
			class="cloth own ps-clothown {custom ? 'on' : ''}"
			style={custom ? cx(value) : undefined}
			title="Any color"
		>
			<input
				type="color"
				value={colorValue}
				aria-label="Pick any color"
				oninput={(e) => onLive?.(e.currentTarget.value)}
				onchange={(e) => onPick(e.currentTarget.value)}
			/>
			<svg class="i" viewBox="0 0 16 16" aria-hidden="true"><path d="M8 3v10M3 8h10" /></svg>
		</label>
	</div>
	<label class="hexrow">
		<span>Color code</span>
		<input
			class="ps-hexin"
			bind:value={hexText}
			placeholder="#7c3aed"
			maxlength="7"
			spellcheck="false"
			autocomplete="off"
			aria-label="Color code"
			aria-invalid={hexInvalid || undefined}
			oninput={() => (hexInvalid = false)}
			onkeydown={(e) => {
				if (e.key !== 'Enter') return;
				e.preventDefault();
				commitHex();
			}}
		/>
	</label>
	<p class="clothnote">Text color adjusts so it stays readable.</p>
</div>

<style>
	.ps-clothpick {
		display: grid;
	}
	.ps-clothgrid {
		padding: 0;
	}
	.ps-clothbtn:focus-visible {
		outline: 2px solid var(--focus);
		outline-offset: 2px;
	}
	.ps-clothown:focus-within {
		outline: 2px solid var(--focus);
		outline-offset: 2px;
	}
	.ps-hexin:focus-visible {
		outline: 2px solid var(--focus);
		outline-offset: 1px;
	}
	.ps-hexin[aria-invalid='true'] {
		border-color: var(--brick);
		box-shadow: 0 0 0 3px color-mix(in oklab, var(--brick) 25%, transparent);
	}
</style>
