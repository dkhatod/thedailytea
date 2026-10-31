import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';

import PopOutReader from './PopOutReader.svelte';
import type { SourceIdentity } from '../api/itemVersions';
import type { ArticleFont, ArticleTheme } from '../reader/settings';

const identity: SourceIdentity = { kind: 'version', id: '11111111-1111-4111-8111-111111111111', title: 'A saved story' };

const props = {
	identity,
	onClose: () => {},
	textSize: 19,
	theme: 'light' as ArticleTheme,
	font: 'serif' as ArticleFont,
	onTextSize: () => {},
	onTheme: () => {},
	onFont: () => {}
};

describe('the full reader pop-out', () => {
	it('keeps a way back while the saved source loads', () => {
		const body = render(PopOutReader, { props }).body;
		expect(body).toContain('Loading saved source…');
		expect(body).toContain('Back to the note');
	});
});
