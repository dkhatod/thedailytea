/**
 * The live recipe desk (ADR-0069): one page held open, answered on every edit.
 *
 * Reading a page and asking it questions are different costs, so they are two
 * requests. `read()` fetches once and keeps the document open; `changed()` asks
 * the open page again, debounced, with one probe in flight at a time. The newest
 * edit always wins, and a cold page is a re-read rather than an error the reader
 * has to clear.
 *
 * This class owns the draft recipe and the page it points at. Nothing else holds
 * either, so a suggestion and a keystroke land in the same place.
 */
import {
	RECIPE_FIELDS,
	pageFailure,
	type FieldPick,
	type FieldStatus,
	type InspectedPage,
	type ItemCandidate,
	type RecipeConfig,
	type RecipeField,
	type RecipePreviewItem,
	type ProbedPage
} from './recipe';

/** Long enough that a typed word is one question, short enough to feel live. */
const PROBE_DELAY_MS = 240;

const REQUIRED_KEYS = new Set(RECIPE_FIELDS.filter((field) => field.required).map((field) => field.key));

type DeskStatus = 'idle' | 'reading' | 'ready' | 'failed';

async function post<T>(path: string, body: unknown, signal?: AbortSignal): Promise<T> {
	const response = await fetch(path, {
		method: 'POST',
		headers: { 'content-type': 'application/json' },
		body: JSON.stringify(body),
		signal
	});
	const payload = await response.json().catch(() => null);
	if (!response.ok) {
		const detail = payload && typeof payload === 'object' && 'detail' in payload ? String(payload.detail) : '';
		throw Object.assign(new Error(detail || `http ${response.status}`), {
			code: payload && typeof payload === 'object' && 'code' in payload ? String(payload.code) : null
		});
	}
	return payload as T;
}

export class RecipeDesk {
	/** The recipe being written. The form and the suggestions both edit this. */
	config = $state<RecipeConfig>({ url: '', items: '', fields: {} });

	status = $state<DeskStatus>('idle');
	reading = $state(false);
	asking = $state(false);
	error = $state<string | null>(null);
	/** A page too large to hold open still previews; it just cannot answer live. */
	live = $state(true);
	/** The address was edited, so the proof on screen belongs to another page. */
	stale = $state(false);

	token = $state<string | null>(null);
	pageUrl = $state('');
	items = $state<RecipePreviewItem[]>([]);
	pageItemCount = $state(0);
	fieldStatus = $state<Record<string, FieldStatus>>({});
	candidates = $state<ItemCandidate[]>([]);
	picks = $state<Record<string, FieldPick[]>>({});
	readMs = $state(0);
	askMs = $state(0);
	/** Bumped when new results land, so the surface can show that it changed. */
	turn = $state(0);

	#timer: ReturnType<typeof setTimeout> | null = null;
	#inflight = false;
	/** An edit arrived while a probe was in flight; it has to run after it. */
	#wanted = false;
	#pendingOutline = true;
	#sequence = 0;

	constructor(config: RecipeConfig) {
		this.config = config;
	}

	get ready(): boolean {
		return this.status === 'ready';
	}

	/** The item selector last answered, so an outline is only asked for when it changes. */
	#answeredItems: string | null = null;

