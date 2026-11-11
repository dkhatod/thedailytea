import { afterEach, describe, expect, it, vi } from 'vitest';
import { startWeatherIdentitySync } from './identity';

describe('weather session notifications', () => {
	afterEach(() => vi.unstubAllGlobals());
	it('notifies other tabs without sending identity or location and cleans up', () => {
		const channels: FakeChannel[] = [];
		const messages: string[] = [];
		class FakeChannel {
			onmessage: ((event: { data: string }) => void) | null = null;
			name: string;
			constructor(name: string) { this.name = name; channels.push(this); }
			postMessage(value: string) {
				messages.push(value);
				for (const channel of channels) if (channel !== this && channel.name === this.name) channel.onmessage?.({ data: value });
			}
			close() { channels.splice(channels.indexOf(this), 1); }
		}
		vi.stubGlobal('BroadcastChannel', FakeChannel);
		vi.stubGlobal('window', { addEventListener: vi.fn(), removeEventListener: vi.fn(), localStorage: { setItem: vi.fn() } });
		const changedA = vi.fn();
		const changedB = vi.fn();
		const a = startWeatherIdentitySync(changedA);
		const b = startWeatherIdentitySync(changedB);
		a.publish();
		expect(changedA).not.toHaveBeenCalled();
		expect(changedB).toHaveBeenCalledOnce();
		expect(messages).toHaveLength(1);
		expect(messages[0]).toMatch(/^\d+-0(?:\.\d+)?$/);
		b.destroy();
		a.publish();
		expect(changedB).toHaveBeenCalledOnce();
		a.destroy();
	});
	it('uses storage notifications when BroadcastChannel is unavailable', () => {
		let listener!: (event: { key: string; newValue: string }) => void;
		const remove = vi.fn();
		const setItem = vi.fn();
		vi.stubGlobal('BroadcastChannel', class { constructor() { throw new Error('unavailable'); } });
		vi.stubGlobal('window', {
			addEventListener: (_: string, callback: typeof listener) => { listener = callback; },
			removeEventListener: remove,
			localStorage: { setItem }
		});
		const changed = vi.fn();
		const sync = startWeatherIdentitySync(changed);
		sync.publish();
		expect(setItem).toHaveBeenCalledOnce();
		listener({ key: 'dailytea.weather.session-changed', newValue: 'other-tab-signal' });
		listener({ key: 'dailytea.weather.session-changed', newValue: 'other-tab-signal' });
		expect(changed).toHaveBeenCalledOnce();
		sync.destroy();
		expect(remove).toHaveBeenCalledOnce();
	});
});
