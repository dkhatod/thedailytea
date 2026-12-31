import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import ErrorPage from './+error.svelte';

const renderError = (status: number, message: string) =>
	render(ErrorPage, {
		props: {},
		context: new Map([['__request__', { page: { status, error: { message } } }]])
	});

describe('the error page', () => {
	it('names a missing page in the title and offers a way back', () => {
		const { head, body } = renderError(404, 'Not Found');
		expect(head).toContain('<title>Page not found · The Daily Tea</title>');
		expect(body).toContain('404');
		expect(body).toContain('href="/home"');
	});

	it('uses a distinct title for other failures', () => {
		const { head, body } = renderError(502, 'Something went wrong.');
		expect(head).toContain('<title>Something went wrong · The Daily Tea</title>');
		expect(body).toContain('Something went wrong.');
	});
});
