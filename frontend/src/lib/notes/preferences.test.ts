import { describe, expect, it } from 'vitest';
import { defaultView, readView } from './preferences';

describe('optional notebook appearance', () => {
	it('defaults safely for absent, malformed or unrecognised browser storage', () => {
		for (const raw of [null, '{', 'null', '[]', 'true', '{"font":"comic","size":500,"accent":"url(x)","marginWidth":-1}']) {
			expect(readView(raw)).toEqual(defaultView());
		}
	});

	it('round-trips bounded preferences without carrying unrelated data', () => {
		const view = { ...defaultView(), theme: 'night', accent: 'sage', font: 'sans', size: 22, width: 'full', density: 'compact', sourceMode: true, libraryOpen: false, marginOpen: false, marginWidth: 440 };
		expect(readView(JSON.stringify({ ...view, body: 'Never persist writing here.' }))).toEqual(view);
	});

	it('retains valid fields when another preference is invalid', () => {
		expect(readView('{"theme":"sepia","size":19.5,"width":"full","libraryOpen":"false"}')).toEqual({ ...defaultView(), theme: 'sepia', width: 'full' });
	});
});
