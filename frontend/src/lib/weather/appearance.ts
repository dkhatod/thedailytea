import { getContext, setContext } from 'svelte';
import type { TimePreference } from './solar';

export interface AppearanceState {
	value: TimePreference;
	ready: boolean;
	busy: boolean;
	error: string;
	candidate: TimePreference | null;
}

export interface AppearanceOwner {
	state: AppearanceState;
	start(): Promise<void>;
	refresh(): Promise<void>;
	select(value: TimePreference): void;
	migrate(importChoice: boolean): Promise<void>;
	destroy(): void;
}

const contextKey = Symbol('appearance');
export function provideAppearance(owner: AppearanceOwner) { setContext(contextKey, owner); }
export function appearance(): AppearanceOwner | undefined { return getContext<AppearanceOwner | undefined>(contextKey); }

const legacyKey = 'dailytea-time-preference';
const deviceCacheKey = 'dailytea-appearance-last-v1';
const cacheKey = (id: string) => `dailytea-appearance-v1:${id}`;
function valid(value: unknown): value is TimePreference { return value === 'auto' || value === 'day' || value === 'night'; }
interface Snapshot { user_id: string; write_token?: string; saved: boolean; preferences: { time_preference: TimePreference } }
function snapshot(value: unknown): Snapshot {
	const data = value as Snapshot | null;
	if (!data || typeof data.user_id !== 'string' || !data.user_id || typeof data.saved !== 'boolean' || !data.preferences || !valid(data.preferences.time_preference)) throw new Error('invalid response');
	return data;
}

