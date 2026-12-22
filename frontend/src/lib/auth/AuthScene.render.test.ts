import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import AuthScene from './AuthScene.svelte';

interface AuthFormState {
	message?: string;
	field?: string;
	values?: Record<string, string>;
}

function html(mode: 'login' | 'register', form: AuthFormState = {}): string {
	return render(AuthScene, { props: { mode, form } }).body;
}

describe('the sign-in scene', () => {
	const page = html('login');

	it('asks for a username and a password, not an email', () => {
		expect(page).toMatch(/name="username"/);
		expect(page).toMatch(/name="password"/);
		expect(page).not.toMatch(/name="email"/);
		expect(page).not.toMatch(/name="timezone"/);
	});

	it('heads the card "Log In" and the button "Settle in"', () => {
		expect(page).toContain('Log In');
		expect(page).toContain('Settle in');
		expect(page).toMatch(/<form[^>]*action="\/login"/);
	});

	it('marks the sign-in tab current and links the other tab to /register', () => {
		expect(page).toMatch(/href="\/login"[^>]*aria-current="page"/);
		expect(page).toMatch(/href="\/register"/);
		expect(page).not.toMatch(/href="\/register"[^>]*aria-current="page"/);
	});

	it('carries the brand and the backdrop paper', () => {
		expect(page).toContain('The Daily Tea');
		expect(page).toContain('demo-masthead');
		expect(page).toContain('coffee-ring');
	});

	it('has five paper sheets with the front one interactive', () => {
		const sheets = [...page.matchAll(/class="auth-sheet/g)];
		expect(sheets).toHaveLength(5);
		expect(page).toMatch(/data-slot="0"/);
	});
});

describe('the sign-up scene', () => {
	const page = html('register');

	it('asks for username, password and timezone, not an email', () => {
		expect(page).toMatch(/name="username"/);
		expect(page).toMatch(/name="password"/);
		expect(page).toMatch(/name="timezone"/);
		expect(page).not.toMatch(/name="email"/);
	});

	it('heads the card "New Reader" and the button "Bind my copy"', () => {
		expect(page).toContain('New Reader');
		expect(page).toContain('Bind my copy');
		expect(page).toMatch(/<form[^>]*action="\/register"/);
	});

	it('marks the sign-up tab current and links the other tab to /login', () => {
		expect(page).toMatch(/href="\/register"[^>]*aria-current="page"/);
		expect(page).toMatch(/href="\/login"/);
		expect(page).not.toMatch(/href="\/login"[^>]*aria-current="page"/);
	});

	it('lists UTC once even when ICU already includes it', () => {
		// Newer ICU (2023+) returns 'UTC' among the IANA zones. A duplicate key
		// in the keyed each makes the page crash client-side.
		const original = Intl.supportedValuesOf;
		Intl.supportedValuesOf = ((kind: string) =>
			kind === 'timeZone' ? ['UTC', 'America/New_York', 'Europe/London'] : []) as typeof Intl.supportedValuesOf;
		try {
			const pageWithUtc = html('register');
			const utcOptions = [...pageWithUtc.matchAll(/>UTC</g)];
			expect(utcOptions).toHaveLength(1);
		} finally {
			Intl.supportedValuesOf = original;
		}
	});
});

describe('server errors as marginalia', () => {
	it('puts the login failure note on the password field', () => {
		const page = html('login', { message: 'Wrong username or password.' });
		expect(page).toContain('Wrong username or password.');
		expect(page).toMatch(/name="password"[^>]*aria-invalid="true"/);
		expect(page).not.toMatch(/name="username"[^>]*aria-invalid="true"/);
	});

	it('marks the named field invalid on sign-up', () => {
		const page = html('register', {
			message: 'That username is taken. Try another.',
			field: 'username'
		});
		expect(page).toContain('That username is taken. Try another.');
		expect(page).toMatch(/name="username"[^>]*aria-invalid="true"/);
		expect(page).not.toMatch(/name="email"[^>]*aria-invalid="true"/);
	});

	it('puts non-field sign-up errors on the form note', () => {
		const page = html('register', { message: 'This instance is not accepting sign-ups.' });
		expect(page).toContain('This instance is not accepting sign-ups.');
		expect(page).not.toMatch(/aria-invalid="true"/);
	});

	it('echoes typed values back into the fields', () => {
		const page = html('login', {
			message: 'Wrong username or password.',
			values: { username: 'jdoe' }
		});
		expect(page).toMatch(/name="username"[^>]*value="jdoe"/);
	});
});
