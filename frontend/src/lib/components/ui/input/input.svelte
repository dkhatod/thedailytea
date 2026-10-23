<script lang="ts">
 import type { HTMLInputAttributes } from 'svelte/elements';
 import '../paper-controls.css';
 let { value = $bindable(), ref = $bindable(null), type = 'text', class: className, ...rest }: Omit<HTMLInputAttributes, 'value' | 'type'> & { value?: string | number | null; type?: 'text' | 'password' | 'number' | 'url' | 'email' | 'search' | 'tel'; ref?: HTMLInputElement | null } = $props();
</script>

{#if type === 'number'}
 <input bind:this={ref} type="number" bind:value class={['paper-control paper-field paper-input', className]} data-slot="input" {...rest} />
{:else}
 <input bind:this={ref} {type} bind:value class={['paper-control paper-field paper-input', className]} data-slot="input" {...rest} />
{/if}
