<script lang="ts">
 import { Checkbox } from './checkbox';
 import { Input } from './input';
 import * as RadioGroup from './radio-group';
 let checked = $state(true);
 let value = $state('compact');
 let count = $state<string | number | null | undefined>(0);
 let callback = $state('');
</script>
<form>
 <Checkbox id="images" name="images" bind:checked onCheckedChange={(next) => callback = String(next)} />
 <label for="images">Images</label>
 <Input id="count" name="count" type="number" bind:value={count} />
 <label for="count">Count</label>
 <RadioGroup.Root name="density" bind:value aria-label="Density">
  <RadioGroup.Item id="compact" value="compact" /><label for="compact">Compact</label>
  <RadioGroup.Item id="roomy" value="roomy" /><label for="roomy">Roomy</label>
 </RadioGroup.Root>
 <output id="checked">{String(checked)}</output>
 <output id="callback">{callback}</output>
 <output id="selection">{value}</output>
 <output id="number">{typeof count}:{String(count)}</output>
</form>
