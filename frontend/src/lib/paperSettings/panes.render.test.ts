import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';

import AppearancePane from './AppearancePane.svelte';
import DeliveryPane from './DeliveryPane.svelte';

   
                                                                      
                                                                          
                                                                       
                                                                   
                                                                     
   
const deliveryPaint = () =>
	render(DeliveryPane, {
		props: {
			paperName: 'After Hours',
			initialDays: [1, 2],
			initialTime: '06:30',
			timezone: 'Europe/London',
			clothKey: 'brick',
			onSave: async () => true
		}
	}).body;

const appearancePaint = () =>
	render(AppearancePane, {
		props: {
			paperName: 'After Hours',
			ap: 'night',
			pal: 'sencha',
			text: 'm',
			hourNow: 11,
			onAp: () => {},
			onPal: () => {},
			onText: () => {}
		}
	}).body;

describe('DeliveryPane (first paint)', () => {
	it('announces the paper and says when it comes', () => {
		const html = deliveryPaint();
		expect(html).toContain('When After Hours arrives');
		expect(html).toContain('A paper on Monday and Tuesday at 6:30 am.');
		expect(html).toContain('Next paper');
	});

	it('presses exactly the saved weekday houses', () => {
		const html = deliveryPaint();
		expect(html.match(/class="hse/g)).toHaveLength(7);
		expect(html).toMatch(/data-day="1"[^>]*aria-pressed="true"/);
		expect(html).toMatch(/data-day="2"[^>]*aria-pressed="true"/);
		for (const d of [3, 4, 5, 6, 0]) {
			expect(html).toMatch(new RegExp(`data-day="${d}"[^>]*aria-pressed="false"`));
		}
	});

	it('poses the sun slider at the saved time', () => {
		const html = deliveryPaint();
		expect(html).toMatch(/role="slider"[^>]*aria-valuenow="390"/);
		expect(html).toContain('aria-valuetext="6:30 am"');
		expect(html).toMatch(/data-state="parked"/);
	});

	it('starts clean: no savebar, and the marks tell only the saved truth', () => {
		const html = deliveryPaint();
		expect(html).not.toContain('Unsaved changes');
		expect(html).toContain('On your days');
		expect(html).toContain('>6:30 am<');
		                                                         
		expect(html).not.toContain('pieces');
	});
});

describe('AppearancePane (first paint)', () => {
	it('heads the device-only controls', () => {
		const html = appearancePaint();
		expect(html).toContain('How it looks on this device');
		expect(html).toContain('Follows the light where you are. Now: day.');
	});

	it('checks the radios the props name, light, text and palette alike', () => {
		const html = appearancePaint();
		expect(html).toMatch(/aria-checked="true"[^>]*data-val="night"/);
		expect(html).toMatch(/aria-checked="false"[^>]*data-val="auto"/);
		expect(html).toMatch(/aria-checked="true"[^>]*data-val="m"/);
		expect(html).toMatch(/aria-checked="true"[^>]*data-val="sencha"/);
	});

	it('offers all five palettes by name', () => {
		const html = appearancePaint();
		for (const name of ['Aizome', 'Home', 'Hojicha', 'Sencha', 'Falcon']) {
			expect(html).toContain(name);
		}
	});

	it('previews this paper on the front page', () => {
		const html = appearancePaint();
		expect(html).toMatch(/fp-mast[^>]*>After Hours</);
		expect(html).toContain('A house in Tokyo with no corridors');
	});
});
