import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const css = readFileSync(new URL("./primitive.css", import.meta.url), "utf8");

/** One class's own declaration block, never a modifier's and never a descendant's. */
function block(name: string): string {
	const at = css.indexOf(`.${name} {`);
	expect(at, `.${name} has a rule of its own`).toBeGreaterThan(-1);
	return css.slice(at, css.indexOf("}", at));
}

describe("the page dismissal control is scoped to page primitives", () => {
	it("qualifies every .not-this-one rule with .curated-text", () => {
		const selectors = [...css.matchAll(/([^{}]+)\{/g)]
			.map((match) => match[1].trim())
			.filter((selector) => selector.includes(".not-this-one"));
		expect(selectors.length).toBeGreaterThan(0);
		for (const selector of selectors) {
			for (const part of selector.split(",")) {
				expect(part.trim()).toContain(".curated-text");
			}
		}
	});
});

describe("every drawing primitive stands at the box the plan states", () => {
	// A primitive is one absolutely positioned element at its own x/y, because the plan's box is
	// law. The shape was the one that flowed with the page's words, so a designer's rule printed
	// at the page's origin instead of its box (FD1b: the atelier's episode box).
	for (const name of ["curated-text", "curated-picture", "curated-shape"]) {
		it(`.${name} is absolutely positioned`, () => {
			expect(block(name)).toContain("position: absolute");
		});
	}
});
