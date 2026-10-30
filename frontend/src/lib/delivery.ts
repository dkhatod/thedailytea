import { getContext, setContext } from 'svelte';

export const DELIVERY_STORAGE_KEY = 'tdt-delivery-v1';

// Each root layout owns its fallback. No mutable state is shared by SSR requests.
export function createDeliveryLifecycle(storage: () => Pick<Storage, 'getItem' | 'setItem'>) {
	let visited = false;
	const consumed = new Set<string>();
	return {
		claim(authEntry?: string): boolean {
			try {
				const saved = storage().getItem(DELIVERY_STORAGE_KEY);
				if (saved) {
					visited = true;
					const entries: unknown = JSON.parse(saved);
										if (Array.isArray(entries)) {
											for (const entry of entries) if (typeof entry === 'string') consumed.add(entry);
										}
				}
			} catch { /* Storage restrictions must not block Home. */ }
			const play = !visited || Boolean(authEntry && !consumed.has(authEntry));
			visited = true;
			if (authEntry) consumed.add(authEntry);
			try {
				storage().setItem(DELIVERY_STORAGE_KEY, JSON.stringify([...consumed]));
			} catch { /* Keep the layout-instance fallback for client navigation. */ }
			return play;
		}
	};
}

const key = Symbol('delivery-lifecycle');
export function provideDeliveryLifecycle(lifecycle: ReturnType<typeof createDeliveryLifecycle>) {
	setContext(key, lifecycle);
}
export function getDeliveryLifecycle() {
	return getContext<ReturnType<typeof createDeliveryLifecycle>>(key)
		?? createDeliveryLifecycle(() => window.sessionStorage);
}
