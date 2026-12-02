import { searchCities } from './provider';
import type { City } from './weather';

interface CitySearchContext {
	cancel(): number;
	current(ticket: number): boolean;
	reset(): void;
	setController(controller: AbortController): void;
	setCities(cities: City[]): void;
	setMessage(message: string): void;
	setBusy(busy: boolean): void;
	neutral(): void;
}

export async function searchForCities(query: string, context: CitySearchContext) {
	const ticket = context.cancel();
	context.reset();
	context.setBusy(true);
	const controller = new AbortController();
	context.setController(controller);
	try {
		const results = await searchCities(query, controller.signal);
		if (!context.current(ticket)) return;
		context.setCities(results);
		if (!results.length) context.setMessage('No matching cities. Try a nearby city or another spelling.');
	} catch {
		if (context.current(ticket)) {
			context.neutral();
			context.setMessage('City search is unavailable. Check the city name and try again.');
		}
	} finally {
		if (context.current(ticket)) context.setBusy(false);
	}
}
