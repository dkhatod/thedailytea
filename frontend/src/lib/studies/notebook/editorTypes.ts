/** Imperative bridge for the notebook study; positions are Markdown UTF-16 offsets. */
export interface NoteEditorHandle {
	/** Screen position of the caret, so popovers can sit beside the typing. */
	caretRect?: () => { left: number; top: number; bottom: number } | undefined;
	focus(options?: FocusOptions): void;
	setSelectionRange(start: number, end: number): void;
	readonly selectionStart: number;
	readonly selectionEnd: number;
	scrollTop: number;
}
