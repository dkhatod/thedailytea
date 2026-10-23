<script lang="ts">
 import { RadioGroup as RadioGroupPrimitive } from 'bits-ui';
 import type { ControlAttributes } from '../control-attributes';
 import { getRadioContext } from './context';
 import '../paper-controls.css';
 let { value, disabled = false, class: className, ...rest }: Omit<ControlAttributes, 'name' | 'required' | 'form'> & { value: string } = $props();
 const group = getRadioContext();
</script>
{#if group.enhanced}
 <RadioGroupPrimitive.Item {value} disabled={disabled || group.disabled} class={['paper-control paper-radio', className]} data-slot="radio-group-item" {...rest}>
  {#snippet children({ checked })}
   {#if checked}<span class="paper-radio-dot" aria-hidden="true"></span>{/if}
  {/snippet}
 </RadioGroupPrimitive.Item>
{:else}
 <input type="radio" name={group.name} {value} checked={group.value === value} disabled={disabled || group.disabled} required={group.required} class={['paper-control paper-radio', className]} data-slot="radio-group-item" {...rest} onchange={() => group.change(value)} />
{/if}
