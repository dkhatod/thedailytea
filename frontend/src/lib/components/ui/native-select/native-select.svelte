<script lang="ts">
 import type { HTMLSelectAttributes } from 'svelte/elements';
 import type { Snippet } from 'svelte';
 import '../paper-controls.css';
 let { value = $bindable(''), ref = $bindable(null), children, class: className, ...rest }: Omit<HTMLSelectAttributes, 'value' | 'multiple'> & { value?: string; ref?: HTMLSelectElement | null; children: Snippet } = $props();
</script>
<select bind:this={ref} bind:value class={['paper-control paper-field paper-select', className]} data-slot="native-select" {...rest}>
 {@render children()}
</select>