	/** Read the page once and hold it open. */
	async read(): Promise<void> {
		const url = this.config.url.trim();
		if (!url) {
			this.error = 'Add the page address first.';
			this.status = 'failed';
			return;
		}
		this.#cancelTimer();
		this.reading = true;
		this.status = 'reading';
		this.error = null;
		const sequence = ++this.#sequence;
		try {
			const page = await post<InspectedPage>('/api/recipes/inspect', {
				url,
				mode: this.config.mode === 'render' ? 'render' : 'http'
			});
			if (sequence !== this.#sequence) return;
			this.token = page.token;
			this.live = page.live;
			this.pageUrl = page.page_url;
			this.readMs = page.elapsed_ms;
			this.candidates = page.items;
			this.picks = {};
			this.items = [];
			this.pageItemCount = 0;
			this.fieldStatus = {};
			this.#answeredItems = null;
			this.stale = false;
			this.status = 'ready';
			if (!page.live) {
				this.error = 'This page is too big to keep open, so it answers in one pass.';
			}
			await this.#ask(true);
		} catch (failure) {
			if (sequence !== this.#sequence) return;
			this.status = 'failed';
			this.error = pageFailure(messageOf(failure));
		} finally {
			if (sequence === this.#sequence) this.reading = false;
		}
	}

	/** Something in the recipe changed. Ask the open page again, quietly. */
	changed(): void {
		if (!this.live) return;
		if (this.token === null) {
			this.status = this.status === 'idle' ? 'idle' : this.status;
			return;
		}
		this.#wanted = true;
		this.#cancelTimer();
		this.#timer = setTimeout(() => void this.#ask(false), PROBE_DELAY_MS);
	}

	/** Ask immediately, for a pick that the reader expects to land at once. */
	async now(): Promise<void> {
		this.#cancelTimer();
		await this.#ask(false);
	}

	setPage(patch: { url?: string; items?: string; mode?: 'http' | 'render'; limit?: number }): void {
		if (patch.url !== undefined) {
			this.config.url = patch.url;
			this.#noticeAddress();
		}
		if (patch.mode !== undefined) this.config.mode = patch.mode;
		if (patch.limit !== undefined) this.config.limit = patch.limit;
		if (patch.items !== undefined && patch.items !== this.config.items) {
			this.config.items = patch.items;
			this.#pendingOutline = true;
		}
	}

	setField(key: string, patch: Partial<RecipeField>): void {
		const current = this.config.fields[key] ?? { selector: '', required: REQUIRED_KEYS.has(key) };
		this.config.fields[key] = { ...current, ...patch };
		if (patch.selector !== undefined) this.#pendingOutline = true;
	}

	/** Add a field to the recipe, or take it out. Title and link always stay in. */
	toggleField(key: string, present: boolean): void {
		if (!present && !REQUIRED_KEYS.has(key)) {
			const { [key]: _dropped, ...rest } = this.config.fields;
			this.config.fields = rest;
			return;
		}
		if (present && !this.config.fields[key]) {
			this.config.fields[key] = { selector: '', required: REQUIRED_KEYS.has(key) };
		}
	}

	pickItems(candidate: ItemCandidate): void {
		this.config.items = candidate.selector;
		this.#pendingOutline = true;
		this.changed();
		void this.now();
	}

	pickField(key: string, pick: FieldPick): void {
		this.config.fields[key] = {
			selector: pick.selector,
			...(pick.attr ? { attr: pick.attr } : {}),
			...(pick.html ? { html: true } : {}),
			required: REQUIRED_KEYS.has(key)
		};
		this.changed();
		void this.now();
	}

	#cancelTimer(): void {
		if (this.#timer !== null) {
			clearTimeout(this.#timer);
			this.#timer = null;
		}
	}

	/** A different address is a different page, so the proof on screen is void. */
	#noticeAddress(): void {
		if (this.pageUrl && this.config.url.trim() !== this.pageUrl) {
			this.stale = true;
			this.#cancelTimer();
			this.#wanted = false;
		}
	}

	async #ask(force: boolean): Promise<void> {
		if (this.token === null || this.#inflight) return;
		if (this.pageUrl && this.config.url.trim() !== this.pageUrl) {
			// Answering would describe a page the form no longer points at.
			this.#noticeAddress();
			return;
		}
		const outline = force || this.#pendingOutline || this.#answeredItems !== this.config.items;
		const sequence = this.#sequence;
		this.#inflight = true;
		this.#wanted = false;
		this.asking = true;
		try {
			const answer = await post<ProbedPage>('/api/recipes/probe', {
				token: this.token,
				recipe: documentOf(this.config),
				outline
			});
			if (sequence !== this.#sequence) return;
			this.#absorb(answer);
		} catch (failure) {
			if (sequence !== this.#sequence) return;
			const code = (failure as { code?: string | null }).code ?? null;
			if (code === 'page_expired') {
				// The page closed under us. Read it again, once, then answer.
				this.#inflight = false;
				this.asking = false;
				await this.read();
				return;
			}
			// Keep the last good result on screen: an invalid selector should not
			// wipe the reader's work, it should name the mistake.
			this.error = pageFailure(messageOf(failure));
			if (this.status === 'idle') this.status = 'failed';
		} finally {
			this.#inflight = false;
			this.asking = false;
			// An edit that arrived mid-probe is the newest intent, so it runs now.
			if (this.#wanted && sequence === this.#sequence) {
				this.#wanted = false;
				void this.#ask(false);
			}
		}
	}

	#absorb(answer: ProbedPage): void {
		this.error = null;
		this.status = 'ready';
		this.stale = false;
		this.items = answer.items;
		this.pageItemCount = answer.page_item_count;
		this.fieldStatus = answer.field_status;
		this.askMs = answer.elapsed_ms;
		this.#answeredItems = this.config.items;
		this.#pendingOutline = false;
		if (answer.outline) {
			this.candidates = answer.outline.items;
			this.picks = answer.outline.fields;
		}
		this.turn += 1;
	}
}

function messageOf(failure: unknown): string {
	return failure instanceof Error ? failure.message : String(failure);
}

/** The document the API validates, built from the recipe the surface holds. */
function documentOf(config: RecipeConfig): Record<string, unknown> {
	const fields: Record<string, unknown> = {};
	for (const definition of RECIPE_FIELDS) {
		const field = config.fields[definition.key];
		const selector = (field?.selector ?? '').trim();
		if (!selector) continue;
		fields[definition.key] = {
			selector,
			...(field?.attr ? { attr: field.attr } : {}),
			...(field?.html ? { html: true } : {}),
			...(field?.required === false ? { required: false } : {})
		};
	}
	return {
		url: config.url.trim(),
		items: config.items.trim(),
		mode: config.mode === 'render' ? 'render' : 'http',
		limit: config.limit ?? 50,
		fields
	};
}

/** A recipe as the desk starts from: the saved one, or a draft the API refused. */
export function deskConfig(config: RecipeConfig): RecipeConfig {
	const fields: RecipeConfig['fields'] = {};
	for (const definition of RECIPE_FIELDS) {
		const field = config.fields[definition.key];
		if (!field?.selector) continue;
		fields[definition.key] = { ...field };
	}
	return {
		url: config.url ?? '',
		items: config.items ?? '',
		mode: config.mode === 'render' ? 'render' : 'http',
		limit: config.limit ?? 50,
		fields
	};
}
