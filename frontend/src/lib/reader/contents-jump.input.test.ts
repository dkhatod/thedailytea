import { afterEach, describe, expect, it, vi } from "vitest";

// The jump is the command's job; this module's job is to choose it. The command is mocked so
// the test names the reader's decision (which page a press turns to), not the camera's move.
vi.mock("./commands/navigate");

import { jumpTo } from "./commands/navigate";
import { onArticleClick } from "./input";
import type { ReaderState } from "./state.svelte";

/** A contents row: it states the page a press turns to, and names no item. */
function row(pageRef: string | null) {
	const control = {
		attribute: pageRef,
		getAttribute(name: string) {
			return name === "data-page-ref" ? this.attribute : null;
		},
		focus: vi.fn(),
	};
	const target = {
		closest: (selector: string) => (selector === "[data-page-ref]" ? control : null),
	};
	return { control, target };
}

function reader(overrides: Record<string, unknown> = {}) {
	return {
		openItem: null,
		gallery: false,
		...overrides,
	} as unknown as ReaderState;
}

describe("a press on a contents row", () => {
	afterEach(() => vi.mocked(jumpTo).mockClear());

	it("turns to the page the plan states, under the key the plan mints", () => {
		const { control, target } = row("4");
		const r = reader();
		onArticleClick(r, { target } as unknown as MouseEvent);
		expect(jumpTo).toHaveBeenCalledWith(r, "P4");
		expect(control.focus).toHaveBeenCalled();
	});

	it("does nothing for a row the edition gave no page", () => {
		onArticleClick(reader(), { target: row("0").target } as unknown as MouseEvent);
		expect(jumpTo).not.toHaveBeenCalled();
	});

	it("leaves the row alone while an article or the gallery is open", () => {
		onArticleClick(reader({ openItem: {} }), {
			target: row("4").target,
		} as unknown as MouseEvent);
		onArticleClick(reader({ gallery: true }), {
			target: row("4").target,
		} as unknown as MouseEvent);
		expect(jumpTo).not.toHaveBeenCalled();
	});

	it("opens the story when a row is both a story and a page", () => {
		// A feature row names its item and its page: a press on it opens the read, because the
		// article control is the promise the paper made first (`onArticleClick`'s order).
		const openArticle = vi.fn();
		const control = {
			getAttribute(name: string) {
				return name === "data-article-control" ? "story" : "4";
			},
			focus: vi.fn(),
		};
		const target = {
			closest: (selector: string) =>
				selector === "[data-article-control]" || selector === "[data-page-ref]"
					? control
					: null,
		};
		const r = reader({
			edition: { items: [{ itemId: "story" }] },
			openArticle,
		});
		onArticleClick(r, { target } as unknown as MouseEvent);
		expect(openArticle).toHaveBeenCalled();
		expect(jumpTo).not.toHaveBeenCalled();
	});
});
