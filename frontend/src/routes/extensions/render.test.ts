import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import type { components } from '../../lib/api/generated/client';
import Page from './+page.svelte';

type ExtensionPackage = components['schemas']['ExtensionPackage'];

const SOURCE_PACKAGE: ExtensionPackage = {
	id: 'rss',
	name: 'RSS / Atom feed',
	version: '1.0.0',
	owner: 'The Daily Tea',
	license: 'AGPL-3.0-or-later',
	compatibility: 'plugin sdk >=1.0,<2.0',
	description: 'Follow any RSS or Atom feed.',
	preview: null,
	capabilities: [
		{
			id: 'rss.source',
			kind: 'source',
			contract: 'source-plugin@1',
			entry: 'fetch',
			assets: [],
			permissions: ['network'],
			trust_tier: 'operator_code',
			install_policy: 'operator_only',
			status: 'enabled',
			used_by: ['My Tea']
		}
	]
};

const STYLE_PACKAGE: ExtensionPackage = {
	id: 'magazine',
	name: 'Magazine',
	version: '3',
	owner: 'The Daily Tea',
	license: 'AGPL-3.0-or-later',
	compatibility: 'style schema 14',
	description: null,
	preview: null,
	capabilities: [
		{
			id: 'magazine.style',
			kind: 'style',
			contract: 'style-pack@1',
			entry: 'styles/magazine',
			assets: ['styles/magazine/paper.json'],
			permissions: ['layout'],
			trust_tier: 'data_only',
			install_policy: 'user_safe',
			status: 'enabled',
			used_by: ['My Tea']
		}
	]
};

const COMBINED_PACKAGE: ExtensionPackage = {
	id: 'weekender',
	name: 'Weekender',
	version: '0.1.0',
	owner: 'Studio',
	license: 'CC-BY-4.0',
	compatibility: 'plugin sdk >=1.0,<2.0; style schema 14',
	description: 'A feed and its look.',
	preview: 'previews/weekender.png',
	capabilities: [
		{
			id: 'weekender.source',
			kind: 'source',
			contract: 'source-plugin@1',
			entry: 'fetch',
			assets: [],
			permissions: ['network', 'secrets'],
			trust_tier: 'operator_code',
			install_policy: 'operator_only',
			status: 'enabled',
			used_by: []
		},
		{
			id: 'weekender.style',
			kind: 'style',
			contract: 'style-pack@1',
			entry: 'styles/weekender',
			assets: [],
			permissions: ['layout'],
			trust_tier: 'data_only',
			install_policy: 'user_safe',
			status: 'disabled',
			used_by: []
		}
	]
};

function html(
	packages: ExtensionPackage[],
	filter: 'all' | 'sources' | 'looks' = 'all',
	paperName: string | null = null
): string {
	return render(Page, {
		props: { data: { packages, filter, paperName } as never, form: null, params: {} }
	}).body.replace(/\s+/g, ' ');
}

describe('the Extensions catalog', () => {
	it('names the page in the document title with a description', () => {
		const head = render(Page, {
			props: { data: { packages: [], filter: 'all', paperName: null } as never, form: null, params: {} }
		}).head;
		expect(head).toContain('<title>Extensions · The Daily Tea</title>');
		expect(head).toMatch(/<meta name="description" content="[^"]+"/);
	});

	it('shows one extension noun and the two job filters', () => {
		const body = html([SOURCE_PACKAGE, STYLE_PACKAGE]);
		expect(body).toMatch(/<h1[^>]*>Extensions<\/h1>/);
		expect(body).toContain('href="/extensions?job=sources"');
		expect(body).toContain('Sources');
		expect(body).toContain('Looks &amp; Layouts');
		expect(body).not.toContain('Plugin store');
	});

	it('renders a source-only package with its permissions and paper usage', () => {
		const body = html([SOURCE_PACKAGE]);
		expect(body).toContain('RSS / Atom feed');
		expect(body).toContain('Source');
		expect(body).toContain('Fetches URLs');
		expect(body).toContain('Operator-installed code');
		expect(body).toContain('Enabled');
		expect(body).toContain('Used by My Tea');
		expect(body).not.toContain('Changes layout only');
	});

	it('renders a style-only package as the safer data tier', () => {
		const body = html([STYLE_PACKAGE]);
		expect(body).toContain('Magazine');
		expect(body).toContain('Looks &amp; Layouts');
		expect(body).toContain('Changes layout only');
		expect(body).toContain('Data-only pack (no code)');
		expect(body).not.toContain('Fetches URLs');
		expect(body).not.toContain('Operator-installed code');
	});

	it('keeps a combined packages capabilities and permissions separate', () => {
		const body = html([COMBINED_PACKAGE]);
		expect(body).toContain('Weekender');
		expect(body).toContain('Fetches URLs');
		expect(body).toContain('Uses stored secrets');
		expect(body).toMatch(/Fetches URLs[\s\S]*Uses stored secrets/);
		expect(body).toContain('Changes layout only');
		expect(body).toContain('Operator-installed code');
		expect(body).toContain('Data-only pack (no code)');
		expect(body).toContain('Enabled');
		expect(body).toContain('Disabled');
		expect(body).toContain('Not used by your papers yet');
		expect(body).not.toContain('source-plugin@1');
		expect(body).not.toContain('style-pack@1');
		expect(body).not.toContain('fetch');
	});

	it('filters by either job without hiding a combined package from both', () => {
		const sources = html([SOURCE_PACKAGE, STYLE_PACKAGE, COMBINED_PACKAGE], 'sources');
		expect(sources).toContain('RSS / Atom feed');
		expect(sources).toContain('Weekender');
		expect(sources).not.toContain('>Magazine<');

		const looks = html([SOURCE_PACKAGE, STYLE_PACKAGE, COMBINED_PACKAGE], 'looks');
		expect(looks).toContain('Magazine');
		expect(looks).toContain('Weekender');
		expect(looks).not.toContain('RSS / Atom feed');
	});

	it('marks the active job filter for assistive technology', () => {
		const looks = html([STYLE_PACKAGE], 'looks');
		expect(looks).toMatch(/href="\/extensions\?job=looks" aria-current="page"/);
	});

	it('uses the same catalog in a paper context and marks what this paper uses', () => {
		const body = html([SOURCE_PACKAGE, STYLE_PACKAGE], 'all', 'My Tea');
		expect(body).toContain('For My Tea');
		expect(body).toContain('Used by this paper (My Tea)');
		expect(body).toContain('Fetches URLs');
	});
});
