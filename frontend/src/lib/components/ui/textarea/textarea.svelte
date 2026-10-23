<script lang="ts">
 import type { HTMLTextareaAttributes } from 'svelte/elements';
 import '../paper-controls.css';
 let { value = $bindable(''), ref = $bindable(null), class: className, ...rest }: HTMLTextareaAttributes & { ref?: HTMLTextAreaElement | null } = $props();
</script>
<textarea bind:this={ref} bind:value class={['paper-control paper-field paper-textarea', className]} data-slot="textarea" {...rest}></textarea>
