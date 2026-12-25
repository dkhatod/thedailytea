import { readFileSync } from 'node:fs';
import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import type { PluginOut, ProviderStatus } from '../paper/types';
import QuickAddSource from './QuickAddSource.svelte';
import SourceAuthAffordance from './SourceAuthAffordance.svelte';
import { authLabel, authOf, keyTriggerLabel } from './sourceAuth';

const schema = (name: string) => JSON.parse(readFileSync(new URL('../../../../plugins/' + name + '/config.schema.json', import.meta.url), 'utf8'));
const plugin = (id: string, name: string, config_schema: Record<string, unknown>, extra: Partial<PluginOut> = {}): PluginOut => ({
	id, name, version: '1.0.0', config_schema, timeout_s: 30, ...extra
});
const requiredKeyPlugin = () =>
	plugin('vault_source', 'Vault Source', {
		title: 'Vault Source',
		type: 'object',
		required: ['url', 'access_token'],
		properties: {
			url: { type: 'string', format: 'uri', readOnly: true, title: 'URL' },
			access_token: { type: 'string', secret: true, title: 'Access token', description: 'Unlocks the private archive. Copy it from the account page.' }
		}
	});
const optionalKeyPlugin = () =>
	plugin('optional_key_source', 'Optional Key Source', {
		title: 'Optional Key Source',
		type: 'object',
		required: ['url'],
		properties: {
			url: { type: 'string', format: 'uri', readOnly: true, title: 'URL' },
			api_key: { type: 'string', secret: true, title: 'API key', description: 'Adds richer metadata. Create a key in the dashboard.' }
		}
	});
const loginPlugin = () => plugin('acme_account', 'Acme Account', { type: 'object', properties: {} }, { auth_provider: 'acme' });

describe('source auth derived from plugin metadata', () => {
	it('derives optional key fields from real schema metadata without hardcoded field names', () => {
		const substack = authOf(plugin('substack', 'Substack', schema('substack')));
		expect(substack.kind).toBe('optional_key');
		expect(substack.fields).toHaveLength(1);
		expect(substack.fields[0]).toMatchObject({ name: 'session_cookie', required: false });
		expect(substack.fields[0].label.toLowerCase()).toContain('substack');
		expect(substack.fields[0].description).toContain('paid');
		expect(substack.fields[0].description).toContain('substack.sid');
		const youtube = authOf(plugin('youtube', 'YouTube', schema('youtube')));
		expect(youtube.kind).toBe('optional_key');
		expect(youtube.fields[0]).toMatchObject({ name: 'api_key', required: false });
		expect(youtube.fields[0].description).toContain('Adds video length');
		expect(youtube.fields[0].description).toContain('API key');
	});

	it('derives required_key, account_login and none from schema/auth_provider alone', () => {
		expect(authOf(requiredKeyPlugin())).toMatchObject({ kind: 'required_key', fields: [{ name: 'access_token', required: true }] });
		expect(authOf(optionalKeyPlugin())).toMatchObject({ kind: 'optional_key', fields: [{ name: 'api_key', required: false }] });
		expect(authOf(loginPlugin())).toMatchObject({ kind: 'account_login', provider: 'acme', providerLabel: 'Acme Account', fields: [] });
		expect(authOf(plugin('plain', 'Plain', { type: 'object', properties: { url: { type: 'string' } } }))).toEqual({
			kind: 'none', fields: [], provider: null, providerLabel: null
		});
		expect(authOf(null)).toEqual({ kind: 'none', fields: [], provider: null, providerLabel: null });
		expect(authLabel(authOf(requiredKeyPlugin()))).toBe('Required key');
		expect(authLabel(authOf(loginPlugin()))).toBe('Account login');
		expect(keyTriggerLabel(authOf(requiredKeyPlugin()), 'Vault Source')).toBe('Required key for Vault Source');
	});
});

describe('source auth affordance SSR', () => {
	it('renders the key trigger and plain-language metadata for a required key, and nothing when auth is absent', () => {
		const html = render(SourceAuthAffordance, {
			props: { plugin: requiredKeyPlugin(), actionPath: '/papers/p/settings', saveAction: '?/saveSource', sourceId: null, uid: 'a' }
		}).body;
		expect(html).toContain('aria-label="Required key for Vault Source"');
		expect(html).toContain('Access token');
		expect(html).toContain('Required key');
		expect(html).toContain('Unlocks the private archive');
		expect(html).toContain('Add the source first');
		expect(html).toContain('role="dialog"');
		const none = render(SourceAuthAffordance, {
			props: { plugin: plugin('plain', 'Plain', { type: 'object', properties: {} }), actionPath: '/papers/p/settings', uid: 'b' }
		}).body;
		expect(none).not.toContain('ps-auth-trigger');
	});

	it('renders real account login forms derived from auth_provider and provider state', () => {
		const providers: ProviderStatus[] = [{ provider: 'acme', configured: true, can_manage: false }];
		const html = render(SourceAuthAffordance, {
			props: { plugin: loginPlugin(), providers, connections: [], actionPath: '/papers/p/settings', uid: 'c' }
		}).body;
		expect(html).toContain('aria-label="Connect Acme Account"');
		expect(html).toContain('?/connectProvider');
		expect(html).toContain('name="provider" value="acme"');
		expect(html).toContain('Needs an account connection');
	});

	it('shows the key affordance in QuickAddSource from live plugins and hides it when the plugin is removed', () => {
		const withPlugin = render(QuickAddSource, {
			props: {
				catalog: [], plugins: [requiredKeyPlugin()], providers: null, connections: null,
				actionPath: '/papers/p/settings', slug: 'p', existing: [], form: null, uid: 'q1'
			}
		}).body;
		expect(withPlugin).toContain('aria-label="Required key for Vault Source"');
		expect(withPlugin).toContain('Access token');
		expect(withPlugin).toContain('Unlocks the private archive');
		const without = render(QuickAddSource, {
			props: {
				catalog: [], plugins: [], providers: null, connections: null,
				actionPath: '/papers/p/settings', slug: 'p', existing: [], form: null, uid: 'q2'
			}
		}).body;
		expect(without).not.toContain('ps-auth-trigger');
	});
});
