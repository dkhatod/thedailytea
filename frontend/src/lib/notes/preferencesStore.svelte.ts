/** Account appearance only. Geometry stays in the browser; writing uses NoteQueue. */
import { accountAppearance, decodePreferences, defaultView, toPayload, type AccountAppearance, type PreferenceRecord } from './preferences';

type Status = 'ready' | 'saved' | 'loading' | 'saving' | 'load-error' | 'save-error';
type Write = { appearance: AccountAppearance };

export class NotebookPreferences {
	appearance = $state<AccountAppearance>(accountAppearance(defaultView()));
	userId = $state<string | null>(null);
	hasSaved = $state(false);
	status = $state<Status>('load-error');
	private pending: Write | null = null;
	private running: Promise<void> | null = null;
	private readonly fetcher: typeof fetch;

	constructor(initial: PreferenceRecord | null, fetcher: typeof fetch = fetch) {
		this.fetcher = fetcher;
		if (initial) this.adopt(initial);
	}

	get ready(): boolean {
		return this.userId !== null && this.status !== 'loading';
	}

	edit(patch: Partial<AccountAppearance>): Promise<void> {
		if (!this.ready) return Promise.resolve();
		const next = accountAppearance({ ...this.appearance, ...patch });
		if (JSON.stringify(next) === JSON.stringify(this.appearance)) return Promise.resolve();
		this.appearance = next;
		this.pending = { appearance: next };
		this.status = 'saving';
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
		this.status = record.saved ? 'saved' : 'ready';
	}

	private async request(write?: Write): Promise<PreferenceRecord> {
		const response = await this.fetcher('/api/notebook/prefs', write ? {
			method: 'PUT', headers: { 'content-type': 'application/json' }, body: JSON.stringify(toPayload(write.appearance))
		} : { method: 'GET' });
		if (!response.ok) throw new Error('Preferences unavailable');
		const record = decodePreferences(await response.json());
		if (!record || (write && (!record.saved || record.userId !== this.userId))) throw new Error('Invalid preference response');
		return record;
	}

	private flush(): Promise<void> {
		if (this.running) return this.running;
		this.running = this.drain().finally(() => {
			this.running = null;
			// An edit arriving as the previous promise settles must not be stranded.
			if (this.pending && this.status !== 'save-error') void this.flush();
		});
		return this.running;
	}

	private async drain(): Promise<void> {
		while (this.pending) {
			const write = this.pending;
			this.pending = null;
			this.status = 'saving';
			try {
				await this.request(write);
				this.hasSaved = true;
			} catch {
				this.pending ??= write;
				this.status = 'save-error';
				return;
			}
		}
		this.status = 'saved';
	}
}
