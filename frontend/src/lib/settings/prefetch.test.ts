import { beforeEach, describe, expect, it, vi } from 'vitest';
import {
  abortPrefetches,
  cachedSettings,
  invalidateSettings,
  prefetchSettings,
  type Fetcher
} from './prefetch';

const SETTINGS = {
  id: 'source-1', name: 'Test source', plugin_id: 'test.feed', tags: [],
  health: 'healthy', config_schema: {}, config: {}, secrets: {}
};
const ok = () => Promise.resolve(new Response(JSON.stringify(SETTINGS), { status: 200 }));
const bad = () => Promise.resolve(new Response('nope', { status: 404 }));
const hanging = (signal: AbortSignal) =>
  new Promise<Response>((_resolve, reject) => {
    signal.addEventListener('abort', () => reject(new Error('aborted')));
  });

beforeEach(() => abortPrefetches());

describe('cachedSettings', () => {
  it('returns nothing before a prefetch', () => {
    expect(cachedSettings('source-1')).toBeNull();
  });

  it('serves a fresh entry and expires it after the TTL', async () => {
    vi.useFakeTimers();
    try {
      const pending = prefetchSettings('source-1', ok);
      const result = await pending; // the fetch is a microtask; no timers needed
      expect(result).toEqual({ kind: 'ok', settings: SETTINGS });
      expect(cachedSettings('source-1')).toEqual(SETTINGS);
      vi.advanceTimersByTime(59_000);
      expect(cachedSettings('source-1')).toEqual(SETTINGS);
      vi.advanceTimersByTime(2_000); // 61 s > 60 s TTL
      expect(cachedSettings('source-1')).toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });

  it('drops one source without touching another', async () => {
    vi.useFakeTimers();
    try {
      const other = { ...SETTINGS, id: 'b' };
      const results = await Promise.all([
        prefetchSettings('a', ok),
        prefetchSettings('b', () => Promise.resolve(new Response(JSON.stringify(other), { status: 200 })))
      ]);
      expect(results).toEqual([
        { kind: 'ok', settings: SETTINGS },
        { kind: 'ok', settings: other }
      ]);
      invalidateSettings('a');
      expect(cachedSettings('a')).toBeNull();
      expect(cachedSettings('b')).toEqual(other);
    } finally {
      vi.useRealTimers();
    }
  });
});

describe('prefetchSettings', () => {
  it('reuses a completed hover read without another fetch', async () => {
    const fetcher = vi.fn(ok);
    await prefetchSettings('warm', fetcher);
    expect(await prefetchSettings('warm', fetcher)).toEqual({ kind: 'ok', settings: SETTINGS });
    expect(fetcher).toHaveBeenCalledTimes(1);
  });

  it('clears completed reads on navigation, not only pending requests', async () => {
    await prefetchSettings('old-session', ok);
    abortPrefetches();
    expect(cachedSettings('old-session')).toBeNull();
  });

  it('ignores a late aborted response and preserves the replacement request', async () => {
    let resolveOld!: (response: Response) => void;
    let resolveNew!: (response: Response) => void;
    const old = prefetchSettings('race', () => new Promise((resolve) => { resolveOld = resolve; }));
    await Promise.resolve();
    abortPrefetches();
    const replacement = prefetchSettings('race', () => new Promise((resolve) => { resolveNew = resolve; }));
    await Promise.resolve();
    resolveOld(new Response(JSON.stringify(SETTINGS)));
    expect(await old).toEqual({ kind: 'aborted' });
    expect(cachedSettings('race')).toBeNull();
    const unexpected = vi.fn(ok);
    const concurrent = prefetchSettings('race', unexpected);
    resolveNew(new Response(JSON.stringify(SETTINGS)));
    expect(await replacement).toEqual({ kind: 'ok', settings: SETTINGS });
    expect(await concurrent).toEqual({ kind: 'ok', settings: SETTINGS });
    expect(unexpected).not.toHaveBeenCalled();
  });

  it('prevents an invalidated in-flight read from restoring stale settings after save', async () => {
    let resolve!: (response: Response) => void;
    const pending = prefetchSettings('saved', () => new Promise((done) => { resolve = done; }));
    await Promise.resolve();
    invalidateSettings('saved');
    resolve(new Response(JSON.stringify(SETTINGS)));
    expect(await pending).toEqual({ kind: 'aborted' });
    expect(cachedSettings('saved')).toBeNull();
  });
  it('dedupes concurrent fetches for the same source', async () => {
    let calls = 0;
    const fetcher: Fetcher = () => {
      calls += 1;
      return ok();
    };
    const id = 'source-dedupe';
    const [first, second] = await Promise.all([prefetchSettings(id, fetcher), prefetchSettings(id, fetcher)]);
    expect(first).toEqual({ kind: 'ok', settings: SETTINGS });
    expect(second).toEqual({ kind: 'ok', settings: SETTINGS });
    expect(calls).toBe(1);
  });

  it('returns failed, not ok, when the read fails', async () => {
    expect(await prefetchSettings('source-fail', bad)).toEqual({ kind: 'failed' });
    expect(cachedSettings('source-fail')).toBeNull();
  });

  it('aborts the in-flight read and reports aborted', async () => {
    const pending = prefetchSettings('source-abort', hanging);
    await Promise.resolve(); // let the fetcher start
    abortPrefetches();
    expect(await pending).toEqual({ kind: 'aborted' });
    expect(cachedSettings('source-abort')).toBeNull();
  });
});
