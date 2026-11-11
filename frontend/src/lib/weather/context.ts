import { getContext, setContext } from 'svelte';
import type { WeatherTheme } from './weather';
import type { WeatherLocation } from './weather';
import type { SolarState } from './solar';

export interface HomeWeather {
	theme: WeatherTheme;
		delivering: boolean;
	setSolarLocation?: (location: WeatherLocation | null) => void;
	setSolar?: (solar: SolarState | null) => void;
}

const key = Symbol('home-weather');

export function provideHomeWeather(state: HomeWeather) {
	setContext(key, state);
}

export function homeWeather(): HomeWeather | undefined {
	return getContext<HomeWeather | undefined>(key);
}
