import { reverseLocation } from './provider';
import { locationRecord, type WeatherLocation } from './weather';

interface DeviceLocationContext {
	cancel(): number;
	neutral(): void;
	reset(): void;
	current(ticket: number): boolean;
	getPlace(): WeatherLocation | null;
	select(location: WeatherLocation, remember: boolean, mode?: 'device'): Promise<void>;
	setMessage(message: string): void;
	setBusy(): void;
	setTimer(timer: ReturnType<typeof setTimeout>): void;
	clearTimer(): void;
	getGeneration(): number;
	setReverseController(controller: AbortController): void;
	updateLabel(label: string, location: WeatherLocation): void;
}

export function locateDevice(context: DeviceLocationContext, restore = false) {
	const ticket = context.cancel();
	context.neutral();
	context.reset();
	const fallback = context.getPlace();
	const fail = () => {
		if (!context.current(ticket)) return;
		if (restore && fallback) {
			void context.select(fallback, false);
			context.setMessage('Location was not available or permission was denied. Showing your saved location instead.');
		} else {
			context.cancel();
			context.setMessage('Location was not available or permission was denied. Search for a city instead.');
		}
	};
	if (!navigator.geolocation) { fail(); return; }
	context.setBusy();

	context.setTimer(setTimeout(fail, 12000));
	try {
		navigator.geolocation.getCurrentPosition(position => {
			if (!context.current(ticket)) return;
			context.clearTimer();
			try {
				const location = locationRecord('Your selected area', position.coords.latitude, position.coords.longitude);
				void context.select(location, true, 'device');
				const selected = context.getGeneration();
				const controller = new AbortController();
				context.setReverseController(controller);
				void reverseLocation(location, controller.signal).then((label) => {
					if (!context.current(selected) || !label || !context.getPlace()) return;
					context.updateLabel(label, location);
				}).catch(() => { /* Weather remains usable without a place name. */ });
			} catch { fail(); }
		}, fail, { enableHighAccuracy: true, maximumAge: 0, timeout: 10000 });
	} catch { fail(); }
}
