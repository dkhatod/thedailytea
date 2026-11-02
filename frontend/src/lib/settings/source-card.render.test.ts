import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import HomePage from '../../routes/sources/+page.svelte';
import type { PaperOverview } from '../paper/types';
import type { SourceSettings } from './schemaForm';

const settings: SourceSettings = {
	id: '00000000-0000-4000-8000-000000000061',
	name: 'The Signal',
	plugin_id: 'newsletter',
	tags: ['tech'],
	channels: ['tech'],
	health: 'ok',
	config: { url: 'https://signal.example.com/rss.xml', include_images: false },
	secrets: { api_key: { set: true } },
	config_schema: {
		type: 'object',
		additionalProperties: false,
		required: ['url'],
		properties: {
			url: { type: 'string', format: 'uri', readOnly: true, title: 'Feed URL' },
			full_text: { type: 'boolean', default: true, title: 'Full article text' },
			include_images: { type: 'boolean', default: true, title: 'Include images' },
			max_items: { type: 'integer', default: 20, title: 'Max items' },
			refresh: { type: 'string', enum: ['auto', 'hourly'], default: 'auto', title: 'Refresh' },
			display_label: { type: 'string', title: 'Display label' },
			api_key: { type: 'string', secret: true, default: 'never-display-this', title: 'API key' }
		}
	}
};

const overview: PaperOverview = { paper: null, sources: [], tags: [], catalog: [], plugins: [], job: null, latest: null, appearances: {}, error: null };
/** The card is a sources-route feature: `?settings=<id>` renders it server-side. */
const html = () =>
	render(HomePage, {
		props: {
			params: {},
			data: { ...overview, openSettings: settings,
					appearances: {},
					openSetup: null,
					setupLink: null, settingsError: null },
			form: null
		}
	}).body;

describe('the source settings card over sources', () => {
	it('hosts the reusable card in a popup with a separate identity band', () => {
		const page = html();
		expect(page).toMatch(/<dialog[^>]*aria-label="Source settings"/);
		expect(page).toContain('source-settings-card');
		expect(page).toContain('Source identity');
		expect(page).toContain('Feed URL');
		expect(page).not.toMatch(/name="cfg.url"/);
	});

	it('keeps real native fields and secret inputs available without JavaScript', () => {
		const page = html();
		expect(page).toMatch(/type="checkbox"[^>]*name="cfg.full_text"/);
		expect(page).toMatch(/name="cfg.display_label"/);
		// Real native controls, not ARIA widgets: this is the no-JS form.
		expect(page).toMatch(/<input[^>]*name="cfg\.max_items"/);
		expect(page).toMatch(/<select[^>]*name="cfg\.refresh"/);
		expect(page).toMatch(/<textarea[^>]*name="config_json"/);
		expect(page).toMatch(/type="password"[^>]*name="secret.api_key"/);
		expect(page).toContain('No unsaved changes');
		expect(page).toContain('Save changes');
		expect(page).not.toContain('class="pencil"');
		expect(page).not.toContain('never-display-this');
	});

	it('shows non-secret defaults in JSON and retains explicitly disabled options', () => {
		const page = html();
		expect(page).toContain('"full_text": true');
		expect(page).toContain('"max_items": 20');
		expect(page).toContain('"include_images": false');
		expect(page).toContain('Default');
		expect(page).not.toContain('"api_key":');
	});
});
