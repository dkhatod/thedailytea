import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import { existsSync } from 'node:fs';

describe('paper control foundation', () => {
 it('provides the native-first shadcn control modules', () => {
  for (const name of ['input', 'textarea', 'native-select', 'checkbox', 'radio-group']) {
   expect(existsSync(`src/lib/components/ui/${name}/index.ts`), name).toBe(true);
  }
 });
 it('renders exactly one usable native checkbox without JS', async () => {
  const { Checkbox } = await import('./checkbox/index');
  const html = render(Checkbox, { props: { id: 'images', name: 'images', checked: true, value: 'yes', 'aria-label': 'Images' } }).body;
  expect(html).toMatch(/type="checkbox"/);
  expect(html).toContain('name="images"');
  expect(html).toContain('checked');
  expect(html.match(/name="images"/g)).toHaveLength(1);
  expect(html).not.toContain('role="checkbox"');
 });
 it('preserves field attributes and numeric values during SSR', async () => {
  const { Input } = await import('./input/index');
  const html = render(Input, { props: { type: 'number', name: 'limit', value: 0, min: 0, disabled: true, 'aria-invalid': true } }).body;
  expect(html).toContain('value="0"');
  expect(html).toContain('type="number"');
  expect(html).toContain('disabled');
  expect(html).toContain('aria-invalid="true"');
 });
 it('renders native grouped radios and only the selected successful control', async () => {
  const { default: Fixture } = await import('./RadioFixture.svelte');
  const html = render(Fixture).body;
  expect(html.match(/type="radio"/g)).toHaveLength(2);
  expect(html.match(/name="density"/g)).toHaveLength(2);
  expect(html.match(/ checked/g)).toHaveLength(1);
  expect(html).not.toContain('type="hidden"');
 });
});
