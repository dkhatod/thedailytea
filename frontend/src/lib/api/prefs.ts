/**
 * The browser's door to the reader's saved settings (ADR-0014).
 *
 * FastAPI is internal, so the call goes through the SvelteKit route in
 * `src/routes/api/reader-prefs`. The answer is honest: true only when the
 * server accepted the settings.
 */
import { toPrefsPayload, type ReaderSettings } from '../reader/settings';

export async function savePrefs(settings: ReaderSettings): Promise<boolean> {
	try {
		const response = await fetch('/api/reader-prefs', {
			method: 'POST',
			headers: { 'content-type': 'application/json' },
			body: JSON.stringify(toPrefsPayload(settings))
		});
		const result = response.ok ? await response.json().catch(() => null) : null;
		return result?.saved === true;
	} catch {
		return false;
	}
}
