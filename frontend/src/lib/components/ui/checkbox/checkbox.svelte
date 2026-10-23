<script lang="ts">
 import { Checkbox as CheckboxPrimitive } from 'bits-ui';
 import { onMount } from 'svelte';
 import type { ControlAttributes } from '../control-attributes';
 import '../paper-controls.css';
 type Props = ControlAttributes & {
  checked?: boolean; value?: string; onCheckedChange?: (checked: boolean) => void;
 };
 let { checked = $bindable(false), value = 'on', onCheckedChange, class: className, ...rest }: Props = $props();
 let enhanced = $state(false);
 let native = $state<HTMLInputElement>();
 onMount(() => { checked = native?.checked ?? checked; enhanced = true; });
 function changed(next: boolean) {
  checked = next;
  onCheckedChange?.(next);
 }
</script>

{#if enhanced}
 <CheckboxPrimitive.Root bind:checked {value} onCheckedChange={changed} class={['paper-control paper-check', className]} data-slot="checkbox" {...rest}>
  {#snippet children({ checked })}
   {#if checked}<svg class="paper-check-mark" viewBox="0 0 16 16" fill="none" aria-hidden="true"><path d="m3 8 3 3 7-7" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" /></svg>{/if}
  {/snippet}
 </CheckboxPrimitive.Root>
{:else}
 <input bind:this={native} type="checkbox" {value} bind:checked class={['paper-control paper-check', className]} data-slot="checkbox" {...rest} onchange={(event) => { onCheckedChange?.(event.currentTarget.checked); }} />
{/if}
