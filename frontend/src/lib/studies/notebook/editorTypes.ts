/** Imperative bridge for the notebook study; positions are Markdown UTF-16 offsets. */
export interface NoteEditorHandle {
	focus(options?: FocusOptions): void;
	setSelectionRange(start: number, end: number): void;
	readonly selectionStart: number;
	readonly selectionEnd: number;
	scrollTop: number;
}
