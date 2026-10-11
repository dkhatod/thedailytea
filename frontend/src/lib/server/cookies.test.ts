import { describe, expect, it } from 'vitest';
import { parseSetCookie } from './cookies';

describe('parseSetCookie', () => {
	it('reads the session cookie the API sends', () => {
		const parsed = parseSetCookie(
			'tdt_session=abc-DEF_123; Max-Age=2592000; Path=/; HttpOnly; SameSite=lax'
		);
		expect(parsed).toEqual({
			name: 'tdt_session',
			value: 'abc-DEF_123',
			options: { path: '/', httpOnly: true, secure: false, sameSite: 'lax', maxAge: 2592000 }
		});
	});

	it('keeps the Secure flag', () => {
		expect(parseSetCookie('a=b; Secure; Path=/x')?.options).toMatchObject({
			secure: true,
			path: '/x'
		});
	});

	it('rejects a header with no name', () => {
		expect(parseSetCookie('=oops')).toBeNull();
		expect(parseSetCookie('nothing')).toBeNull();
	});
});
