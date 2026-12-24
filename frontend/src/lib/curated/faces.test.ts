import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { render } from "svelte/server";
import { faceVar, scopes } from "./faces";
import type { ReaderPage, ReaderPagePlan, Palette } from "./page-plan";
import PageView from "./Page.svelte";

const palette: Palette = {
	stock: "#31423a",
	accent: "#e0b26a",
	accent_paper: "#876223",
	paper: "#f2eee4",
	ink: "#1b1a17",
	chalk: "#efe9db",
	soft: "#807968"
};

function plan(section?: string): ReaderPagePlan {
	const page: ReaderPage = { n: 1, role: "body", section, primitives: [] };
	return {
		schema_version: "5",
		edition_id: "fixture",
		frame_id: "a4",
		palette,
		pages: [page]
	};
}

describe("the page's faces come from the style's rows", () => {
	it("reads a movement's own role through its scope, the house hand after it", () => {
		expect(faceVar("display", "watching")).toBe(
			"var(--curated-face-watching-display, var(--curated-face-display))"
		);
	});

	it("reads a subsection's own scope, then its movement's, then the house hand", () => {
		expect(scopes("watching.youtube")).toEqual(["watching-youtube", "watching"]);
		expect(faceVar("native", "watching.youtube")).toBe(
			"var(--curated-face-watching-youtube-native, " +
				"var(--curated-face-watching-native, var(--curated-face-native)))"
		);
	});

	it("leaves a page with no section on the house hand alone", () => {
		expect(faceVar("numeral")).toBe("var(--curated-face-numeral)");
		expect(scopes(null)).toEqual([]);
	});

	it("prints the scope variables on the page element", () => {
		const { body } = render(PageView, {
			props: { page: plan("watching").pages[0], plan: plan("watching"), frame: frameOf() }
		});
		expect(body).toContain(
			"--curated-face-display: var(--curated-face-watching-display, var(--curated-face-display))"
		);
		expect(body).toContain(
			"--curated-face-native: var(--curated-face-watching-native, var(--curated-face-native))"
		);
	});

	it("never states a family in the components: the CSS is the only author", () => {
		for (const name of ["./Page.svelte", "./Primitive.svelte"]) {
			const source = readFileSync(new URL(name, import.meta.url), "utf8");
			expect(source, `${name} names a shipped family`).not.toMatch(/'curated-[a-z0-9-]+'/);
		}
	});
});

function frameOf() {
	return {
		frame_id: "a4" as const,
		dpi: 96,
		width_px: 794,
		height_px: 1123,
		margin_left_px: 56,
		margin_right_px: 56,
		margin_top_px: 56,
		margin_bottom_px: 104,
		columns_px: 12,
		gutter_px: 12,
		line_px: 12,
		folio_bottom_px: 30,
		insets: { top_px: 56, bottom_px: 30 }
	};
}
