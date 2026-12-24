import { describe, expect, it } from 'vitest';
import { PRINT_FRAME_ID, frameForWidth, frameSelectionFrom, planUrlForFrame } from './frames';

const FROZEN = {
	engine: 'curated',
	frames: [
		{ frame_id: 'a4', width_px: 794, height_px: 1123, min_width_px: 700 },
		{ frame_id: 'phone', width_px: 390, height_px: 844, min_width_px: 0 }
	]
};

describe('the frozen frame selection declaration', () => {
	it('reads the edition declaration in its frozen order', () => {
		const selection = frameSelectionFrom(FROZEN);
		expect(selection).toEqual([
			{ frameId: 'a4', minWidthPx: 700 },
			{ frameId: 'phone', minWidthPx: 0 }
		]);
	});

	it('chooses the greatest threshold not above a positive viewport width', () => {
		const selection = frameSelectionFrom(FROZEN);
		expect(frameForWidth(selection, 699)?.frameId).toBe('phone');
		expect(frameForWidth(selection, 700)?.frameId).toBe('a4');
		expect(frameForWidth(selection, 701)?.frameId).toBe('a4');
		expect(frameForWidth(selection, 0)).toBeNull();
		expect(frameForWidth(selection, -1)).toBeNull();
		expect(frameForWidth(selection, Number.NaN)).toBeNull();
	});

	it('handles unsorted input and a third frame introduced by data alone', () => {
		const selection = frameSelectionFrom({
			frames: [
				{ frame_id: 'tablet', min_width_px: 1000 },
				{ frame_id: 'phone', min_width_px: 0 },
				{ frame_id: 'a4', min_width_px: 700 }
			]
		});
		expect(selection?.map((rule) => rule.frameId)).toEqual(['tablet', 'phone', 'a4']);
		expect(frameForWidth(selection, 699)?.frameId).toBe('phone');
		expect(frameForWidth(selection, 999)?.frameId).toBe('a4');
		expect(frameForWidth(selection, 1000)?.frameId).toBe('tablet');
	});

	it('supports one declared frame covering zero', () => {
		const selection = frameSelectionFrom({ frames: [{ frame_id: 'a4', min_width_px: 0 }] });
		expect(frameForWidth(selection, 1)?.frameId).toBe('a4');
		expect(frameForWidth(selection, 2000)?.frameId).toBe('a4');
	});

	it('switches frames when only declaration values change', () => {
		const selection = frameSelectionFrom({
			frames: [
				{ frame_id: 'a4', min_width_px: 800 },
				{ frame_id: 'phone', min_width_px: 0 }
			]
		});
		expect(frameForWidth(selection, 750)?.frameId).toBe('phone');
		expect(frameForWidth(selection, 800)?.frameId).toBe('a4');
	});

	it.each([
		['missing frames', {}],
		['empty frames', { frames: [] }],
		['missing threshold', { frames: [{ frame_id: 'a4' }] }],
		[
			'negative threshold',
			{ frames: [{ frame_id: 'phone', min_width_px: -1 }, { frame_id: 'a4', min_width_px: 700 }] }
		],
		[
			'non numeric threshold',
			{ frames: [{ frame_id: 'phone', min_width_px: '0' }, { frame_id: 'a4', min_width_px: 700 }] }
		],
		[
			'duplicate thresholds',
			{ frames: [{ frame_id: 'phone', min_width_px: 0 }, { frame_id: 'a4', min_width_px: 0 }] }
		],
		[
			'no frame covering zero',
			{ frames: [{ frame_id: 'phone', min_width_px: 100 }, { frame_id: 'a4', min_width_px: 700 }] }
		],
		[
			'duplicate frame ids',
			{ frames: [{ frame_id: 'a4', min_width_px: 0 }, { frame_id: 'a4', min_width_px: 700 }] }
		]
	])('refuses an invalid declaration: %s', (_name, frozen) => {
		expect(frameSelectionFrom(frozen)).toBeNull();
	});

	it('builds each frame plan url from the edition plan base', () => {
		expect(planUrlForFrame('/api/editions/ed-1/plan/a4', 'phone')).toBe(
			'/api/editions/ed-1/plan/phone'
		);
		expect(planUrlForFrame('/api/editions/ed-1/plan/a4', PRINT_FRAME_ID)).toBe(
			'/api/editions/ed-1/plan/a4'
		);
	});
});
