import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { render } from "svelte/server";
import type { Palette, ReaderPrimitive } from "./page-plan";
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
  // The scrim is a picture's own ink, and it moved with the picture into its own component
  // (ADR-0122 item 8): the source this rule reads is the one that draws it.
  const source = readFileSync(new URL("./primitives/Picture.svelte", import.meta.url), "utf8");
  const scrim = readFileSync(new URL("./picture-scrim.ts", import.meta.url), "utf8");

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
    expect(scrim).toContain("linear-gradient");
    expect(scrim).not.toContain("radial-gradient");
  });

  it("states a picture that did not arrive, never a lit empty frame (G23b)", () => {
    const gone = render(PrimitiveView, {
      props: {
        primitive: { ...line, type: "picture", role: "picture", src: null, alt: "Apothecary cover" },
        palette,
      },
    }).body;
    expect(gone).toContain('data-missing="true"');
    expect(gone).toContain("Apothecary cover");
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

describe("a printed title is the door to its article", () => {
	const title = {
		...line,
		role: "title" as const,
		src: null,
		lines: [{ text: "The harbour note", width_px: 200 }]
	};

	it("makes a title with an item a native button naming that item", () => {
		const html = render(PrimitiveView, {
			props: { primitive: { ...title, item_id: "item-1" }, palette, interactive: true }
		}).body;
		expect(html).toContain('type="button"');
		expect(html).toContain('data-article-control="item-1"');
		// The page decides, the item id alone does not: a sheet that is not the reader's
		// own stays print (control: the same title, the switch off).
		const print = render(PrimitiveView, {
			props: { primitive: { ...title, item_id: "item-1" }, palette, interactive: false }
		}).body;
		expect(print).not.toContain("data-article-control");
	});

	it("leaves a title with no item as plain text, never a dead link", () => {
		const html = render(PrimitiveView, {
			props: { primitive: title, palette, interactive: true }
		}).body;
		expect(html).not.toContain("data-article-control");
		expect(html).not.toContain("<button");
	});

	it("does not make body text a control its item would open", () => {
		const body = { ...title, role: "body" as const, item_id: "item-1" };
		const html = render(PrimitiveView, { props: { primitive: body, palette, interactive: true } }).body;
		expect(html).not.toContain("data-article-control");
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

describe("the numeral's stated edge (L2.2)", () => {
  it("draws the stroke the plan measured, not a reader constant", () => {
    const cut = {
      ...line,
      form: {
        ...marks,
        cross: true,
        fill_src: "entry.banner" as const,
        fill_fallback: { tone: "chalk" as const, edge_px: 0.55 }
      }
    };
    const numeral = render(PrimitiveView, { props: { primitive: cut, palette } }).body;
    expect(numeral).toContain("0.55px");
  });

  it("drops the hairline on a solid ink fill (RULING A2: no sticker outline)", () => {
    const cut = {
      ...line,
      src: null,
      form: {
        ...marks,
        cross: true,
        fill_ink: "#cb6427",
        fill_fallback: { tone: "chalk" as const, edge_px: 0.55 }
      }
    };
    const numeral = render(PrimitiveView, { props: { primitive: cut, palette } }).body;
    expect(numeral).not.toContain("text-stroke");
  });

  it("keeps the hairline on an art fill, where it separates image from ground", () => {
    const cut = {
      ...line,
      form: {
        ...marks,
        cross: true,
        fill_src: "entry.banner" as const,
        fill_fallback: { tone: "chalk" as const, edge_px: 0.55 }
      }
    };
    const numeral = render(PrimitiveView, { props: { primitive: cut, palette } }).body;
    expect(numeral).toContain("0.55px");
  });

  it("prints the fallback ink the composer measured, not a cream slab", () => {
    const cut = {
      ...line,
      src: null,
      form: {
        ...marks,
        cross: true,
        fill_ink: "#778cc6",
        fill_fallback: { tone: "chalk" as const, edge_px: 0.55 }
      }
    };
    const numeral = render(PrimitiveView, { props: { primitive: cut, palette } }).body;
    expect(numeral).toContain("#778cc6");
    expect(numeral).not.toContain("#efe9db");
  });

  it("draws no stroke where the row states no edge", () => {
    const plain = render(PrimitiveView, { props: { primitive: line, palette } }).body;
    expect(plain).not.toContain("text-stroke");
  });
});

describe("the picture's hard edges (L2.2)", () => {
  const picture = {
    type: "picture" as const,
    x_px: 0,
    y_px: 0,
    w_px: 397,
    h_px: 562,
    role: "picture" as const,
    src: "asset://cover.jpg"
  };

  it("draws the one-pixel line on the edges the plan names", () => {
    const left = render(PrimitiveView, {
      props: { primitive: { ...picture, edges: ["top", "left", "bottom"] as const }, palette }
    }).body;
    expect(left).toContain("border-width: 1px 0px 1px 1px");
  });

  it("keeps every edge hard when the row states none", () => {
    const plate = render(PrimitiveView, { props: { primitive: picture, palette } }).body;
    expect(plate).toContain("border-width: 1px 1px 1px 1px");
  });
});

describe("the whole-fit picture (F6)", () => {
  const whole = {
    type: "picture" as const,
    x_px: 0,
    y_px: 0,
    w_px: 400,
    h_px: 300,
    role: "picture" as const,
    src: "asset://cover.jpg",
    picture_scale: {
      basis: "css_px" as const,
      fit: "whole" as const,
      native_px: [1200, 800] as [number, number],
      factor: 0.4
    }
  };

  it("draws contain inside the plan box on the page mat tone", () => {
    const body = render(PrimitiveView, {
      props: { primitive: whole, palette: { ...palette, mat: "#eae2d4" } }
    }).body;
    expect(body).toContain('data-fit="whole"');
    expect(body).toContain("contain");
    expect(body).toContain("#eae2d4");
  });

  it("leaves a cover picture on its own object-fit and box", () => {
    const cover = render(PrimitiveView, {
      props: {
        primitive: {
          ...whole,
          picture_scale: { ...whole.picture_scale, fit: "cover" as const }
        },
        palette: { ...palette, mat: "#eae2d4" }
      }
    }).body;
    expect(cover).not.toContain("contain");
    expect(cover).not.toContain("#eae2d4");
  });
});

describe("the first sheet's lead picture is the high-priority one (read-path-1)", () => {
  const lead = {
    type: "picture" as const,
    x_px: 0,
    y_px: 0,
    w_px: 397,
    h_px: 562,
    role: "picture" as const,
    src: "asset://cover.jpg"
  };

  it("asks for the eager picture at high fetch priority", () => {
    const body = render(PrimitiveView, { props: { primitive: lead, palette, eager: true } }).body;
    expect(body).toContain('fetchpriority="high"');
    expect(body).toContain('loading="eager"');
  });

  it("leaves later pictures lazy and without a priority hint", () => {
    const body = render(PrimitiveView, { props: { primitive: lead, palette, eager: false } }).body;
    expect(body).not.toContain("fetchpriority");
    expect(body).toContain('loading="lazy"');
  });
});

describe("a kept passage on the printed sheet", () => {
  it("marks only the selected line range and keeps the line text whole", () => {
    const body = render(PrimitiveView, {
      props: {
        primitive: { ...line, type: "text", role: "body", size_px: 17, line_px: 24, lines: [{ text: "The harbour board met", width_px: 180 }, { text: "on Tuesday.", width_px: 90 }] },
        palette,
        highlight: [{ pageN: 1, primitiveIndex: 0, lineIndex: 0, start: 4, end: 11 }]
      }
    }).body;
    expect(body).toMatch(/<mark[^>]*class="printed-passage"[^>]*>harbour<\/mark>/);
    expect(body.replace(/<[^>]+>/g, '')).toContain('The harbour board meton Tuesday.');
  });

  it("draws a row's stated duration as a right-hand tail on its last line", () => {
    const body = render(PrimitiveView, {
      props: {
        primitive: {
          ...line,
          type: "rows",
          role: "row",
          lines: [
            { text: "House featuring John Cale", width_px: 140, tail: "3:15", tail_w_px: 30 },
            { text: "Wall of Sound", width_px: 90 },
          ],
        },
        palette,
      },
    }).body;
    expect(body).toContain("curated-line--tail");
    expect(body).toContain(">3:15<");
    expect(body).toContain("House featuring John Cale");
    expect(body).toContain("Wall of Sound");
  });

  it("prints no tail element for a row without a stated duration", () => {
    const body = render(PrimitiveView, {
      props: {
        primitive: {
          ...line,
          type: "rows",
          role: "row",
          lines: [{ text: "Wall of Sound", width_px: 90 }],
        },
        palette,
      },
    }).body;
    expect(body).not.toContain("curated-line--tail");
    expect(body).not.toContain("curated-row-tail");
  });

  it("marks a drop cap's carved initial when the range covers it, and leaves it hidden otherwise", () => {
    const primitive = {
      ...line,
      type: "text" as const,
      role: "body" as const,
      size_px: 17,
      line_px: 24,
      initial_text: "T",
      initial_lines: 3,
      lines: [{ text: "he harbour board met", width_px: 180 }]
    };
    const marked = render(PrimitiveView, {
      props: {
        primitive,
        palette,
        highlight: [
          { pageN: 1, primitiveIndex: 0, lineIndex: -1, start: 0, end: 1, initial: true },
          { pageN: 1, primitiveIndex: 0, lineIndex: 0, start: 0, end: 2 }
        ]
      }
    }).body;
    expect(marked).toContain('<mark class="printed-passage" tabindex="-1">T</mark>');
    expect(marked).toContain('<mark class="printed-passage" tabindex="-1">he</mark>');
    expect(marked).not.toContain('aria-hidden="true"');
    const plain = render(PrimitiveView, { props: { primitive, palette } }).body;
    expect(plain).toContain('aria-hidden="true"');
    expect(plain).not.toContain('<mark class="printed-passage"');
  });

  it("marks a list row in place", () => {
    const body = render(PrimitiveView, {
      props: {
        primitive: { ...line, type: "rows", role: "row", lines: [{ text: "First step", width_px: 60 }, { text: "Second step", width_px: 70 }] },
        palette,
        highlight: [{ pageN: 1, primitiveIndex: 0, lineIndex: 1, start: 0, end: 6 }]
      }
    }).body;
    expect(body).toMatch(/<mark[^>]*class="printed-passage"[^>]*>Second<\/mark>/);
    expect(body.replace(/<[^>]+>/g, '')).toContain('First stepSecond step');
  });
});

describe("the room's one moment is keyed by the plan's own group id", () => {
  const css = readFileSync(new URL("./primitives/primitive.css", import.meta.url), "utf8");

  it("a text and a shape carry the plan's group id as data-group", () => {
    const word = render(PrimitiveView, {
      props: { primitive: { ...line, role: "label", group_id: "room:ground" }, palette },
    }).body;
    expect(word).toContain('data-group="room:ground"');
    const gauge = render(PrimitiveView, {
      props: {
        primitive: {
          type: "shape" as const,
          role: "marks",
          x_px: 0,
          y_px: 0,
          w_px: 40,
          h_px: 20,
          group_id: "room:gauge",
          shape: [{ kind: "circle", cx: 5, cy: 5, r: 3, fill: "accent" }],
        } as unknown as ReaderPrimitive,
        palette,
      },
    }).body;
    expect(gauge).toContain('data-group="room:gauge"');
  });

  it("a primitive without a group states no data-group", () => {
    const plain = render(PrimitiveView, { props: { primitive: line, palette } }).body;
    expect(plain).not.toContain("data-group");
  });

  it("every animation of a room group lives under prefers-reduced-motion: no-preference", () => {
    const at = css.indexOf("@media (prefers-reduced-motion: no-preference)");
    expect(at).toBeGreaterThan(-1);
    const open = css.indexOf("{", at);
    let depth = 1;
    let end = open + 1;
    while (depth > 0 && end < css.length) {
      if (css[end] === "{") depth += 1;
      if (css[end] === "}") depth -= 1;
      end += 1;
    }
    const guarded = css.slice(open, end);
    for (const group of ["room:ground", "room:gauge", "room:strip", "room:axis"]) {
      expect(guarded, group).toContain(`data-group='${group}'`);
    }
    const unguarded = css.slice(0, at) + css.slice(end);
    expect(unguarded).not.toMatch(/animation\s*:/);
  });
});
  });

  it("marks a list row in place", () => {
    const body = render(PrimitiveView, {
      props: {
        primitive: { ...line, type: "rows", role: "row", lines: [{ text: "First step", width_px: 60 }, { text: "Second step", width_px: 70 }] },
        palette,
        highlight: [{ pageN: 1, primitiveIndex: 0, lineIndex: 1, start: 0, end: 6 }]
      }
    }).body;
    expect(body).toMatch(/<mark[^>]*class="printed-passage"[^>]*>Second<\/mark>/);
    expect(body.replace(/<[^>]+>/g, '')).toContain('First stepSecond step');
  });
});

describe("the room's one moment is keyed by the plan's own group id", () => {
  const css = readFileSync(new URL("./primitives/primitive.css", import.meta.url), "utf8");

  it("a text and a shape carry the plan's group id as data-group", () => {
    const word = render(PrimitiveView, {
      props: { primitive: { ...line, role: "label", group_id: "room:ground" }, palette },
    }).body;
    expect(word).toContain('data-group="room:ground"');
    const gauge = render(PrimitiveView, {
      props: {
        primitive: {
          type: "shape" as const,
          role: "marks",
          x_px: 0,
          y_px: 0,
          w_px: 40,
          h_px: 20,
          group_id: "room:gauge",
          shape: [{ kind: "circle", cx: 5, cy: 5, r: 3, fill: "accent" }],
        } as unknown as ReaderPrimitive,
        palette,
      },
    }).body;
    expect(gauge).toContain('data-group="room:gauge"');
  });

  it("a primitive without a group states no data-group", () => {
    const plain = render(PrimitiveView, { props: { primitive: line, palette } }).body;
    expect(plain).not.toContain("data-group");
  });

  it("every animation of a room group lives under prefers-reduced-motion: no-preference", () => {
    const at = css.indexOf("@media (prefers-reduced-motion: no-preference)");
    expect(at).toBeGreaterThan(-1);
    const open = css.indexOf("{", at);
    let depth = 1;
    let end = open + 1;
    while (depth > 0 && end < css.length) {
      if (css[end] === "{") depth += 1;
      if (css[end] === "}") depth -= 1;
      end += 1;
    }
    const guarded = css.slice(open, end);
    for (const group of ["room:ground", "room:gauge", "room:strip", "room:axis"]) {
      expect(guarded, group).toContain(`data-group='${group}'`);
    }
    const unguarded = css.slice(0, at) + css.slice(end);
    expect(unguarded).not.toMatch(/animation\s*:/);
  });
});
