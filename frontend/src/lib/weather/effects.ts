import type { WeatherTheme } from './weather';

export const slots = (count: number) => Array.from({ length: count }, (_, index) => index);
export const spread = (index: number, seed: number) => ((index + 1) * seed % 997) / 997;

export const cloudCounts: Partial<Record<WeatherTheme, number>> = { cloudy: 5, rain: 5, thunder: 6, wind: 3 };
export const particleCounts: Partial<Record<WeatherTheme, number>> = { rain: 80, thunder: 140, snow: 60, blizzard: 170 };
export const cloudyThemes: WeatherTheme[] = ['cloudy', 'rain', 'thunder', 'wind'];
export const wetThemes: WeatherTheme[] = ['rain', 'thunder'];
export const snowyThemes: WeatherTheme[] = ['snow', 'blizzard'];
