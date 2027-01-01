import { describe, expect, it } from "vitest";
import { render } from "svelte/server";
import { faceRule, nativeStack } from "./native-face";
import type { NativeFace, ReaderPage, ReaderPagePlan, Palette } from "./page-plan";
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

/** The face the composer cuts for 君の名は。: one family, its own hash, its kana base. */
const face: NativeFace = {
	hash: "0b6f2c1d4e5a",
	family: "curated-native-0b6f2c1d4e5a",
	base: "shippori-mincho-kana-400",
	glyphs: "名君",
	bytes: 1064,
	woff2_b64: "d09GMgABAAAA"
};

function plan(native?: NativeFace | null): ReaderPagePlan {
	const page: ReaderPage = { n: 1, role: "body", section: "watching", stock: false, primitives: [] };
	return {
		schema_version: "5",
		edition_id: "fixture",
		frame_id: "a4",
		palette,
		pages: [page],
		native_face: native ?? null
	};
}

describe("the edition's own Mincho is the plan's, not the style's", () => {
	it("stacks the carried face in front of the movement's own cut", () => {
		expect(nativeStack(face, "watching")).toBe(
			"'curated-native-0b6f2c1d4e5a', " +
				"var(--curated-face-watching-native, var(--curated-face-native))"
		);
	});

	it("leaves the style's stack alone when the plan carries no face", () => {
		expect(nativeStack(null, "watching")).toBe(
			"var(--curated-face-watching-native, var(--curated-face-native))"
		);
	});

	it("declares one @font-face for the carried bytes, and nothing else", () => {
		const rule = faceRule(face);
		expect(rule).toContain("font-family: 'curated-native-0b6f2c1d4e5a';");
		expect(rule).toContain("url(data:font/woff2;base64,d09GMgABAAAA) format('woff2')");
		expect(rule).toContain("font-weight: 400;");
		expect(faceRule(null)).toBe("");
	});

	it("prints the edition's face on the page, and the style's when none is carried", () => {
		const carried = plan(face);
		const { body } = render(PageView, {
			props: { page: carried.pages[0], plan: carried, frame: { width_px: 794, height_px: 1123 } }
		});
		expect(body).toContain("--curated-face-native: 'curated-native-0b6f2c1d4e5a'");

		const plain = plan();
		const { body: without } = render(PageView, {
			props: { page: plain.pages[0], plan: plain, frame: { width_px: 794, height_px: 1123 } }
		});
		expect(without).not.toContain("curated-native-");
	});
});
