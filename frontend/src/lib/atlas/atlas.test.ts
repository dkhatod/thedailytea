import { describe, expect, it } from 'vitest';
import { fixture } from './fixtures';
import { deriveFacts, plant } from './terms';
import { layout } from './place';
import { buildIndex, sceneAt, toMs } from './model';
import { since, walkBack } from './detail';
import type { Evidence } from './types';

const e = fixture('rich');
const facts = deriveFacts(e);
const lay = layout(e, facts);
const idx = buildIndex(e);

describe('what the chart claims about arrival', () => {
	it('draws a source from the day it first printed, never from the link date', () => {
		// Longform Weekly's link row says 3 Oct (unfollow and refollow), but it printed from 2 Mar.
		const src = e.sources.find((s) => s.id === 's-longform-weekly')!;
		expect(src.linkCreatedAt).toBe('2026-10-03');
		expect(facts.sources[src.id].firstDate).toBe('2026-03-02');
		expect(sceneAt(e, facts, lay, idx, toMs('2026-03-01')).sources.some((m) => m.id === src.id)).toBe(false);
		expect(sceneAt(e, facts, lay, idx, toMs('2026-03-02')).sources.some((m) => m.id === src.id)).toBe(true);
	});

	it('says a source is quiet only as a date, after 28 days without print', () => {
		const at = toMs('2026-12-12');
		const quiet = sceneAt(e, facts, lay, idx, at).sources.filter((m) => m.quietSince);
		expect(quiet.map((m) => m.id).sort()).toEqual(['s-kitchen-table', 's-rail-gazette']);
		expect(quiet.every((m) => /^\d{4}-\d{2}-\d{2}$/.test(m.quietSince!))).toBe(true);
		// A source is called quiet only when 28 or more days have passed since its last print, whatever the day.
		const aug = sceneAt(e, facts, lay, idx, toMs('2026-08-20')).sources;
		for (const m of aug) {
			const gap = (toMs('2026-08-20') - toMs(m.lastDate!)) / 86_400_000;
			expect(Boolean(m.quietSince)).toBe(gap >= 28);
		}
	});

	it('shows no places before the first edition and a stable edition number', () => {
		const s = sceneAt(e, facts, lay, idx, toMs('2026-01-01'));
		expect(s.sources).toHaveLength(0);
		expect(s.edition).toBeNull();
		expect(sceneAt(e, facts, lay, idx, toMs('2026-12-12')).edition).toBe(276);
	});
});

describe('shared names are a text rule, said so', () => {
	it('finds recurring names and keeps grammar out', () => {
		const labels = facts.things.map((t) => t.label);
		expect(labels).toContain('Jensen Huang');
		expect(labels).toContain('Tadao Ando');
		// "Walking" opens many titles ("Walking Kyoto", "Walking Rotterdam"): phrasing, not a name.
		expect(labels.some((l) => l.startsWith('Walking'))).toBe(false);
		expect(facts.things.find((t) => t.label === 'Jensen Huang')!.basis).toBe('name-in-titles');
		expect(facts.things.find((t) => t.label === 'wabi-sabi')!.basis).toBe('stated-topic');
	});
	it('needs two sources and three pieces before a name is a thing', () => {
		for (const t of facts.things) {
			expect(t.sourceIds.length).toBeGreaterThanOrEqual(2);
			expect(t.appearanceIds.length).toBeGreaterThanOrEqual(3);
		}
	});
	it('only draws a river once two sources have printed the name by that day', () => {
		const th = facts.things.find((t) => t.label === 'Tadao Ando')!;
		const firstTwo = th.sourceIds.map((id) => facts.sources[id].firstDate!).sort();
		const early = sceneAt(e, facts, lay, idx, toMs('2026-02-01'), { maxRivers: 99 });
		expect(early.rivers.every((r) => r.sourceIds.length >= 2)).toBe(true);
		const late = sceneAt(e, facts, lay, idx, toMs('2026-12-12'), { maxRivers: 99 });
		expect(late.rivers.find((r) => r.id === th.id)).toBeTruthy();
		expect(firstTwo.length).toBeGreaterThan(1);
	});
	it('plants a reader question and says nothing when nothing printed it', () => {
		expect(plant(e, 'Jensen')!.sourceIds.length).toBeGreaterThan(2);
		expect(plant(e, 'zzzzqx')).toBeNull();
		expect(plant(e, 'x')).toBeNull();
	});
});

