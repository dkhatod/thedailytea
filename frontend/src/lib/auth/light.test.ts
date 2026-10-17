import { describe, expect, it } from 'vitest';
import { KEYFRAMES, LAMP_COLOR, isNight, sampleKF, targets } from './light';

/** The 12 shader channels flattened out of one keyframe row. */
function flat(kf: (number | number[])[]): number[] {
	const out: number[] = [kf[1] as number];
	out.push(...(kf[2] as number[]), ...(kf[3] as number[]), ...(kf[4] as number[]));
	out.push(kf[5] as number, kf[6] as number, kf[7] as number);
	return out;
}

describe('sampleKF', () => {
	it('returns the keyframe values at keyframe hours', () => {
		for (const kf of KEYFRAMES) {
			const got = sampleKF(kf[0] as number);
			const want = flat(kf);
			for (let c = 0; c < want.length; c += 1) {
				// t lands at 1.0000000000000002 for endpoint keyframes; allow FP slack.
				expect(got[c]).toBeCloseTo(want[c], 12);
			}
		}
	});

	it('midpoints are the smooth blend of the neighbouring keyframes', () => {
		// smoothstep(0.5) === 0.5, so at the midpoint each channel is the
		// average of the endpoints.
		for (let i = 0; i < KEYFRAMES.length - 1; i += 1) {
			const a = flat(KEYFRAMES[i]);
			const b = flat(KEYFRAMES[i + 1]);
			const mid = ((KEYFRAMES[i][0] as number) + (KEYFRAMES[i + 1][0] as number)) / 2;
			const got = sampleKF(mid);
			// ULPs differ between x + (y-x)*0.5 and (x+y)/2, so compare with tolerance.
			for (let c = 0; c < a.length; c += 1) {
				expect(got[c]).toBeCloseTo((a[c] + b[c]) / 2, 12);
			}
		}
	});

	it('is continuous across keyframe boundaries', () => {
		for (let i = 1; i < KEYFRAMES.length - 1; i += 1) {
			const h = KEYFRAMES[i][0] as number;
			const before = sampleKF(h - 1e-6);
			const at = sampleKF(h);
			const after = sampleKF(h + 1e-6);
			for (let c = 0; c < before.length; c += 1) {
				expect(Math.abs(before[c] - at[c])).toBeLessThan(1e-2);
				expect(Math.abs(at[c] - after[c])).toBeLessThan(1e-2);
			}
		}
	});

	it('clamps hours outside the day to the day endpoints', () => {
		expect(sampleKF(-5)).toStrictEqual(sampleKF(0));
		expect(sampleKF(31)).toStrictEqual(sampleKF(24));
	});

	it('is dark at midnight and bright at noon', () => {
		expect(sampleKF(0)[0]).toBeGreaterThan(0.9);
		expect(sampleKF(12.5)[0]).toBeLessThan(0.05);
	});
});

describe('targets', () => {
	it('returns the 15 uniform channels the shaders expect', () => {
		const t = targets(12.5);
		expect(t).toHaveLength(15);
		expect([t[12], t[13], t[14]]).toStrictEqual(LAMP_COLOR);
	});

	it('clamps darkness to at most 1', () => {
		for (const h of [0, 3, 23]) {
			expect(targets(h)[0]).toBeLessThanOrEqual(1);
		}
	});

	it('turns the sun off at night and the lamp on', () => {
		const night = targets(0);
		expect(night[9]).toBeCloseTo(0);
		expect(night[11]).toBeGreaterThan(0.9);
		const noon = targets(12.5);
		expect(noon[9]).toBeGreaterThan(0);
		expect(noon[11]).toBeCloseTo(0);
	});
});

describe('isNight', () => {
	it('matches the masthead strike thresholds', () => {
		expect(isNight(5.5)).toBe(false);
		expect(isNight(5.4)).toBe(true);
		expect(isNight(19.5)).toBe(true);
		expect(isNight(19.4)).toBe(false);
		expect(isNight(0)).toBe(true);
		expect(isNight(12)).toBe(false);
	});
});
