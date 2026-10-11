/** Turn one `Set-Cookie` header from the API into arguments for `cookies.set`. */

export interface ParsedCookie {
	name: string;
	value: string;
	options: {
		path: string;
		httpOnly: boolean;
		secure: boolean;
		sameSite?: 'lax' | 'strict' | 'none';
		maxAge?: number;
		domain?: string;
	};
}

export function parseSetCookie(header: string): ParsedCookie | null {
	const [pair, ...attrs] = header.split(';').map((part) => part.trim());
	const eq = pair.indexOf('=');
	if (eq < 1) return null;

	const options: ParsedCookie['options'] = { path: '/', httpOnly: false, secure: false };
	for (const attr of attrs) {
		const [rawKey, ...rest] = attr.split('=');
		const key = rawKey.toLowerCase();
		const val = rest.join('=');
		if (key === 'httponly') options.httpOnly = true;
		else if (key === 'secure') options.secure = true;
		else if (key === 'path') options.path = val || '/';
		else if (key === 'domain') options.domain = val;
		else if (key === 'max-age' && /^-?\d+$/.test(val)) options.maxAge = Number(val);
		else if (key === 'samesite') {
			const same = val.toLowerCase();
			if (same === 'lax' || same === 'strict' || same === 'none') options.sameSite = same;
		}
	}
	return { name: pair.slice(0, eq), value: pair.slice(eq + 1), options };
}
