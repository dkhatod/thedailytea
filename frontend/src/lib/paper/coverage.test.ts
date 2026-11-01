import { describe, expect, it } from 'vitest';
import { coverageOf, describeReach, sectionTakes } from './coverage';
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
		expect(describeReach({ key: 't', title: 't', sources: 1 })).toBe('1 source');
	});
});
