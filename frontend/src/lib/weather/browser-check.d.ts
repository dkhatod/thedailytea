// Window hooks installed by the standalone in-memory browser-check bundle only.
export {};
declare global {
	interface Window {
		themes: import('./weather').WeatherTheme[];
		removePanel: () => Promise<void>;
	}
}
