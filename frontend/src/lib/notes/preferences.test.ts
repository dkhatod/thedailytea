import { describe, expect, it } from 'vitest';
import { accountAppearance, decodePreferences, defaultView, deviceLayout, deviceStorageKey, legacyAppearance, readDeviceLayout, readView, toPayload } from './preferences';

describe('account appearance and device layout', () => {
	it('sends exactly seven appearance fields, never geometry or note content', () => {
		const view = { ...defaultView(), theme: 'night' as const, marginWidth: 500, body: 'private words' };
		expect(toPayload(accountAppearance(view))).toEqual({ theme: 'night', density: 'comfortable', accent: 'default', font: 'serif', size: 19, width: 'focused', source_mode: false });
		expect(deviceLayout(view)).toEqual({ libraryOpen: null, marginOpen: null, marginWidth: 500, sortBy: null });
	});

	it('round-trips the library sort through the device cache, rejecting anything else', () => {
		expect(readDeviceLayout(JSON.stringify({ sortBy: 'title' })).sortBy).toBe('title');
		expect(readDeviceLayout(JSON.stringify({ sortBy: 'newest' })).sortBy).toBeNull();
		expect(readDeviceLayout(JSON.stringify({ sortBy: 7 })).sortBy).toBeNull();
	});

	it('uses distinct device keys for accounts, with no session token', () => {
		expect(deviceStorageKey('user-one')).not.toBe(deviceStorageKey('user-two'));
		expect(deviceStorageKey('user-one')).toBe('tdt-notebook-device:user-one');
	});

	it('reads only device geometry from the scoped cache', () => {
		expect(readDeviceLayout(JSON.stringify({ ...defaultView(), theme: 'night', marginWidth: 450 }))).toEqual({ libraryOpen: null, marginOpen: null, marginWidth: 450, sortBy: null });
	});

	it('offers only recognisable legacy appearance, without silently adopting it', () => {
		for (const raw of [null, '{', 'null', '[]', '{}', '{"body":"not appearance"}', '{"theme":"unknown"}']) expect(legacyAppearance(raw)).toBeNull();
		expect(legacyAppearance('{"theme":"night","size":900,"body":"unrelated"}')).toEqual({ ...accountAppearance(defaultView()), theme: 'night' });
	});

	it('does not mistake a malformed successful response for saved defaults', () => {
		const response = { user_id: 'own-user', saved: false, preferences: toPayload(accountAppearance(defaultView())) };
		expect(decodePreferences(response)).toEqual({ userId: 'own-user', saved: false, appearance: accountAppearance(defaultView()) });
		for (const bad of [null, {}, { ...response, user_id: '' }, { ...response, saved: 'false' }, { ...response, preferences: {} }, { ...response, preferences: { ...response.preferences, size: 100 } }]) expect(decodePreferences(bad)).toBeNull();
	});
});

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
