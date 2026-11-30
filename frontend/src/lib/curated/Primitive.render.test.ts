import { readFileSync } from "node:fs";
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

const marks = {
  route_id: "anime.grid",
  form: "anime.poster",
  night: "#1b211c",
  accent: "#c9b27a",
  feather_px: 0,
  scrim_px: 120,
  scrim_side: "left" as const,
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

describe("house effects", () => {
  const source = readFileSync(new URL("./Primitive.svelte", import.meta.url), "utf8");

  it("never invents a gradient field when the picture is missing", () => {
    const ground = render(PrimitiveView, {
      props: {
        primitive: { ...line, type: "picture", role: "ground", src: null, form: marks },
        palette,
      },
    }).body;
    expect(ground).not.toContain("radial-gradient");
  });

  it("keeps a crisp scrim behind a title, not a radial smear", () => {
    const title = render(PrimitiveView, {
      props: {
        primitive: { ...line, role: "title", src: null, form: marks },
        palette,
      },
    }).body;
    expect(title).not.toContain("radial-gradient");
    expect(source).toContain("linear-gradient");
  });

  it("prints a picture credit in the plan's light paper ink, not a black slab", () => {
    const credit = render(PrimitiveView, {
      props: {
        primitive: {
          ...line,
          type: "picture",
          role: "picture",
          form: marks,
          credit: "Studio Pierrot",
        },
        palette,
      },
    }).body;
    expect(credit).toContain("curated-credit");
    expect(credit).toContain(palette.paper);
  });

  it("removes the blurred dark-ground effects from paper type and credits", () => {
    expect(source).not.toMatch(/text-shadow: 0 1px 3px/);
    expect(source).not.toContain("background: #000");
    expect(source).not.toContain("curated-chalk-plate");
  });
});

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
