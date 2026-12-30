import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';

import AddSourceDialog from './AddSourceDialog.svelte';
import ClothPicker from './ClothPicker.svelte';
import { CLOTH_KEYS } from './cloth';
import ShelfSettingsPanel from './ShelfSettingsPanel.svelte';
import type { ShelfRule } from './rules';
import type { SectionRow, SourceRow } from './types';

   
                                                                          
                                                                           
                                                                            
                                                                          
                                              
   

const noop = () => {};

const SECTIONS: SectionRow[] = [
	{ id: 'watching', name: 'Watching', parent: null, room: 'usual', hidden: false, position: 0 },
	{ id: 'anime', name: 'Anime', parent: 'watching', room: 'less', hidden: false, position: 0 },
	{ id: 'reading', name: 'Reading', parent: null, room: 'more', hidden: true, position: 1 }
];

const src = (over: Partial<SourceRow> & Pick<SourceRow, 'id' | 'name'>): SourceRow => ({
	alias: null,
	inPaper: false,
	desk: null,
	treatment: null,
	muted: false,
	kinds: [],
	tags: [],
	health: 'ok',
	failing: false,
	quiet: false,
	changed: false,
	recentTitles: [],
	url: null,
	...over
});

const SOURCES: SourceRow[] = [
	src({
		id: 'mara',
		name: 'Mara Ellis',
		inPaper: true,
		desk: 'watching',
		kinds: ['video'],
		tags: ['cinema'],
		url: 'https://youtube.com/@maraellis'
	}),
	src({
		id: 'halftone',
		name: 'Halftone Review',
		inPaper: true,
		desk: null,
		kinds: ['article'],
		tags: ['fieldnotes'],
		url: 'https://medium.com/@halftone'
	}),
	src({
		id: 'velvet',
		name: 'Velvet Noise',
		alias: 'vn',
		kinds: ['newsletter'],
		tags: ['music', 'fieldnotes'],
		url: 'https://velvetnoise.substack.com'
	}),
	src({
		id: 'tanuki',
		name: 'Tanuki Reels',
		inPaper: true,
		desk: 'anime',
		kinds: ['video'],
		tags: ['anime'],
		url: 'https://youtube.com/@tanuki'
	})
];

const VIDEO_RULE: ShelfRule = {
	id: 'r-video',
	sectionId: 'watching',
	mode: 'suggest',
	conditions: [{ field: 'kind', op: 'is', value: 'video' }],
	enabled: true
};

const AUTO_RULE: ShelfRule = {
	id: 'r-auto',
	sectionId: 'reading',
	mode: 'auto',
	conditions: [{ field: 'label', op: 'contains', value: 'fieldnotes' }],
	enabled: true
};

const dialogProps = {
	open: true,
	paperName: 'After Hours',
	sources: SOURCES,
	sections: SECTIONS,
	rules: [VIDEO_RULE, AUTO_RULE],
	currentSectionId: null,
	onClose: noop,
	onJump: noop,
	onAddExisting: noop,
	onAddNew: async () => ({ ok: true }),
	onAutoFile: noop
};

const panelProps = {
	open: true,
	section: SECTIONS[0] as SectionRow,
	sections: SECTIONS,
	sources: SOURCES,
	rules: [VIDEO_RULE, AUTO_RULE],
	clothKey: 'wine',
	clothOwn: null,
	topSectionId: 'watching',
	onClose: noop,
	onSaveRule: noop,
	onDeleteRule: noop,
	onToggleRule: noop,
	onSetCloth: noop,
	onSetRoom: noop,
	onSetHidden: noop
};

describe('AddSourceDialog (first paint)', () => {
	it('opens as a labelled dialog with the idle hint', () => {
		const html = render(AddSourceDialog, { props: dialogProps }).body;
		expect(html).toContain('aria-label="Add source to After Hours"');
		expect(html).toContain('Paste a link');
		expect(html).toContain('to follow it in After Hours');
		expect(html).toContain('@substack velvetnoise');
		expect(html).toContain('aria-label="Paste a link, or type to find"');
	});

	it('renders nothing while closed', () => {
		const html = render(AddSourceDialog, {
			props: { ...dialogProps, open: false }
		}).body;
		expect(html).not.toContain('Paste a link');
	});
});

describe('ShelfSettingsPanel (first paint)', () => {
	it('shows the section fact, Smart rules and a rendered rule condition', () => {
		const html = render(ShelfSettingsPanel, { props: panelProps }).body;
		expect(html).toContain('aria-label="Watching settings"');
		expect(html).toContain('Watching');
		expect(html).toContain("Names come from your paper's style.");
		expect(html).toContain('Smart rules');
		expect(html).toContain('Rules file sources into Watching when you add them.');
		                                                                       
		expect(html).toContain('Kind is video');
		expect(html).toContain('Suggest');
	});

	it('counts honest matches and labels the device store', () => {
		const html = render(ShelfSettingsPanel, { props: panelProps }).body;
		                                                                        
		                                                                  
		                                                                      
		expect(html).toContain('already placed elsewhere — rules never move those.');
		expect(html).toContain('Less');
		expect(html).toContain('Usual');
		expect(html).toContain('More');
		expect(html).toContain("Hidden sections don't print.");
		expect(html).toContain('stored on this device');
		expect(html).toContain('Colour and rules are stored on this device for now.');
	});

	it('offers the rule editor with modes and a live-match preview line', () => {
		const html = render(ShelfSettingsPanel, { props: panelProps }).body;
		expect(html).toContain('Add rule');
		expect(html).toContain('Auto-file');
		expect(html).toMatch(/you\s+choose\./);
		expect(html).toContain('(undoable)');
		expect(html).toContain('Matches 0 of your sources (0 Unsorted)');
	});

	it('renders nothing while closed', () => {
		const html = render(ShelfSettingsPanel, {
			props: { ...panelProps, open: false }
		}).body;
		expect(html).not.toContain('Smart rules');
	});

	it('offers Move up and Move down with the section name and edge states', () => {
		const html = render(ShelfSettingsPanel, {
			props: {
				...panelProps,
				canMoveUp: false,
				canMoveDown: true,
				onMove: noop
			}
		}).body;
		expect(html).toContain('aria-label="Move Watching up"');
		expect(html).toContain('aria-label="Move Watching down"');
		expect(html).toMatch(/aria-label="Move Watching up"[^>]*disabled/);
		expect(html).not.toMatch(/aria-label="Move Watching down"[^>]*disabled/);
	});
});

describe('ClothPicker (first paint)', () => {
	it('renders all nine cloth keys as pressed-state buttons', () => {
		expect(CLOTH_KEYS).toHaveLength(9);
		const html = render(ClothPicker, {
			props: { value: 'wine', onPick: noop }
		}).body;
		for (const key of CLOTH_KEYS) {
			expect(html).toContain(`aria-label="${key}"`);
		}
		expect(html).toContain('aria-pressed="true"');
		expect(html).toContain('aria-label="Pick any color"');
		expect(html).toContain('aria-label="Color code"');
	});

	it('marks an own hex value in the code field', () => {
		const html = render(ClothPicker, {
			props: { value: '#a4472d', onPick: noop }
		}).body;
		expect(html).toContain('#a4472d');
	});
});
