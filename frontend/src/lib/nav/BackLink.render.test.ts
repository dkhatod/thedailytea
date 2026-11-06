import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import BackLink from './BackLink.svelte';

const back = (props: { href: string; label: string; class?: string }) =>
	render(BackLink, { props }).body;

describe('the way back', () => {
	it('is one link to the route the host names', () => {
		const page = back({ href: '/home', label: 'Home' });
		expect(page).toContain('href="/home"');
		expect(page).toContain('Home');
	});

	it('fetches the target as code before the click, not as data it does not own', () => {
		// Data is warmed only on request: a host decides when the next route is worth it.
		expect(back({ href: '/papers/one', label: 'Return to paper' })).toContain(
			'data-sveltekit-preload-code="eager"'
		);
	});

	it('keeps the arrow out of the name a screen reader says', () => {
		const page = back({ href: '/home', label: 'Home' });
		expect(page).toContain('<span aria-hidden="true">←</span> Home</a>');
	});

	it('takes its look from the host', () => {
		expect(back({ href: '/home', label: 'Home', class: 'quiet' })).toContain('class="quiet"');
	});
});
