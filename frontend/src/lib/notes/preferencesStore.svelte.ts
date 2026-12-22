/** Account appearance only. Geometry stays in the browser; writing uses NoteQueue. */
import { accountAppearance, decodePreferences, defaultView, toPayload, type AccountAppearance, type PreferenceRecord } from './preferences';
import { validStrongEtag } from '../weather/preferences';

type Status = 'ready' | 'saved' | 'loading' | 'saving' | 'load-error' | 'save-error';
type Write = { appearance: AccountAppearance; onlyIfUnset: boolean };

export class NotebookPreferences {
	appearance = $state<AccountAppearance>(accountAppearance(defaultView()));
	userId = $state<string | null>(null);
	hasSaved = $state(false);
	status = $state<Status>('load-error');
	private importing = $state(false);
	private etag: string | null = null;
	private pending: Write | null = null;
	private running: Promise<void> | null = null;
	private readonly fetcher: typeof fetch;

	constructor(initial: PreferenceRecord | null, fetcher: typeof fetch = fetch) {
		this.fetcher = fetcher;
		if (initial) this.adopt(initial);
	}

	get ready(): boolean {
		return this.userId !== null && this.status !== 'loading' && !this.importing;
	}

	edit(patch: Partial<AccountAppearance>): Promise<void> {
		if (!this.ready) return Promise.resolve();
		const next = accountAppearance({ ...this.appearance, ...patch });
		if (JSON.stringify(next) === JSON.stringify(this.appearance)) return Promise.resolve();
		this.appearance = next;
		this.pending = { appearance: next, onlyIfUnset: false };
		this.status = 'saving';
		return this.flush();
	}

	importLegacy(appearance: AccountAppearance): Promise<void> {
		if (!this.ready || this.hasSaved || this.pending || this.running) return Promise.resolve();
		this.pending = { appearance: accountAppearance(appearance), onlyIfUnset: true };
		return this.flush();
	}

	async retry(): Promise<void> {
		if (this.status === 'save-error') return this.flush();
		if (this.status !== 'load-error') return;
		this.status = 'loading';
		try {
			this.adopt(await this.request());
		} catch {
			this.status = 'load-error';
		}
	}

	private adopt(record: PreferenceRecord): void {
		this.userId = record.userId;
		this.appearance = record.appearance;
		this.hasSaved = record.saved;
		this.etag = record.etag ?? null;
		this.status = record.saved ? 'saved' : 'ready';
	}

	private async request(write?: Write): Promise<PreferenceRecord> {
		const create = write?.onlyIfUnset || !this.hasSaved;
		if (write && !create && !validStrongEtag(this.etag)) throw new Error('Preferences unavailable');
		const headers: Record<string, string> = write
			? { 'content-type': 'application/json', ...(create ? { 'if-none-match': '*' } : { 'if-match': this.etag! }) }
			: {};
		const response = await this.fetcher('/api/notebook/prefs', write ? {
			method: 'PUT', headers, body: JSON.stringify(toPayload(write.appearance))
		} : { method: 'GET' });
		if (!response.ok) throw new Error('Preferences unavailable');
		const etag = response.headers.get('etag');
		if (!validStrongEtag(etag)) throw new Error('Invalid preference response');
		const record = decodePreferences(await response.json(), etag);
		if (!record || (write && (!record.saved || record.userId !== this.userId))) throw new Error('Invalid preference response');
		return record;
	}

	private flush(): Promise<void> {
		if (this.running) return this.running;
		this.running = this.drain().finally(() => {
			this.running = null;
			if (this.pending && this.status !== 'save-error') void this.flush();
		});
		return this.running;
	}

	private async drain(): Promise<void> {
		while (this.pending) {
			const write = this.pending;
			this.pending = null;
			this.status = 'saving';
			this.importing = write.onlyIfUnset;
			try {
				const record = await this.request(write);
				this.hasSaved = true;
				this.etag = record.etag ?? null;
				if (write.onlyIfUnset) this.appearance = record.appearance;
			} catch {
				this.pending ??= write;
				this.status = 'save-error';
				return;
			} finally {
				this.importing = false;
			}
		}
		this.status = 'saved';
	}
}
