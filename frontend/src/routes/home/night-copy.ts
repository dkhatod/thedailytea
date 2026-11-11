import type { WeatherTheme } from '../../lib/weather/weather';

// Weather themes are decorative, not official hazard alerts.
export const nightCopy: Record<WeatherTheme, { greeting: string; delivery: string }> = {
	neutral: { greeting: 'A little quiet by lamplight.', delivery: 'Lamp on, paper delivered.' },
	clear: { greeting: 'Clear night — the stars are out.', delivery: 'Evening edition — delivered by moonlight.' },
	heat: { greeting: 'A warm night — keep the paper close.', delivery: 'A warm night, a cold drink, a fresh paper.' },
	cloudy: { greeting: 'Overcast tonight — a cozy one for the lamp.', delivery: 'Overcast and late, but right on time.' },
	rain: { greeting: 'Rain on the window — a good evening to read.', delivery: 'A wet night ride. The paper stayed dry.' },
	thunder: { greeting: 'Thunder rolling in — the lamp’s on and the paper’s dry.', delivery: 'Turns out the sharks work nights too.' },
	snow: { greeting: 'Snow falling in the lamplight — put the kettle on.', delivery: 'A quiet, snowy night delivery.' },
	blizzard: { greeting: 'Snow and wind outside — settle in by the lamp.', delivery: 'Plowing through the night so you don’t have to.' },
	fog: { greeting: 'Fog out there — a night for lamplight.', delivery: 'Fog, darkness, a goose — headlamp on.' },
	wind: { greeting: 'Windy night — hold on to the pages.', delivery: 'The wind took the rider’s cap — and nearly the paper.' }
};
