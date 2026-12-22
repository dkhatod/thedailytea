import { getContext, setContext } from 'svelte';
import type { TemperatureUnit, Weather, WeatherLocation, WeatherTheme } from './weather';
import type { SolarState } from './solar';
import { createPreferenceOwner, type WeatherPreferenceOwner } from './preferences';

export interface WeatherPanelProps {
	onweather?: (theme: WeatherTheme) => void;
	onobservation?: (observation: { weather: Weather; place: WeatherLocation } | null) => void;
	onunit?: (unit: TemperatureUnit) => void;
	onlocation?: (location: WeatherLocation | null) => void;
	fetchweather?: (location: WeatherLocation, signal: AbortSignal) => Promise<Weather>;
}

export interface HomeWeather {
	theme: WeatherTheme;
		delivering: boolean;
	preferences?: WeatherPreferenceOwner;
	suspendWeather?: () => void;
	verifyWeatherIdentity?: (userId: string, writeToken: string) => void;
	setSolarLocation?: (location: WeatherLocation | null) => void;
	setSolar?: (solar: SolarState | null) => void;
	getWeather?: (location: WeatherLocation, signal: AbortSignal) => Promise<Weather>;
}

export function isWeatherPage(pathname: string, routeId: string | null): boolean {
	return (
		['/home', '/archive', '/profile', '/sources'].includes(pathname) ||
		routeId === '/papers/[slug]/sources'
	);
}

const key = Symbol('home-weather');

export function provideHomeWeather(state: HomeWeather) {
	state.preferences = createPreferenceOwner();
	setContext(key, state);
}

export function homeWeather(): HomeWeather | undefined {
	return getContext<HomeWeather | undefined>(key);
}
