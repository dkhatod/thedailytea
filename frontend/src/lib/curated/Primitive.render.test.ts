import { describe, expect, it } from "vitest";
import { render } from "svelte/server";
import type { Palette, Primitive } from "./page-plan";
import PrimitiveView from "./Primitive.svelte";

const palette: Palette = {
  stock: "#31423a",
  accent: "#e0b26a",
  accent_paper: "#876223",
  paper: "#f2eee4",
  ink: "#1b1a17",
  chalk: "#efe9db",
  soft: "#807968",
};

const line = {
  type: "text" as const,
  x_px: 100,
  y_px: 330,
  w_px: 280,
  h_px: 275,
  role: "numeral" as const,
  cut: "fraunces-600-opsz96",
  size_px: 250,
  line_px: 275,
  lines: [{ text: "09", width_px: 252 }],
  src: "asset://banner.jpg",
};

describe("the cut numeral", () => {
  it("clips its art fill to the plan box, and leaves other words alone", () => {
    const numeral = render(PrimitiveView, { props: { primitive: line, palette } }).body;
    expect(numeral).toContain("curated-numeral-line");
    const title = render(PrimitiveView, {
      props: { primitive: { ...line, role: "title", src: null }, palette },
    }).body;
    expect(title).not.toContain("curated-numeral-line");
  });
});
