import { beforeEach, expect, it, vi } from 'vitest';

const files = vi.hoisted(() => ({ readdir: vi.fn(), readFile: vi.fn() }));
vi.mock('node:fs/promises', () => files);
import { load } from './+page.server';

beforeEach(() => {
  files.readdir.mockReset();
  files.readFile.mockReset();
});

it('finds a pinned reader plan when mutable slice output is absent', async () => {
  files.readdir.mockImplementation(async (name: string) => {
    if (name.endsWith('/slice/out')) throw Object.assign(new Error('missing'), { code: 'ENOENT' });
    if (name.endsWith('/plan-reader')) return ['audit-example-a4.json'];
    return [];
  });
  files.readFile.mockRejectedValue(new Error('the plan is deliberately absent'));
  const result = await load({ url: new URL('http://localhost/workbench/plan?snapshot=audit-example&shape=a4') } as never);
  if (!result) throw new Error('the reader did not return inventory');
  expect(result.snapshots).toEqual([{ snapshot: 'audit-example', shapes: ['a4'] }]);
  expect(result.chosen).toBe('audit-example');
});
