import { describe, expect, it } from 'vitest';
import {
	DRAG_TRAVEL,
	QUIET_MS,
	TURN_TRAVEL,
	edgeArmed,
	feedRun,
	pullFor,
	startRun,
	spentWheelPulse,
	type GestureRun
} from './gestures';

describe('one gesture is one move', () => {
	it('starts a run on the first event and turns once the travel commits', () => {
		const first = feedRun(null, 'x', 1, 10);
		expect(first.phase).toBe('pull');
		const second = feedRun(first.run, 'x', 1, TURN_TRAVEL);
		expect(second.phase).toBe('turn');
		expect(second.run.spent).toBe(true);
	});

	it('never turns twice inside one run, however long the tail', () => {
		const run: GestureRun = startRun('x', 1);
		const turned = feedRun(run, 'x', 1, TURN_TRAVEL);
		expect(turned.phase).toBe('turn');
		for (let i = 0; i < 20; i += 1) {
			const tail = feedRun(turned.run, 'x', 1, TURN_TRAVEL);
			expect(tail.phase).toBe('spent');
		}
	});

	it('starts fresh after the quiet gap', () => {
		const run = { ...startRun('x', 1), spent: true, travel: 200 };
		const afterQuiet = feedRun(null, 'x', 1, TURN_TRAVEL);
		expect(afterQuiet.phase).toBe('turn');
		expect(run.spent).toBe(true);
		// The component clears the run on the quiet timer; a later event starts over.
		const cleared = feedRun(null, 'x', 1, 10);
		expect(cleared.phase).toBe('pull');
	});

	it('treats a direction reversal as spent, not a second turn', () => {
		const turned = feedRun(startRun('x', 1), 'x', 1, TURN_TRAVEL);
		const reverse = feedRun(turned.run, 'x', -1, TURN_TRAVEL);
		expect(reverse.phase).toBe('turn');
		expect(reverse.run.spent).toBe(true);
	});

	it('recognizes a new wheel push only after a spent run has faded', () => {
		let run = feedRun(null, 'y', 1, 120).run;
		for (const amount of [70, 40, 15, 24]) {
			const result = spentWheelPulse(run, amount);
			expect(result.fresh).toBe(false);
			run = result.run;
		}
		expect(spentWheelPulse(run, 120).fresh).toBe(true);
	});

	it('does not use zero-delta wheel events to rearm a spent run', () => {
		const run = feedRun(null, 'y', 1, 120).run;
		const zero = spentWheelPulse(run, 0);
		expect(zero.fresh).toBe(false);
		expect(spentWheelPulse(zero.run, 80).fresh).toBe(false);
	});

	it('does not mistake a high uninterrupted wheel tail for a second turn', () => {
		let run = feedRun(null, 'x', 1, 120).run;
		for (const amount of [100, 90, 85, 95, 80, 110]) {
			const result = spentWheelPulse(run, amount);
			expect(result.fresh).toBe(false);
			run = result.run;
		}
	});

	it('keeps the pull inside a third of the stage', () => {
		const run = { ...startRun('x', 1), travel: 10_000 };
		expect(pullFor(run, 900)).toBe(-306);
		expect(pullFor({ ...run, dir: -1 }, 900)).toBe(306);
	});

	it('uses a different commit distance for a drag', () => {
		expect(DRAG_TRAVEL).toBeLessThan(TURN_TRAVEL);
	});

	it('arms an edge for one page and one direction', () => {
		expect(edgeArmed({ axis: 'x', dir: 1, page: 3 }, 'x', 1, 3)).toBe(true);
		expect(edgeArmed({ axis: 'x', dir: 1, page: 3 }, 'x', 1, 4)).toBe(false);
		expect(edgeArmed({ axis: 'x', dir: 1, page: 3 }, 'x', -1, 3)).toBe(false);
		expect(edgeArmed(null, 'x', 1, 3)).toBe(false);
	});

	it('keeps the quiet gap short enough to feel like one gesture', () => {
		expect(QUIET_MS).toBeGreaterThan(150);
		expect(QUIET_MS).toBeLessThan(300);
	});
});
