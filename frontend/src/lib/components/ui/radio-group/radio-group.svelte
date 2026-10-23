<script lang="ts">
 import { RadioGroup as RadioGroupPrimitive } from 'bits-ui';
 import { onMount } from 'svelte';
 import type { Snippet } from 'svelte';
 import type { ControlAttributes } from '../control-attributes';
 import { setRadioContext } from './context';
 import '../paper-controls.css';
 let { value = $bindable(''), name, disabled = false, required = false, onValueChange, children, class: className, ...rest }: Omit<ControlAttributes, 'name' | 'disabled' | 'required' | 'form'> & { value?: string; name?: string; disabled?: boolean; required?: boolean; onValueChange?: (value: string) => void; children: Snippet } = $props();
 let enhanced = $state(false);
 let native = $state<HTMLDivElement>();
 const callbacks = new Map<string, () => void>();
 function change(next: string) { value = next; onValueChange?.(next); if (enhanced) callbacks.get(next)?.(); }
 setRadioContext({ get enhanced() { return enhanced; }, get value() { return value; }, get name() { return name; }, get disabled() { return disabled; }, get required() { return required; }, change, register(key, callback) { callbacks.set(key, callback); return () => { callbacks.delete(key); }; } });
 onMount(() => { const selected = native?.querySelector<HTMLInputElement>('input:checked'); if (selected) value = selected.value; enhanced = true; });
</script>
{#if enhanced}
 <RadioGroupPrimitive.Root bind:value {name} {disabled} {required} onValueChange={change} class={['paper-radio-group', className]} data-slot="radio-group" {...rest}>
  {@render children()}
 </RadioGroupPrimitive.Root>
{:else}
 <div bind:this={native} role="radiogroup" class={['paper-radio-group', className]} data-slot="radio-group" {...rest}>
  {@render children()}
 </div>
{/if}
