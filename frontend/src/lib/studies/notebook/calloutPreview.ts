import { RangeSetBuilder } from '@codemirror/state';
import { Decoration, EditorView, ViewPlugin, type DecorationSet, type ViewUpdate } from '@codemirror/view';

/**
 * Obsidian-style callouts inside Live Preview.
 *
 * The document stays plain Markdown: these are decorations only, so copy, save
 * and round-trip are untouched. `> [!question] Title` and the `>` lines under it
 * read as one tinted block with a bold title. The `[!type]` marker is hidden
 * while the caret is elsewhere and reappears when you edit that line, which is
 * the only way to keep the block editable without a second document.
 */
const body = Decoration.line({ class: 'cm-callout' });
const head = Decoration.line({ class: 'cm-callout cm-callout-head' });
const hidden = Decoration.replace({});
const marker = /^>\s*\[![a-zA-Z-]+\]\s?/;

function build(view: EditorView): DecorationSet {
	const builder = new RangeSetBuilder<Decoration>();
	const doc = view.state.doc;
	const ranges = view.state.selection.ranges;
	const editing = (line: { from: number; to: number }) => ranges.some((range) => range.from <= line.to && range.to >= line.from);
	for (const { from, to } of view.visibleRanges) {
		let position = from;
		while (position <= to && position <= doc.length) {
			const current = doc.lineAt(position);
			if (marker.test(current.text)) {
				builder.add(current.from, current.from, head);
				// Hide the whole `> [!type] ` prefix so the title reads as a heading.
				if (!editing(current)) builder.add(current.from, current.from + marker.exec(current.text)![0].length, hidden);
			} else if (current.text.startsWith('>')) {
				builder.add(current.from, current.from, body);
				// The quote marker is syntax, not content: hide it unless you are editing the line.
				if (!editing(current)) builder.add(current.from, current.from + 2, hidden);
			}
			position = current.to + 1;
		}
	}
	return builder.finish();
}

export const calloutPreview = ViewPlugin.fromClass(
	class {
		decorations: DecorationSet;
		constructor(view: EditorView) {
			this.decorations = build(view);
		}
		update(update: ViewUpdate) {
			if (update.docChanged || update.viewportChanged || update.selectionSet) this.decorations = build(update.view);
		}
	},
	{ decorations: (value) => value.decorations }
);
