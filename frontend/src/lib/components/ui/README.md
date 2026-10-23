# Paper controls

Manual, paper-themed adoption of the [shadcn-svelte](https://www.shadcn-svelte.com/docs/installation/manual)
component pattern. Native input wrappers follow shadcn's native field approach;
enhanced checkbox and radio controls use actual `bits-ui` primitives.
No global theme, Tailwind setup, utility, icon, or animation dependency is required.

## Imports and bindings

```svelte
<script lang="ts">
 import { Input } from '$lib/components/ui/input';
 import { Textarea } from '$lib/components/ui/textarea';
 import { NativeSelect } from '$lib/components/ui/native-select';
 import { Checkbox } from '$lib/components/ui/checkbox';
 import * as RadioGroup from '$lib/components/ui/radio-group';
 let enabled = $state(false);
 let density = $state('compact');
 let limit = $state<string | number | null | undefined>(10);
</script>

<Input type="number" name="limit" bind:value={limit} min={0} />
<Checkbox id="enabled" name="enabled" bind:checked={enabled} />
<label for="enabled">Enabled</label>
<RadioGroup.Root name="density" bind:value={density} aria-label="Density">
 <RadioGroup.Item id="compact" value="compact" /><label for="compact">Compact</label>
 <RadioGroup.Item id="roomy" value="roomy" /><label for="roomy">Roomy</label>
</RadioGroup.Root>
```

- **Input**: native input attributes/events (`oninput`, `onchange`, etc.),
  `bind:value`, `bind:ref`. Types: text/password/number/url/email/search/tel.
  A separate literal `type="number"` branch preserves Svelte numeric binding:
  numbers become numbers; clearing the field becomes **null** in the installed
  Svelte version. Do not assume an empty string or undefined.
- **Textarea**: native textarea attributes/events, `bind:value`, `bind:ref`.
- **NativeSelect**: single-select, string `bind:value`, `bind:ref`, native
  attributes/events. Supply native `<option>` children. Deliberately no custom
  popup or multi-select abstraction.
- **Checkbox**: `bind:checked` (boolean), `value` (default `on`),
  `onCheckedChange(boolean)`.
- **RadioGroup.Root**: string `bind:value`, `onValueChange(string)`, `name`,
  `disabled`, `required`, accessible naming attributes, children snippet.
  **Item**: `value`, `id`, `disabled`.
  Prefer root `onValueChange` for group changes, including arrow-key changes.
- Checkbox/radio shared attributes: id/name/form where applicable, disabled,
  required, class/title/tabindex, aria-label/labelledby/describedby/invalid.
  Field wrappers accept their full native element attribute types.

## Progressive enhancement

SSR renders real, labelled native checkbox/radio inputs. Without JavaScript,
labels, keyboard, selection and ordinary form submission remain native.
After mount those inputs are replaced by Bits UI buttons and Bits' own hidden
form input. There is **one** successful checkbox/group value, not a second
fallback control; there are no duplicate accessible checkbox/radio roles.
Pre-hydration native selection is read before the swap.

Value callbacks (`onCheckedChange`, `onValueChange`) fire only on user
interaction, not on programmatic binding updates. Native text fields retain
ordinary DOM events.

## Styling

`class` merges onto the actual control/root. Hooks: `.paper-control`,
`.paper-field`, `.paper-input`, `.paper-textarea`, `.paper-select`, `.paper-check`,
`.paper-radio`, `.paper-radio-group`, and `data-slot` values matching component
names. Bits adds its state/disabled attributes after enhancement.

Inherited override tokens (all have paper defaults): `--control-field-bg`
(#f6f4eb), `--control-border` (#c9c2b0), `--control-ink` (#302c25),
`--control-muted` (#6c6558), `--control-accent` (#665332), `--control-error`
(#a03228), `--control-radius` (4px), `--control-font-size` (12px),
`--control-min-height` (29px). Focus-visible uses a 2px outline; disabled,
hover and aria-invalid states are shared. Styles only target these namespaced
classes, never document/root/reader selectors.

## Isolated verification

From `frontend/`:

```sh
npx vitest run src/lib/components/ui/controls.test.ts
node src/lib/components/ui/controls.browser.mjs
npm run check
```

The browser runner starts its own plain Vite fixture server and cache, not an
app build. It checks Chromium label/Space/arrow-key behavior, bindings,
callbacks, FormData uniqueness, number coercion, and no-JS SSR interaction.
Firefox and WebKit have not been verified here.
