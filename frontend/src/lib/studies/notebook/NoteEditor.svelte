<script lang="ts">
	import { onMount, untrack } from 'svelte';
	import { Compartment, EditorState, Transaction, type Extension } from '@codemirror/state';
	import { Decoration, EditorView, keymap, MatchDecorator, ViewPlugin, type DecorationSet, type ViewUpdate } from '@codemirror/view';
	import { defaultKeymap, history, historyKeymap } from '@codemirror/commands';
	import { markdown, markdownKeymap } from '@codemirror/lang-markdown';
	import {
		collapseOnSelectionFacet, editorTheme, livePreviewPlugin, markdownStylePlugin,
		mouseSelectingField, setMouseSelecting
	} from 'codemirror-live-markdown';
	import { calloutPreview } from './calloutPreview';
	import type { NoteEditorHandle } from './editorTypes';

	let { noteId, value, sourceMode, onChange, onKeyDown, onReady }: {
		noteId: string;
		value: string;
		sourceMode: boolean;
		onChange: (value: string, caret: number) => void;
		onKeyDown?: (event: KeyboardEvent) => void;
		onReady: (handle: NoteEditorHandle | undefined) => void;
	} = $props();

	let host: HTMLDivElement;
	let view: EditorView | undefined;
	let currentId: string;
	let currentSourceMode: boolean;
	let syncing = false;
	// The package's markdown rule treats [[Title]] as [Title] plus a stray bracket,
	// so underline only the inner part. This marks the whole link instead.
	const wikilinkMatcher = new MatchDecorator({
		regexp: /\[\[[^\]\n]+\]\]/g,
		decoration: Decoration.mark({ class: 'cm-wikilink' })
	});
	const wikilinkPlugin = ViewPlugin.fromClass(
		class {
			decorations: DecorationSet;
			constructor(view: EditorView) {
				this.decorations = wikilinkMatcher.createDeco(view);
			}
			update(update: ViewUpdate) {
				this.decorations = wikilinkMatcher.updateDeco(update, this.decorations);
			}
		},
		{ decorations: (plugin) => plugin.decorations }
	);

	const preview = new Compartment();
	// Tab-lifetime only: state (including undo) never crosses component/SSR boundaries.
	const states = new Map<string, { state: EditorState; scroll: number }>();
	const previewExtensions: Extension = [
		collapseOnSelectionFacet.of(true), livePreviewPlugin, markdownStylePlugin, calloutPreview, editorTheme
	];

	function makeState(doc: string): EditorState {
		return EditorState.create({ doc, extensions: [
			markdown(), history(), mouseSelectingField,
			keymap.of([...historyKeymap, ...markdownKeymap, ...defaultKeymap]),
			EditorView.lineWrapping, wikilinkPlugin,
			EditorView.contentAttributes.of({ 'aria-label': 'Markdown note', 'aria-multiline': 'true' }),
			preview.of(sourceMode ? [] : previewExtensions),
			EditorView.domEventHandlers({
				keydown(event) { onKeyDown?.(event); return event.defaultPrevented; },
				mousedown(_event, editor) { editor.dispatch({ effects: setMouseSelecting.of(true) }); }
			}),
			EditorView.updateListener.of((update) => {
				if (!syncing && (update.docChanged || update.selectionSet)) {
					onChange(update.state.doc.toString(), update.state.selection.main.head);
				}
			})
		] });
	}

	onMount(() => {
		currentId = noteId;
		currentSourceMode = sourceMode;
		view = new EditorView({ state: makeState(value), parent: host });
		const handle: NoteEditorHandle = {
			focus(options) { view?.contentDOM.focus(options); },
			setSelectionRange(start, end) {
				if (!view) return;
				const clamp = (position: number) => Math.max(0, Math.min(position, view!.state.doc.length));
				view.dispatch({ selection: { anchor: clamp(start), head: clamp(end) } });
			},
			caretRect() {
				if (!view) return undefined;
				const rect = view.coordsAtPos(view.state.selection.main.head);
				return rect ? { left: rect.left, top: rect.top, bottom: rect.bottom } : undefined;
			},
			get selectionStart() { return view?.state.selection.main.from ?? 0; },
			get selectionEnd() { return view?.state.selection.main.to ?? 0; },
			get scrollTop() { return view?.scrollDOM.scrollTop ?? 0; },
			set scrollTop(top) { if (view) view.scrollDOM.scrollTop = top; }
		};
		const finishSelection = () => view?.dispatch({ effects: setMouseSelecting.of(false) });
		document.addEventListener('mouseup', finishSelection);
		onReady(handle);
		return () => {
			document.removeEventListener('mouseup', finishSelection);
			onReady(undefined);
			view?.destroy();
			view = undefined;
			states.clear();
		};
	});

	// Synchronize the imperative editor, not Svelte state. Reconfigure in place so
	// source/preview toggles and parent value echoes do not destroy undo history.
	$effect(() => {
		const id = noteId;
		const doc = value;
		const raw = sourceMode;
		untrack(() => {
			if (!view) return;
			syncing = true;
			try {
				if (id !== currentId) {
					states.set(currentId, { state: view.state, scroll: view.scrollDOM.scrollTop });
					const saved = states.get(id);
					// Restore history and scroll only when the cached document still
					// matches the note: a body that changed while the note was closed
					// (a reload, a migration, a reference opened over it) must win.
					view.setState(saved && saved.state.doc.toString() === doc ? saved.state : makeState(doc));
					view.scrollDOM.scrollTop = saved?.scroll ?? 0;
					currentId = id;
				}
				// Reconfigure even restored states: each note may have last used another mode.
				if (raw !== currentSourceMode || view.state.facet(collapseOnSelectionFacet) === raw) {
					view.dispatch({ effects: preview.reconfigure(raw ? [] : previewExtensions) });
					currentSourceMode = raw;
				}
				if (view.state.doc.toString() !== doc) {
					view.dispatch({
						changes: { from: 0, to: view.state.doc.length, insert: doc },
						annotations: Transaction.addToHistory.of(false)
					});
				}
			} finally { syncing = false; }
		});
	});
</script>

<div class={sourceMode ? 'note-editor source' : 'note-editor'} bind:this={host}></div>

<style>
	.note-editor { min-height: 20rem; height: 100%; font: var(--notebook-writing-size, 19px)/1.8 var(--notebook-writing-font, 'Source Serif 4', Georgia, serif); }
	.note-editor.source { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: var(--notebook-writing-size, 15px); }
	.note-editor :global(.cm-editor) { height: 100%; min-height: 20rem; background: transparent; color: inherit; font: inherit; }
	.note-editor :global(.cm-scroller) { font: inherit; line-height: 1.8; overflow: auto; }
	.note-editor :global(.cm-content) { padding: 16px 0 100px; caret-color: currentColor; font: inherit; }
	.note-editor :global(.cm-line) { padding: 0 4px; }
	.note-editor :global(.cm-focused) { outline: none; }
	.note-editor :global(.cm-cursor) { border-left-color: currentColor; }
</style>
