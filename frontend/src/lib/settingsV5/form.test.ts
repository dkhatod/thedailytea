import { describe, expect, it } from 'vitest';
import { changesFrom } from './form';

const formWith = (entries: [string, string][]): FormData => {
	const form = new FormData();
	for (const [key, value] of entries) form.append(key, value);
	return form;
};

describe('the no-JavaScript source form', () => {
	it('reads one desk and treatment change per source', () => {
		const changes = changesFrom(formWith([
			['desk:one', 'news'],
			['treatment:one', 'list'],
			['desk:two', 'auto'],
			['treatment:two', 'always']
		]));
		expect(changes.one).toEqual({ desk: 'news', treatment: 'list_only' });
		expect(changes.two).toEqual({ desk: null, treatment: 'always_feature' });
	});

	it('reads a checked removal and ignores an unchecked one', () => {
		expect(changesFrom(formWith([['remove:one', 'on']])).one.remove).toBe(true);
		expect(changesFrom(formWith([['remove:two', 'off']])).two).toBeUndefined();
	});

	it('refuses a desk or treatment this build does not know', () => {
		const changes = changesFrom(formWith([
			['desk:one', 'not-a-desk'],
			['treatment:one', 'favourite'],
			['other:one', 'ignored']
		]));
		expect(changes).toEqual({});
	});

	it('does not let a source id carry a second separator', () => {
		const changes = changesFrom(formWith([['desk:a:b', 'local']]));
		expect(changes['a:b'].desk).toBe('local');
	});
});
