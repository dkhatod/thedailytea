import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import HomePage from '../../routes/sources/+page.svelte';
import type { PaperOverview, Source } from '../paper/types';
import type { SourceSettings } from './schemaForm';

const settings: SourceSettings = {
	id: '00000000-0000-4000-8000-000000000061',
	name: 'The Signal',
	plugin_id: 'newsletter',
	tags: ['tech'],
	channels: ['tech'],
	health: 'ok',
	quality: {
		tier: 'bronze',
		unmet: [{ code: 'state_roundtrip', statement: 'keeps state between fetches' }],
		capability:
			'Plugins run as the host worker\'s code; Tea does not sandbox or isolate plugin code.'
	},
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

/** The page's own source row: the fetch clock the settings card now states. */
const row: Source = {
	id: settings.id,
	alias: 'signal',
	name: 'The Signal',
	plugin_id: 'newsletter',
	tags: ['tech'],
	channels: ['tech'],
	feed_url: 'https://signal.example.com/rss.xml',
	health: 'ok',
	last_run_status: 'ok',
	last_run_error: null,
	last_run_error_detail: null,
	last_run_at: '2026-10-23T10:00:00Z',
	last_success_at: '2026-10-23T10:00:00Z',
	last_run_items: 4
};

const overview: PaperOverview = { paper: null, sources: [], tags: [], catalog: [], plugins: [], job: null, latest: null, error: null };
/** The card is a sources-route feature: `?settings=<id>` renders it server-side. */
const html = (sources: Source[] = []) =>
	render(HomePage, {
		props: {
			params: {},
			data: { ...overview, sources, openSettings: settings,
					openSetup: null,
					setupLink: null, settingsError: null },
			form: null
		}
	}).body;
/** Just the card's identity band: the row above it also states a fetch time. */
const band = (page: string) =>
	page.match(/<section class="identity-band[^"]*"[\s\S]*?<\/section>/)?.[0] ?? '';

describe('the source settings card over sources', () => {
	it('hosts the reusable card in a popup with a separate identity band', () => {
		const page = html();
		expect(page).toMatch(/<dialog[^>]*aria-label="Source settings"/);
		expect(page).toContain('source-settings-card');
		expect(page).toContain('Source identity');
		expect(page).toContain('Feed URL');
		expect(page).not.toMatch(/name="cfg.url"/);
		// The band kept the tags field: one save still commits the config and the tags.
		expect(page).toMatch(/name="tags"/);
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

	it('states the source quality tier, its unmet rules and the shared-worker boundary in one band', () => {
		const page = html();
		expect(page).toContain('data-testid="source-quality"');
		expect(page).toContain('Bronze');
		expect(page).toContain('Next: keeps state between fetches');
		expect(page).toContain('Tea does not sandbox or isolate plugin code.');
	});

	it('says when this source was last fetched, in the row the identity band already uses', () => {
		const identity = band(html([row]));
		expect(identity).toContain('Last successful fetch');
		// The reader's long date and clock, built here rather than imported, so the
		// card and the page's source row cannot drift to two voices.
		const when = new Intl.DateTimeFormat(undefined, { dateStyle: 'long', timeStyle: 'short' })
			.format(new Date('2026-10-23T10:00:00Z'));
		expect(identity).toContain(when);
		expect(identity).not.toContain('Never');
		// The card's own terms: an identity row, so the phone rule that stacks
		// `.identity-value` under its label covers this line too.
		expect(identity).toMatch(/class="property-row identity-row[^"]*"><svg[\s\S]*?Last successful fetch/);
		expect(identity).toMatch(/field-label[^"]*">Last successful fetch<\/span>[\s\S]{0,40}?class="identity-value/);
	});

	it('says Never, not null or an empty box, for a source that has never been fetched', () => {
		for (const sources of [[{ ...row, last_success_at: null }], []]) {
			const identity = band(html(sources));
			expect(identity).toMatch(/Last successful fetch[\s\S]{0,160}Never/);
			expect(identity).not.toMatch(/Invalid Date|NaN|>null</);
		}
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
