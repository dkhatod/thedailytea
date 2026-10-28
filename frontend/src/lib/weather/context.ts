import { getContext, setContext } from 'svelte';
import type { WeatherTheme } from './weather';

export interface HomeWeather {
	theme: WeatherTheme;
		delivering: boolean;
}

const key = Symbol('home-weather');

export function provideHomeWeather(state: HomeWeather) {
	setContext(key, state);
}

export function homeWeather(): HomeWeather | undefined {
	return getContext<HomeWeather | undefined>(key);
}
