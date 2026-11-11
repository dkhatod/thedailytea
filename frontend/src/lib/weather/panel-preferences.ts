import type { LoadedWeatherPreferences, WeatherPreferenceOwner, WeatherPreferences } from './preferences';

interface PanelPreferenceView {
	reset(resetUnit: boolean): void;
	restore(preferences: LoadedWeatherPreferences, refreshDevice: boolean): void;
	setLoading(loading: boolean): void;
	setMessage(message: string): void;
}

/** Own one panel's session-bound preference lifecycle; the layout owns write ordering. */
export function createPanelPreferences(owner: WeatherPreferenceOwner, view: PanelPreferenceView) {
	let active = false;
	let loaded = false;
	let writeToken = '';
	let saveRevision = 0;
	let generation = 0;
	let unsubscribe: (() => void) | undefined;

	function save(preferences: WeatherPreferences) {
		if (!loaded) return;
		const revision = ++saveRevision;
		const ticket = generation;
		owner.save(preferences, writeToken, (result) => {
			if (!active) return;
			if (ticket !== generation) {
				if (result !== 'saved') view.setMessage('Some earlier weather changes could not be saved.');
				return;
			}
			if (revision !== saveRevision) return;
			if (result === 'session') {
				loaded = false;
				writeToken = '';
				view.reset(false);
				view.setMessage('Your account session changed or expired. Weather changes were not saved. Reload to continue.');
			} else {
				view.setMessage(result === 'saved' ? '' : 'Weather preferences could not be saved to your account. Your changes may not appear on another device.');
			}
		});
	}

	function refresh() {
		const ticket = ++generation;
		++saveRevision;
		loaded = false;
		writeToken = '';
		view.setLoading(true);
		view.reset(true);
		view.setMessage('');
		void owner.load().then((preferences) => {
			if (!active || ticket !== generation) return;
			loaded = true;
			writeToken = preferences.writeToken;
			const refreshDevice = preferences.location !== null && preferences.mode === 'device' && owner.claimDeviceRefresh(writeToken);
			view.restore(preferences, refreshDevice);
		}).catch(() => {
			if (active && ticket === generation) view.setMessage('Account weather preferences could not be loaded. Changes are for this visit only. Reload to try again.');
		}).finally(() => { if (active && ticket === generation) view.setLoading(false); });
	}

	return {
		save,
		claimDeviceRefresh() { if (loaded) owner.claimDeviceRefresh(writeToken); },
		start() { active = true; unsubscribe = owner.subscribe(refresh); refresh(); },
		destroy() { active = false; ++generation; unsubscribe?.(); }
	};
}