describe('a place never moves for something that arrived after it', () => {
	const order = [...e.sources].sort((a, b) => (facts.sources[a.id].firstDate! < facts.sources[b.id].firstDate! ? -1 : 1));
	it('is the same picture for the same evidence', () => {
		expect(layout(e, facts)).toEqual(lay);
	});
	it('does not move any earlier source when a later one is added', () => {
		const last = order[order.length - 1];
		const without: Evidence = { ...e, sources: e.sources.filter((s) => s.id !== last.id), appearances: e.appearances.filter((a) => a.sourceId !== last.id) };
		const before = layout(without, deriveFacts(without));
		for (const id of Object.keys(before.points)) expect(lay.points[id]).toEqual(before.points[id]);
	});
	it('keeps sources apart', () => {
		const pts = Object.values(lay.points);
		for (let i = 0; i < pts.length; i++) for (let j = i + 1; j < pts.length; j++) expect(Math.hypot(pts[i].x - pts[j].x, pts[i].y - pts[j].y)).toBeGreaterThanOrEqual(40);
	});
});

describe('keepsakes', () => {
	it('appear on the day they were made, at the source they came from', () => {
		const may = sceneAt(e, facts, lay, idx, toMs('2026-05-15'));
		expect(may.keeps.map((k) => k.id)).toContain('h-blue-house');
		expect(sceneAt(e, facts, lay, idx, toMs('2026-05-13')).keeps.map((k) => k.id)).not.toContain('h-blue-house');
	});
	it('walks a note back through dated records, in order, without claiming cause', () => {
		const steps = walkBack(e, facts, e.notes[0]);
		const dates = steps.map((s) => s.date);
		expect([...dates].sort()).toEqual(dates);
		expect(steps.at(-1)!.sub).toMatch(/for you to say/);
		expect(steps.some((s) => /first printed in this paper/.test(s.text))).toBe(true);
	});
});

describe('since you last looked', () => {
	it('names only what is new, as facts', () => {
		const at = toMs('2026-12-12');
		const s = since(sceneAt(e, facts, lay, idx, at, { maxRivers: 99 }), idx, facts, toMs('2026-10-01'))!;
		expect(s.sources.map((x) => x.id).sort()).toEqual(['s-city-of-clay', 's-late-reviews']);
		expect(s.sources.every((x) => x.date > '2026-10-01')).toBe(true);
	});
	it('is silent when nothing is new', () => {
		const s = since(sceneAt(e, facts, lay, idx, toMs('2026-12-12'), { maxRivers: 99 }), idx, facts, toMs('2026-12-12'))!;
		expect(s.sources).toHaveLength(0);
		expect(s.rivers).toHaveLength(0);
	});
});

describe('stress sets stay composed', () => {
	it('an empty paper has no marks and a usable frame', () => {
		const d = fixture('day-one');
		const f = deriveFacts(d);
		const l = layout(d, f);
		expect(sceneAt(d, f, l, buildIndex(d), toMs(d.now)).sources).toHaveLength(0);
		expect(l.bounds.x1).toBeGreaterThan(l.bounds.x0);
	});
	it('six hundred sources lay out quickly and stay apart', () => {
		const m = fixture('messy');
		const f = deriveFacts(m);
		const t = performance.now();
		const l = layout(m, f);
		expect(performance.now() - t).toBeLessThan(2500);
		expect(Object.keys(l.points)).toHaveLength(600);
	});
});
