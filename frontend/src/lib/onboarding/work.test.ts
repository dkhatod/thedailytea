import { describe, expect, it } from 'vitest';
import { aimFor, RIM_CAP, sceneFor, sceneFrom, workFor, type SourceRun } from './work';

/** A source the worker has not reached yet. */
const fresh: SourceRun = { last_run_status: null, last_run_at: null };
/** A source whose run finished (ok, partial or failed all count as done). */
const done: SourceRun = { last_run_status: 'ok', last_run_at: '2026-10-31T07:00:00Z' };
/** A source the worker is fetching right now (the run row is written first). */
const live: SourceRun = { last_run_status: 'running', last_run_at: '2026-10-31T07:00:00Z' };

describe('workFor: the pour follows the worker, not the clock', () => {
	it('waits on the queue without claiming any progress', () => {
		const work = workFor('pending', [fresh, fresh]);

		expect(work.stage).toBe('queued');
		expect(work.done).toBe(0);
		expect(work.total).toBe(2);
		expect(work.fraction).toBe(0);
		// The cup is never empty to the eye: a queued scene still holds a drop.
		expect(work.target).toBeGreaterThan(0);
		expect(work.target).toBeLessThan(0.1);
	});

	it('counts only finished runs, so an in-flight source is not progress yet', () => {
		const work = workFor('running', [done, live, fresh, fresh]);

		expect(work.stage).toBe('fetching');
		expect(work.done).toBe(1);
		expect(work.fraction).toBe(0.25);
	});

	it('raises the level for every source the worker finishes', () => {
		const one = workFor('running', [done, fresh, fresh, fresh]);
		const three = workFor('running', [done, done, done, fresh]);

		expect(one.stage).toBe('fetching');
		expect(three.stage).toBe('fetching');
		expect(three.target).toBeGreaterThan(one.target);
		// Fetching fills most of the cup but never lands: the edition does that.
		expect(three.target).toBeLessThan(0.7);
	});

	it('treats a failed source as done: the worker moved past it', () => {
		const failed: SourceRun = { last_run_status: 'failed', last_run_at: '2026-10-31T07:00:00Z' };
		expect(workFor('running', [failed, done]).done).toBe(2);
	});

	it('moves to composing once every source has a run', () => {
		const work = workFor('running', [done, done]);

		expect(work.stage).toBe('composing');
		expect(work.headline).toBe('Steeping your first paper');
		// Composing has no honest fraction: the rule must not pretend.
		expect(work.fraction).toBeNull();
		expect(work.target).toBeGreaterThan(0.6);
		expect(work.target).toBeLessThan(0.95);
	});

	it('composes straight away when the paper has no sources at all', () => {
		const work = workFor('running', []);

		expect(work.stage).toBe('composing');
		expect(work.total).toBe(0);
		expect(work.fraction).toBeNull();
	});

	it('reads a source fetched by an earlier attempt as done, never as a lie', () => {
		// A retry re-fetches every source, but a stored run says the pool already
		// holds that reading: the scene says composing, not "0 of 6".
		const work = workFor('running', [done, done, done]);
		expect(work.stage).toBe('composing');
	});

	it('keeps every number it prints a real count', () => {
		const work = workFor('running', [done, fresh, fresh, fresh, fresh, fresh]);

		expect(work.detail).toContain('1 of 6');
		expect(work.detail).not.toContain('%');
	});

	it('says source, not sources, for a single feed', () => {
		const work = workFor('running', [done, fresh]);
		expect(work.detail).toContain('1 of 2 sources');
		expect(workFor('running', [fresh]).detail).toContain('0 of 1 source');
	});
});

describe('aimFor: the count is a floor and the pour never recedes', () => {
	const fetching = workFor('running', [done, fresh, fresh, fresh]);

	it('starts at the count before any creep', () => {
		expect(aimFor(fetching, 0, 0)).toBeCloseTo(fetching.target, 6);
	});

	it('creeps while the worker works, so a wait never looks stalled', () => {
		expect(aimFor(fetching, fetching.target, 30)).toBeGreaterThan(fetching.target);
	});

	it('never sinks when the creep is already ahead of a new notch', () => {
		const composed = workFor('running', [done, done, done, done]);
		const ahead = aimFor(composed, 0.9, 0);
		expect(ahead).toBe(0.9);
	});

	it('stops under the rim until the edition lands', () => {
		const composing = workFor('running', [done, done]);
		expect(aimFor(composing, 0, 600)).toBe(RIM_CAP);
		expect(RIM_CAP).toBeLessThan(1);
		expect(aimFor(workFor('succeeded', [done]), 0, 0)).toBe(1);
	});
});

describe('workFor without a source count', () => {
	it('will not invent a number when the list could not be read', () => {
		const work = workFor('running', null);

		expect(work.stage).toBe('composing');
		expect(work.detail).toBe('Working');
		expect(work.fraction).toBeNull();
		expect(work.detail).not.toMatch(/\d/);
	});
});

describe('sceneFor: every route that builds an edition speaks the same', () => {
	const reader = '/papers/p/editions/4';

	it('pours while the job runs, with the paper\'s own source count', () => {
		const scene = sceneFor('running', [done, fresh, live], reader);
		expect(scene?.phase).toBe('steeping');
		expect(scene?.work).toMatchObject({ stage: 'fetching', done: 1, total: 3 });
		expect(scene?.target).toBeNull();
	});

	it('lands and targets the new edition once the job succeeds', () => {
		const scene = sceneFor('succeeded', [done], reader);
		expect(scene?.phase).toBe('ready');
		expect(scene?.target).toBe(reader);
		expect(scene?.work.target).toBe(1);
	});

	it('leaves the scene away for a failed job, or a success with no edition', () => {
		expect(sceneFor('failed', [], reader)).toBeNull();
		expect(sceneFor('dead', [], reader)).toBeNull();
		expect(sceneFor('succeeded', [], null)).toBeNull();
		expect(sceneFor(null, [], reader)).toBeNull();
	});
});

describe('sceneFrom: the route decides what the scene shows', () => {
	it('has no scene on any other stage', () => {
		expect(sceneFrom({ stage: 'welcome' })).toBeNull();
		expect(sceneFrom({ stage: 'error' })).toBeNull();
		expect(sceneFrom(null)).toBeNull();
	});

	it('reads the steeping payload the load function returns', () => {
		const scene = sceneFrom({
			stage: 'progress',
			jobId: '7',
			reveal: {
				phase: 'steeping',
				work: workFor('running', [done, fresh]),
				target: null
			}
		});

		expect(scene?.phase).toBe('steeping');
		expect(scene?.work.stage).toBe('fetching');
		expect(scene?.target).toBeNull();
	});

	it('carries the reader path so the ready scene can open the paper', () => {
		const scene = sceneFrom({
			stage: 'ready',
			readerPath: '/papers/p/editions/1',
			reveal: {
				phase: 'ready',
				work: workFor('succeeded', []),
				target: '/papers/p/editions/1'
			}
		});

		expect(scene?.phase).toBe('ready');
		expect(scene?.target).toBe('/papers/p/editions/1');
		expect(scene?.work.target).toBe(1);
	});
});
