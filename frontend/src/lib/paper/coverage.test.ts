import { describe, expect, it } from 'vitest';
import { coverageOf, describeReach, groupSources, sectionTakes, tagReach } from './coverage';
import type { Section } from './layout';

function section(key: string, feed: Section['feed'] = {}): Section {
	return { key, title: key, feed };
}

const tech = { alias: 'platformer', channels: ['Tech'] };
const local = { alias: 'neighbourhood', channels: ['Local', 'Tech'] };
const stray = { alias: 'stray', channels: [] };

describe('coverage', () => {
	it('a section with no feed takes every source, like the composer', () => {
		expect(sectionTakes(section('all', {}), stray)).toBe(true);
		expect(coverageOf([section('all', {})], [tech, stray]).silent).toEqual([]);
	});

	it('routes by channel, whatever the case the reader used', () => {
		expect(sectionTakes(section('t', { tags: ['tech'] }), tech)).toBe(true);
		expect(sectionTakes(section('t', { tags: ['TECH'] }), tech)).toBe(true);
		expect(sectionTakes(section('t', { tags: ['Local'] }), tech)).toBe(false);
	});

	it('routes a pinned alias even when it has no channels', () => {
		expect(sectionTakes(section('s', { aliases: ['stray'] }), stray)).toBe(true);
	});

	it('counts the sources no section selects: they will not print', () => {
		const coverage = coverageOf([section('t', { tags: ['Tech'] })], [tech, local, stray]);
		expect(coverage.routed).toBe(2);
		expect(coverage.silent.map((source) => source.alias)).toEqual(['stray']);
		expect(coverage.sections).toEqual([{ key: 't', title: 't', sources: 2 }]);
	});

	it('names a section that nothing reaches, so the hole is visible', () => {
		const coverage = coverageOf([section('empty', { tags: ['Music'] })], [tech]);
		expect(coverage.sections[0].sources).toBe(0);
		expect(describeReach(coverage.sections[0])).toBe('No source prints here yet.');
		expect(describeReach({ key: 't', title: 't', sources: 1 })).toBe(
			'1 source reaches this section.'
		);
	});
});

describe('the source picker groups', () => {
	const sources = [tech, local, stray, { alias: 'city', channels: ['City'] }];

	it('separates what the tags reach from what the reader pinned', () => {
		const groups = groupSources(section('t', { tags: ['Tech'], aliases: ['stray'] }), sources);
		expect(groups.reached.map((one) => one.alias)).toEqual(['platformer', 'neighbourhood']);
		expect(groups.pinned.map((one) => one.alias)).toEqual(['stray']);
		expect(groups.others.map((one) => one.alias)).toEqual(['city']);
		expect(groups.single).toBe(false);
	});

	it('is one list when the section names no tags: there is no routing to explain', () => {
		const groups = groupSources(section('all', {}), sources);
		expect(groups.pinned).toEqual([]);
		expect(groups.others.map((one) => one.alias)).toEqual(['platformer', 'neighbourhood', 'stray', 'city']);
		expect(groups.single).toBe(true);
	});

	it('keeps a pinned source that a tag also reaches in the reached group', () => {
		const groups = groupSources(
			section('t', { tags: ['Local'], aliases: ['neighbourhood'] }),
			sources
		);
		expect(groups.reached.map((one) => one.alias)).toEqual(['neighbourhood']);
		expect(groups.pinned).toEqual([]);
	});

	it('narrows every group to the search, by name or by channel', () => {
		const byName = groupSources(section('t', { tags: ['Tech'] }), sources, {
			query: 'plat',
			text: (one) => `${one.alias} ${one.channels.join(' ')}`
		});
		expect(byName.reached.map((one) => one.alias)).toEqual(['platformer']);
		// A channel in the query finds the source that carries it, wherever it
		// started out: `city` has no Tech, so the search moves it out of reach.
		const byChannel = groupSources(section('t', { tags: ['Tech'] }), sources, { query: 'city' });
		expect(byChannel.reached).toEqual([]);
		expect(byChannel.others.map((one) => one.alias)).toEqual(['city']);
	});

	it('names the channels that reach the section, so a row can say why', () => {
		expect(tagReach(section('t', { tags: ['tech'] }), local)).toEqual(['Tech']);
		expect(tagReach(section('t', { tags: ['Local'] }), tech)).toEqual([]);
	});
});
