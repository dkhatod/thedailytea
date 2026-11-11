const signalKey = 'dailytea.weather.session-changed';

export interface WeatherIdentitySync {
	publish(): void;
	destroy(): void;
}

/** Send only a random notification, never an identity or a location. */
export function startWeatherIdentitySync(onChange: () => void): WeatherIdentitySync {
	let lastSignal = '';
	let channel: BroadcastChannel | null = null;
	const receive = (signal: unknown) => {
		if (typeof signal !== 'string' || !signal || signal === lastSignal) return;
		lastSignal = signal;
		onChange();
	};
	const onStorage = (event: StorageEvent) => {
		if (event.key === signalKey) receive(event.newValue);
	};
	try {
		channel = new BroadcastChannel(signalKey);
		channel.onmessage = (event) => receive(event.data);
	} catch { /* Storage and visibility remain available where permitted. */ }
	window.addEventListener('storage', onStorage);
	return {
		publish() {
			const signal = `${Date.now()}-${Math.random()}`;
			lastSignal = signal;
			try { channel?.postMessage(signal); } catch { /* Storage is the fallback. */ }
			try { window.localStorage.setItem(signalKey, signal); } catch { /* Visibility also refreshes. */ }
		},
		destroy() {
			channel?.close();
			window.removeEventListener('storage', onStorage);
		}
	};
}
