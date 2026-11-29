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

	it('reads an AniList profile link or username into the stored user', () => {
		const input = setupInputFor({
			id: 'anilist',
			config_schema: {
				type: 'object',
				properties: { username: { type: 'string', readOnly: true, title: 'AniList user' } }
			}
		});
		expect(input.field).toBe('username');
		expect(input.parse('https://anilist.co/user/Reader')).toEqual({ value: 'reader' });
		expect(input.parse('reader')).toEqual({ value: 'reader' });
		expect(input.parse('https://example.com')).toHaveProperty('error');
		expect(input.name('reader')).toBe('AniList · reader');
		// A private profile fails the add check as unsupported_source: say why.
		expect(input.messages?.unsupported_source).toMatch(/public on AniList/);
	});

	it('reads a Google News topic or search words into the feed the plugin stores', () => {
		const input = setupInputFor({
			id: 'google_news',
			config_schema: {
				type: 'object',
				properties: { feed: { type: 'string', readOnly: true, title: 'Topic or search' } }
			}
		});
		expect(input.field).toBe('feed');
		expect(input.parse('Science')).toEqual({ value: 'topic:SCIENCE' });
		expect(input.parse('climate change')).toEqual({ value: 'search:climate change' });
		expect(input.name('search:climate change')).toBe('Google News · climate change');
	});

	it('reads any YouTube link into the address the plugin stores', () => {
		const input = setupInputFor({
			id: 'youtube',
			config_schema: {
				type: 'object',
				properties: { url: { type: 'string', readOnly: true, title: 'Channel' } }
			}
		});
		expect(input.field).toBe('url');
		expect(input.parse('https://youtu.be/g6Die8gVFn0')).toEqual({
			value: 'https://www.youtube.com/watch?v=g6Die8gVFn0'
		});
		expect(input.parse('@MKBHD')).toEqual({ value: 'https://www.youtube.com/@mkbhd' });
		expect(input.parse('https://example.com')).toHaveProperty('error');
		expect(input.name('https://www.youtube.com/@mkbhd')).toBe('@mkbhd');
		// A feed outage no longer refuses the add (the source is kept, ADR-0046).
		expect(input.messages?.source_unreachable).toBe('YouTube did not answer. Try again in a while.');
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
