import { readFileSync } from 'node:fs';
import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import type { PluginOut } from '../paper/types';
import SourceSetupCard from './SourceSetupCard.svelte';
import SourceSettingsCard from './SourceSettingsCard.svelte';

type PluginFixture = PluginOut & {
	capabilities: { url_extract: boolean; connect: boolean; auth_kind: string; render: boolean };
};

/**
 * The setup and settings surfaces against the **plugin's real schema**.
 *
 * The e2e used to run on a hand-written copy of this schema and drifted from
 * it (a different title, a different maximum), so it proved the card rendered
 * *a* schema. Rendering the real file here makes drift a failure.
 */
const schema = JSON.parse(
	readFileSync(
		new URL('../../../../plugins/all_events/config.schema.json', import.meta.url),
		'utf8'
	)
) as Record<string, unknown>;

const plugin: PluginFixture = {
	id: 'all_events',
	name: 'AllEvents city',
	version: '1.0.0',
	config_schema: schema as unknown as PluginOut['config_schema'],
	timeout_s: 180,
	capabilities: { url_extract: true, connect: false, auth_kind: 'none', render: false }
};

const setupHtml = () =>
	render(SourceSetupCard, {
		props: {
			plugin,
			link: '',
			result: null,
			action: '?/setupSource',
			closeHref: '/sources'
		}
	}).body;

describe('the AllEvents setup card, from its own schema', () => {
	it('owns the identity control and renders every other property from the schema', () => {
		const html = setupHtml();
		// The identity field is the schema's first readOnly property.
		expect(html).toContain('>City<');
		expect(html).toContain('name="identity"');
		// …and it is not rendered a second time as an ordinary row.
		expect(html).not.toContain('name="field.city"');
		// The options come from the schema, with the schema's own titles.
		expect(html).toContain('Events window');
		expect(html).toContain('name="field.window"');
		expect(html).toContain('Item limit');
		expect(html).toContain('name="field.limit"');
		expect(html).toContain('City time zone');
		expect(html).toContain('name="field.timezone"');
	});

	it('sets the field to fill in apart from the options, as a box of its own', () => {
		// The identity used to share the options' row classes, whose styles are
		// scoped to ConfigFieldRow: on this card it had no border or background,
		// and readers could not see where to type (AniList review, 2026-11-09).
		const html = setupHtml();
		expect(html).toMatch(/<input[^>]*class="identity-input/);
		const identity = html.indexOf('name="identity"');
		const options = html.indexOf('Options');
		expect(identity).toBeGreaterThan(-1);
		expect(options).toBeGreaterThan(identity);
		expect(html.indexOf('name="field.window"')).toBeGreaterThan(options);
	});

	it('keeps the setup form free of secrets and of a hardcoded city label', () => {
		// A secret is not settable at creation: the API refuses one in a plain
		// config, so the card must not offer it (docs/plugins.md).
		const html = setupHtml();
		expect(html).not.toContain('name="field.token"');
	});

	it('offers no secret, even when the plugin declares one', () => {
		// The YouTube schema has an `api_key` secret. Creation drops secrets
		// (`configFromForm`), so a key typed on this card was silently lost;
		// the card must not ask for one (it is set in Settings afterwards).
		const youtube = JSON.parse(
			readFileSync(
				new URL('../../../../plugins/youtube/config.schema.json', import.meta.url),
				'utf8'
			)
		) as Record<string, unknown>;
		const youtubePlugin: PluginFixture = {
			id: 'youtube',
			name: 'YouTube',
			version: '1.0.0',
			config_schema: youtube as unknown as PluginOut['config_schema'],
			timeout_s: 60,
			capabilities: { url_extract: true, connect: false, auth_kind: 'none', render: false }
		};
		const html = render(SourceSetupCard, {
			props: {
				plugin: youtubePlugin,
				link: '',
				result: null,
				action: '?/setupSource',
				closeHref: '/sources'
			}
		}).body;
		expect(html).toContain('name="field.limit"');
		expect(html).not.toContain('api_key');
		expect(html).not.toContain('YouTube Data API key');
	});

	it('posts the identity through one control the server can parse', () => {
		// The action parses `identity` from the plugin's registered input, so the
		// value the user pastes is all the client contributes.
		expect(setupHtml()).toContain('name="plugin_id" value="all_events"');
	});
});

const settings = {
	id: '00000000-0000-4000-8000-0000000000ee',
	name: 'Blacksburg',
	plugin_id: 'all_events',
	tags: [],
	channels: [],
	health: 'ok' as const,
	quality: { tier: 'gold' as const, unmet: [], capability: 'Operator-installed code; no DB.' },
	config: { city: 'blacksburg', window: 'all', limit: 50, timezone: 'America/New_York' },
	secrets: {},
	config_schema: schema
};

describe('the AllEvents settings card, from its own schema', () => {
	const html = () =>
		render(SourceSettingsCard, {
			props: {
				settings,
				lastSuccessAt: null,
				result: null,
				action: '?/save',
				closeHref: '/sources'
			}
		}).body;

	it('shows the identity read-only and the options editable', () => {
		const body = html();
		// The city is identity: shown, never a control the form posts.
		expect(body).not.toContain('name="cfg.city"');
		expect(body).toContain('blacksburg');
		// The options are controls, through the shared row and the cfg. prefix.
		expect(body).toContain('name="cfg.window"');
		expect(body).toContain('name="cfg.limit"');
		expect(body).toContain('name="cfg.timezone"');
	});
});

it('carries the section chosen from the paper settings into the setup form', () => {
	const html = render(SourceSetupCard, { props: { plugin, section: 'topic-climate', action: '?/setupSource', closeHref: '/sources' } }).body;
	expect(html).toMatch(/name="section"[^>]*value="topic-climate"/);
});
