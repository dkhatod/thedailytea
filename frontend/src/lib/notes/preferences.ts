/** Account appearance and device-only geometry (ADR-0026). Never note content. */
export interface NotebookView {
	theme: 'light' | 'sepia' | 'night';
	density: 'comfortable' | 'compact';
	accent: 'default' | 'blue' | 'sage' | 'plum';
	font: 'serif' | 'sans' | 'mono';
	size: number;
	width: 'focused' | 'full';
	sourceMode: boolean;
	libraryOpen: boolean | null;
	marginOpen: boolean | null;
	marginWidth: number;
	/** The library's sort; null is "last edited", the server's own order. */
	sortBy: 'edited' | 'created' | 'title' | null;
}

export function defaultView(): NotebookView {
	return { theme: 'light', density: 'comfortable', accent: 'default', font: 'serif', size: 19, width: 'focused', sourceMode: false, libraryOpen: null, marginOpen: null, marginWidth: 380, sortBy: null };
}

/** Whitelist each field: old, corrupt or denied storage must never block the editor. */
export function readView(raw: string | null): NotebookView {
	const view = defaultView();
	try {
		const value: unknown = JSON.parse(raw ?? 'null');
		if (!value || typeof value !== 'object' || Array.isArray(value)) return view;
		if ('theme' in value && (value.theme === 'light' || value.theme === 'sepia' || value.theme === 'night')) view.theme = value.theme;
		if ('density' in value && (value.density === 'comfortable' || value.density === 'compact')) view.density = value.density;
		if ('accent' in value && (value.accent === 'default' || value.accent === 'blue' || value.accent === 'sage' || value.accent === 'plum')) view.accent = value.accent;
		if ('font' in value && (value.font === 'serif' || value.font === 'sans' || value.font === 'mono')) view.font = value.font;
		if ('width' in value && (value.width === 'focused' || value.width === 'full')) view.width = value.width;
		if ('size' in value && typeof value.size === 'number' && Number.isInteger(value.size) && value.size >= 15 && value.size <= 25) view.size = value.size;
		if ('sourceMode' in value && typeof value.sourceMode === 'boolean') view.sourceMode = value.sourceMode;
		if ('libraryOpen' in value && typeof value.libraryOpen === 'boolean') view.libraryOpen = value.libraryOpen;
		if ('marginOpen' in value && typeof value.marginOpen === 'boolean') view.marginOpen = value.marginOpen;
		if ('marginWidth' in value && typeof value.marginWidth === 'number' && Number.isFinite(value.marginWidth) && value.marginWidth >= 240 && value.marginWidth <= 560) view.marginWidth = value.marginWidth;
		if ('sortBy' in value && (value.sortBy === 'edited' || value.sortBy === 'created' || value.sortBy === 'title')) view.sortBy = value.sortBy;
	} catch {
		// Invalid JSON is an optional preference failure, not a note failure.
	}
	return view;
}

export type AccountAppearance = Omit<NotebookView, 'libraryOpen' | 'marginOpen' | 'marginWidth' | 'sortBy'>;
export type DeviceLayout = Pick<NotebookView, 'libraryOpen' | 'marginOpen' | 'marginWidth' | 'sortBy'>;

export interface PreferenceRecord {
	userId: string;
	saved: boolean;
	appearance: AccountAppearance;
	etag?: string;
}

/** Explicit projections keep content and device geometry out of account writes. */
export function accountAppearance(view: AccountAppearance): AccountAppearance {
	const { theme, density, accent, font, size, width, sourceMode } = view;
	return { theme, density, accent, font, size, width, sourceMode };
}

export function deviceLayout(view: DeviceLayout): DeviceLayout {
	return { libraryOpen: view.libraryOpen, marginOpen: view.marginOpen, marginWidth: view.marginWidth, sortBy: view.sortBy };
}

export function deviceStorageKey(userId: string): string {
	return `tdt-notebook-device:${encodeURIComponent(userId)}`;
}

export function readDeviceLayout(raw: string | null): DeviceLayout {
	return deviceLayout(readView(raw));
}

/** The old unscoped key is offered for explicit import, never silently adopted. */
export function legacyAppearance(raw: string | null): AccountAppearance | null {
	try {
		const value: unknown = JSON.parse(raw ?? 'null');
		if (!isRecord(value)) return null;
		const appearance = accountAppearance(readView(raw));
		return Object.entries(appearance).some(([key, valid]) => value[key] === valid) ? appearance : null;
	} catch {
		return null;
	}
}

export function toPayload(view: AccountAppearance): Record<string, unknown> {
	const { sourceMode, ...appearance } = accountAppearance(view);
	return { ...appearance, source_mode: sourceMode };
}

/** Wire data is strict. A broken 200 response must not become saved defaults. */
export function decodePreferences(value: unknown, etag?: string): PreferenceRecord | null {
	if (!isRecord(value) || typeof value.user_id !== 'string' || !value.user_id || typeof value.saved !== 'boolean' || !isRecord(value.preferences)) return null;
	const payload = value.preferences;
	const input = { ...payload, sourceMode: payload.source_mode };
	const appearance = accountAppearance(readView(JSON.stringify(input)));
	if (!Object.entries(appearance).every(([key, valid]) => input[key as keyof typeof input] === valid)) return null;
	return { userId: value.user_id, saved: value.saved, appearance, ...(etag ? { etag } : {}) };
}

function isRecord(value: unknown): value is Record<string, unknown> {
	return value !== null && typeof value === 'object' && !Array.isArray(value);
}

export const writingFonts = {
	serif: "'Source Serif 4', Georgia, serif",
	sans: "system-ui, -apple-system, sans-serif",
	mono: 'ui-monospace, SFMono-Regular, Consolas, monospace'
};

export function accentColor(view: NotebookView): string | undefined {
	if (view.accent === 'default') return undefined; // Keep each study theme's own accent.
	const colors = {
		blue: ['#285c9d', '#95bffa'],
		sage: ['#326448', '#a1c9a9'],
		plum: ['#70519a', '#c6ace9']
	};
	return colors[view.accent][view.theme === 'night' ? 1 : 0];
}