export function createAppearanceOwner(state: AppearanceState, apply: (value: TimePreference) => void, fetcher: typeof fetch = fetch): AppearanceOwner {
	let id: string | null = null;
	let writeToken: string | null = null;
	let confirmed: TimePreference = 'auto';
	let desired: TimePreference | null = null;
	let generation = 0;

	let accountEpoch = 0;
	let disposed = false;
	let writing = false;
	let refreshNeeded = false;
	let channel: BroadcastChannel | null = null;
	const storage = () => window.localStorage;
	function show(value: TimePreference) { state.value = value; apply(value); }
	function readLegacy(): TimePreference | null {
		try { const value = storage().getItem(legacyKey); return valid(value) ? value : null; } catch { return null; }
	}
	function readDeviceCache(): TimePreference | null {
		try {
			const cached: unknown = JSON.parse(storage().getItem(deviceCacheKey) ?? 'null');
			if (cached && typeof cached === 'object' && 'version' in cached && cached.version === 1 && 'value' in cached && valid(cached.value)) return cached.value;
		} catch { /* Optional cache. */ }
		return null;
	}
	function cache(value: TimePreference) {
		try {
			if (id) {
				const encoded = JSON.stringify({ version: 1, value });
				storage().setItem(cacheKey(id), encoded);
				storage().setItem(deviceCacheKey, encoded);
			}
		} catch { /* Optional cache. */ }
	}
	function notify() { try { channel?.postMessage(id); if (id) storage().setItem(`${cacheKey(id)}:changed`, crypto.randomUUID()); } catch { /* Optional cross-tab signal. */ } }
	async function request(method: 'GET' | 'PUT', value?: TimePreference, createOnly = false): Promise<Snapshot> {
		if (method === 'PUT' && !writeToken) throw new Error('unavailable');
		const response = await fetcher('/api/appearance/prefs', method === 'GET' ? { cache: 'no-store' } : {
			method, headers: { 'content-type': 'application/json', 'x-appearance-token': writeToken!, ...(createOnly ? { 'if-none-match': '*' } : {}) }, body: JSON.stringify({ time_preference: value })
		});
		if (!response.ok) {
			await response.arrayBuffer().catch(() => {});
			throw new Error(response.status === 401 ? 'session' : response.status === 409 ? 'session_changed' : response.status === 412 ? 'precondition' : 'unavailable');
		}
		const data = snapshot(await response.json());
		if (method === 'GET' && (typeof data.write_token !== 'string' || !data.write_token)) throw new Error('invalid response');
		return data;
	}
	function accept(data: Snapshot) {
		if (id !== data.user_id) {
			id = data.user_id; writeToken = null; ++accountEpoch; desired = null; state.candidate = null;
		}
		if (data.write_token) writeToken = data.write_token;
		confirmed = data.preferences.time_preference;
		cache(confirmed);
		if (desired === null) show(confirmed);
		state.candidate = data.saved ? null : readLegacy();
		state.ready = !refreshNeeded;
	}
	async function refresh(preserveError = false) {
		if (disposed) return;
		state.ready = false;
		if (writing) { refreshNeeded = true; return; }
		const token = ++generation;
		try {
			const data = await request('GET');
			if (disposed || token !== generation) return;
			accept(data); if (!preserveError) state.error = '';
		} catch (error) {
			if (disposed || token !== generation) return;
			state.ready = false;
			if (error instanceof Error && error.message === 'session') { ++accountEpoch; id = null; writeToken = null; confirmed = 'auto'; desired = null; state.candidate = null; show(readDeviceCache() ?? readLegacy() ?? 'auto'); }
			else if (!id) show(readDeviceCache() ?? readLegacy() ?? 'auto');
			const message = error instanceof Error && error.message === 'session' ? 'Your session expired. Sign in again.' : 'Could not load account appearance. Try again.';
			state.error = preserveError && state.error ? `${state.error} ${message}` : message;
		}
	}
	async function start() {
		if (disposed) return;
		channel?.close();
		try { channel = new BroadcastChannel('dailytea-appearance'); channel.onmessage = (event) => { if (event.data === id) void refresh(); }; } catch { /* Storage and focus also trigger refresh. */ }
		await refresh();
	}
	async function sessionChanged() {
		desired = null; writeToken = null; state.ready = false; state.candidate = null;
		show(confirmed);
		try {
			const data = await request('GET');
			if (!disposed && !refreshNeeded) accept(data);
		} catch { /* Keep the confirmed device choice and disable writes until reload succeeds. */ }
		if (!disposed) state.error = 'Your session changed — your choice wasn’t saved.';
	}
	async function flush() {
		if (writing || disposed) return;
		writing = true; state.busy = true; ++generation;
		const epoch = accountEpoch;
		let preserveRefreshError = false;
		while (desired !== null && !disposed && epoch === accountEpoch) {
			const value = desired;
			try {
				const result = await request('PUT', value);
				if (disposed || epoch !== accountEpoch) break;
				const changed = result.user_id !== id;
				if (changed) { accept(result); state.error = ''; notify(); break; }
				confirmed = result.preferences.time_preference; cache(confirmed); notify();
				if (desired === value) { desired = null; show(confirmed); state.candidate = null; state.error = ''; }
			} catch (error) {
				if (disposed || epoch !== accountEpoch) break;
				if (error instanceof Error && error.message === 'session_changed') { preserveRefreshError = true; await sessionChanged(); break; }
				if (desired === value) {
					desired = null;
					state.error = 'Could not save appearance. Check your connection and try again.';
					preserveRefreshError = true;
					if (refreshNeeded) break;
					try {
						const result = await request('GET');
						if (disposed || epoch !== accountEpoch || refreshNeeded) break;
						accept(result);
					} catch {
						if (disposed || epoch !== accountEpoch) break;
						if (desired === null) { show(confirmed); state.ready = false; }
					}
					if (desired === null) state.error = 'Could not save appearance. Check your connection and try again.';
				}
			}
		}
		writing = false; state.busy = false;
		if (!disposed && desired !== null) await flush();
		else if (refreshNeeded && !disposed) { refreshNeeded = false; await refresh(preserveRefreshError); }
	}
	function select(value: TimePreference) {
		if (!state.ready || !valid(value) || disposed) return;
		desired = value; state.error = ''; show(value); void flush();
	}
	async function migrate(importChoice: boolean) {
		if (!state.ready || writing || state.candidate === null || disposed) return;
		const candidate = state.candidate;
		writing = true; state.busy = true; ++generation;
		const epoch = accountEpoch;
		let sessionConflict = false;
		try {
			const current = await request('GET');
			if (disposed || epoch !== accountEpoch) return;
			if (current.user_id !== id || current.saved) { accept(current); return; }
			writeToken = current.write_token!;
			const result = await request('PUT', importChoice ? candidate : 'auto', true);
			if (disposed || epoch !== accountEpoch) return;
			const changed = result.user_id !== id;
			accept(result); notify();
			if (changed) return;
			try { storage().removeItem(legacyKey); } catch { /* The account row prevents another offer. */ }
			state.candidate = null; state.error = '';
		} catch (error) {
			if (!disposed && epoch === accountEpoch) {
				if (error instanceof Error && error.message === 'session_changed') {
					sessionConflict = true;
					await sessionChanged();
				} else if (error instanceof Error && error.message === 'precondition') {
					try {
						const current = await request('GET');
						if (!disposed && epoch === accountEpoch) { accept(current); state.error = ''; }
					} catch {
						if (!disposed && epoch === accountEpoch) state.error = 'Could not load account appearance. Try again.';
					}
				} else state.error = 'Could not save your choice. Try again.';
			}
		} finally {
			writing = false; state.busy = false;
			if (!disposed && desired !== null) void flush();
			else if (refreshNeeded && !disposed) { refreshNeeded = false; void refresh(sessionConflict); }
		}
	}
	function onStorage(event: StorageEvent) { if (id && event.key === `${cacheKey(id)}:changed`) void refresh(); }
	function onVisibility() { if (document.visibilityState === 'visible') void start(); }
	if (typeof window !== 'undefined') {
		const initial = readDeviceCache();
		if (initial !== null) show(initial);
		window.addEventListener('storage', onStorage);
		document.addEventListener('visibilitychange', onVisibility);
	}
	return { state, start, refresh: async () => { if (id) await refresh(); else await start(); }, select, migrate, destroy() { disposed = true; ++generation; channel?.close(); if (typeof window !== 'undefined') { window.removeEventListener('storage', onStorage); document.removeEventListener('visibilitychange', onVisibility); } } };
}
