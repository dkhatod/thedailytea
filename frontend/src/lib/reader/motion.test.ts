import { describe, expect, it } from 'vitest';
import {
	FLIGHT_END_MS,
	MOTION,
	MOVE_END_MS,
	MOVE_EASE,
	SLIDE_END_MS,
	motionCss,
	prefersStill
} from './motion';

describe('the motion contract', () => {
	it('outlives every CSS beat with its JS flag', () => {
		// A flag cleared before its transition ends cuts the last frame.
		expect(MOVE_END_MS).toBeGreaterThan(MOTION.move);
		expect(SLIDE_END_MS).toBeGreaterThan(MOTION.slide);
		expect(FLIGHT_END_MS).toBeGreaterThan(MOTION.flight);
	});

	it('emits every beat as a custom property, so no component repeats one', () => {
		const css = motionCss();
		expect(css).toContain(`--motion-ease: ${MOVE_EASE}`);
		expect(css).toContain(`--motion-move: ${MOTION.move}ms`);
		expect(css).toContain(`--motion-slide: ${MOTION.slide}ms`);
		expect(css).toContain(`--motion-flight: ${MOTION.flight}ms`);
		expect(css).toContain(`--motion-fade: ${MOTION.fade}ms`);
	});

	it('keeps the desk glide and the camera on the same beat', () => {
		// The glide has no number of its own: it reads --motion-move. This is a
		// guard on the contract, not on a component.
		expect(motionCss()).not.toMatch(/--motion-glide/);
	});

	it('reads stillness from the saved setting as well as the system', () => {
		expect(prefersStill('reduce', { matches: false })).toBe(true);
		expect(prefersStill('auto', { matches: true })).toBe(true);
		expect(prefersStill('auto', { matches: false })).toBe(false);
	});
});
