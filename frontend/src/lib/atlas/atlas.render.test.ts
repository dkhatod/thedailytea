import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import AtlasChart from './AtlasChart.svelte';
import AtlasSlip from './AtlasSlip.svelte';
import { fixture } from './fixtures';
import { buildIndex, sceneAt, toMs } from './model';
import { layout } from './place';
import { deriveFacts } from './terms';

function chart(name: 'rich' | 'day-one' | 'first', at?: string) {
	const e = fixture(name);
	const facts = deriveFacts(e);
	const lay = layout(e, facts);
	const idx = buildIndex(e);
	const when = at ? toMs(at) : toMs(e.now);
	const scene = sceneAt(e, facts, lay, idx, when, { maxRivers: 3 });
	return { e, facts, lay, idx, scene, when };
}

describe('the atlas chart', () => {
	it('draws places by name, with the quiet ones as a date and nothing else', () => {
		const c = chart('rich');
		const html = render(AtlasChart, { props: { evidence: c.e, facts: c.facts, lay: c.lay, scene: c.scene, at: c.when, night: false, lens: 'print', selected: null, onselect: () => {}, ghosts: true } }).body;
		expect(html).toContain('Field Notes');
		expect(html).toContain('Frame by Frame');
		expect(html).toMatch(/not printed since \d+ \w+/);
		expect(html).toContain('suggested, simulated');
		expect(html).not.toMatch(/followed since|following since|streak|score/i);
	});

	it('is composed on the first day and when nothing has printed', () => {
		for (const name of ['first', 'day-one'] as const) {
			const c = chart(name);
			const html = render(AtlasChart, { props: { evidence: c.e, facts: c.facts, lay: c.lay, scene: c.scene, at: c.when, night: false, lens: 'print', selected: null, onselect: () => {}, ghosts: true } }).body;
			expect(html).toContain('<svg');
			expect(html).toContain(c.e.paper.name);
		}
	});

	it('explains an empty chart and hides the loading-like steam only when there are places', () => {
		const empty = chart('day-one');
		const emptyHtml = render(AtlasChart, { props: { evidence: empty.e, facts: empty.facts, lay: empty.lay, scene: empty.scene, at: empty.when, night: false, lens: 'print', selected: null, onselect: () => {}, ghosts: true } }).body;
		expect(emptyHtml).toContain('No places to chart yet');
		expect(emptyHtml).not.toContain('class="steam');
		const early = chart('rich', '2026-01-01');
		const earlyHtml = render(AtlasChart, { props: { evidence: early.e, facts: early.facts, lay: early.lay, scene: early.scene, at: early.when, night: false, lens: 'print', selected: null, onselect: () => {}, ghosts: true } }).body;
		expect(earlyHtml).toContain('Nothing has printed yet');
		expect(earlyHtml).toContain('Move the timeline forward');
		expect(earlyHtml).not.toContain('class="steam');
		const rich = chart('rich');
		const richHtml = render(AtlasChart, { props: { evidence: rich.e, facts: rich.facts, lay: rich.lay, scene: rich.scene, at: rich.when, night: false, lens: 'print', selected: null, onselect: () => {}, ghosts: true } }).body;
		expect(richHtml).toContain('class="steam');
		expect(richHtml).not.toContain('No places to chart yet');
	});

	it('shows nothing that had not yet printed on an earlier day', () => {
		const c = chart('rich', '2026-02-01');
		const html = render(AtlasChart, { props: { evidence: c.e, facts: c.facts, lay: c.lay, scene: c.scene, at: c.when, night: false, lens: 'print', selected: null, onselect: () => {}, ghosts: false } }).body;
		expect(html).toContain('Wire Tech');
		expect(html).not.toContain('Quiet Houses Journal');
	});
});

describe('the evidence slip', () => {
	it('explains a source from dated records and says its filing is as of now', () => {
		const c = chart('rich');
		const html = render(AtlasSlip, { props: { slug: 'field-notes', evidence: c.e, facts: c.facts, idx: c.idx, lay: c.lay, scene: c.scene, rivers: c.scene.rivers, selected: { kind: 'source', id: 's-quiet-houses' }, onselect: () => {}, onat: () => {}, since: null, night: false } }).body;
		expect(html).toContain('Quiet Houses Journal');
		expect(html).toContain('Shelved under Quiet houses now.');
		expect(html).toContain('First printed');
		expect(html).toContain('9 Jun 2026');
		expect(html).toContain('/papers/field-notes/editions/');
	});

	it('says a shared name proves nothing about people or stories', () => {
		const c = chart('rich');
		const full = sceneAt(c.e, c.facts, c.lay, c.idx, c.when, { maxRivers: 99 });
		const th = c.facts.things.find((t) => t.label === 'Tadao Ando')!;
		const html = render(AtlasSlip, { props: { slug: 'field-notes', evidence: c.e, facts: c.facts, idx: c.idx, lay: c.lay, scene: full, rivers: full.rivers, selected: { kind: 'river', id: th.id }, onselect: () => {}, onat: () => {}, since: null, night: false } }).body;
		expect(html).toContain('Tadao Ando');
		expect(html).toContain('is not proof of the same story, person or influence');
	});
});
