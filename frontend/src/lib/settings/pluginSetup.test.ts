import { describe, expect, it } from 'vitest';
import { defaultParse, setupInputFor } from './pluginSetup';

const ALL_EVENTS = {
	id: 'all_events',
	config_schema: {
		type: 'object',
		properties: {
			city: { type: 'string', readOnly: true, title: 'City', description: 'The city.' },
			window: { type: 'string', enum: ['all', 'today'], default: 'all', title: 'Window' }
		}
	}
};

describe('the setup card input, per plugin', () => {
	it('reads a pasted allevents link into the city the schema stores', () => {
		const input = setupInputFor(ALL_EVENTS);
		expect(input.field).toBe('city');
		expect(input.parse('https://allevents.in/blacksburg/all?ref=x')).toEqual({
			value: 'blacksburg'
		});
		expect(input.parse('Blacksburg, Virginia')).toEqual({ value: 'blacksburg' });
		expect(input.parse('https://example.com/x')).toHaveProperty('error');
		expect(input.name('winston-salem')).toBe('Winston Salem');
	});

	it('falls back to the schema identity field for an unknown plugin', () => {
		// A second configured plugin needs no entry here and no component edit:
		// the schema's first readOnly property is the identity, slugged plainly.
		const input = setupInputFor({
			id: 'some_plugin',
			config_schema: {
				type: 'object',
				properties: {
					handle: { type: 'string', readOnly: true, title: 'Handle' },
					limit: { type: 'integer', default: 5 }
				}
			}
		});
		expect(input.field).toBe('handle');
		expect(input.label).toBe('Handle');
		expect(input.parse('@Someone')).toEqual({ value: 'someone' });
		expect(input.name('someone')).toBe('Someone');
	});

	it('has a safe default parse that refuses an empty value', () => {
		expect(defaultParse('   ')).toHaveProperty('error');
		expect(defaultParse('/Blacksburg VA')).toEqual({ value: 'blacksburg-va' });
		expect(defaultParse('a'.repeat(64))).toHaveProperty('error');
	});

	it('uses the plugin id as the only key, so plugin order does not matter', () => {
		expect(setupInputFor(ALL_EVENTS).label).toBe('City');
		expect(setupInputFor({ ...ALL_EVENTS, id: 'not_registered' }).label).toBe('City');
	});
});
