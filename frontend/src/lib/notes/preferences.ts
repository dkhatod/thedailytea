/** Browser-local appearance only. Note content always belongs to the API queue. */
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
}

export function defaultView(): NotebookView {
	return { theme: 'light', density: 'comfortable', accent: 'default', font: 'serif', size: 19, width: 'focused', sourceMode: false, libraryOpen: null, marginOpen: null, marginWidth: 380 };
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
	} catch {
		// Invalid JSON is an optional preference failure, not a note failure.
	}
	return view;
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
