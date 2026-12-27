import { deserialize } from '$app/forms';

export interface PostResult<T> {
	ok: boolean;
	data?: T;
	message?: string;
}

export async function postData<T>(name: string, entries: [string, string][]): Promise<PostResult<T>> {
	const form = new FormData();
	for (const [key, value] of entries) form.append(key, value);
	try {
		const res = await fetch(`?/${name}`, {
			method: 'POST',
			body: form,
			headers: { 'x-sveltekit-invalidated': '01' }
		});
		const text = await res.text();
		try {
			const parsed = deserialize(text) as { type: string; data?: unknown };
			if (parsed.type === 'success') return { ok: true, data: parsed.data as T };
			if (parsed.type === 'failure') {
				const data = parsed.data as { message?: unknown } | undefined;
				return { ok: false, message: typeof data?.message === 'string' ? data.message : undefined };
			}
			return { ok: parsed.type === 'redirect' };
		} catch {
			return { ok: res.ok };
		}
	} catch {
		return { ok: false };
	}
}

export async function postAction(name: string, entries: [string, string][]): Promise<boolean> {
	return (await postData(name, entries)).ok;
}
