/* S1 slice surface: a plan decides, this file draws.
 *
 * The plan is `surface_plan()` in backend/app/composition/intent/plan.py. This
 * renderer draws only what the plan states, and it tags every source block it
 * draws with `data-block` / `data-kind` / `data-occurrence`, so a DOM snapshot
 * can be reconciled against the emission ledger (backend/app/composition/intent/
 * ledger.py). If the drawer invents a block, the ledger says so.
 *
 * Two rules the drawing obeys:
 *   1. a device repeats text; the paragraph it came from still prints in full,
 *      and the repeat is labelled ("repeated from the text");
 *   2. the phone gets the phone plan; nothing is scaled down from A4.
 */

const $ = (sel, root = document) => root.querySelector(sel);
const el = (tag, attrs = {}, ...kids) => {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value === undefined || value === null || value === false) continue;
    if (key === "class") node.className = value;
    else node.setAttribute(key, value);
  }
  for (const kid of kids.flat()) {
    if (kid === null || kid === undefined) continue;
    node.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  }
  return node;
};

let LEDGER = null;
const REPEAT_LABEL = "repeated from the text";

// One function draws every picture: a body picture and the front page's plate are the same
// element, so their height, width and fitting cannot diverge. The plan declares the box; the
// renderer applies it and never crops. There is no height rule in the stylesheet, because a
// second rule is a second author for one decision.
function pictureView(row) {
  const img = el("img", {
    class: "picture",
    src: row.url,
    alt: "",
    loading: "eager",
    "data-block": row.block,
    "data-kind": "image",
    "data-occurrence": row.occurrence,
  });
  if (row.height_px) {
    img.style.height = `${row.height_px}px`;
    img.dataset.height = row.height_px;
  }
  if (row.width_px) img.style.width = `${row.width_px}px`;
  if (row.deferred_from_page) img.dataset.deferredFrom = row.deferred_from_page;
  return el("figure", { class: row.plate ? "picture plate" : "picture" }, img);
}

function blockView(block) {
  if (block.kind === "heading") {
    return el("h3", { "data-block": block.block, "data-kind": "heading" }, block.text ?? "");
  }
  if (block.kind === "quote") {
    return el("blockquote", { class: "source-quote", "data-block": block.block, "data-kind": "quote" },
      block.text ?? "");
  }
  if (block.kind === "list") {
    return el("ul", { class: "source-list", "data-block": block.block, "data-kind": "list" },
      ...(block.items ?? []).map((row) => el("li", {}, row)));
  }
  if (block.kind === "unsupported") {
    // Named on the page, not left as a gap: the engine could not render this kind.
    return el("p", {
      class: "unsupported",
      "data-block": block.block,
      "data-kind": "unsupported",
      "data-source-kind": block.source_kind ?? "unknown",
    }, `[unsupported source block: ${block.source_kind ?? "unknown"}]`);
  }
  if (block.kind === "image") return pictureView(block);
  return el("p", { "data-block": block.block, "data-kind": "paragraph" }, block.text ?? "");
}

function noteView(row) {
  // A disclosure or a credit: it keeps its place in the reading flow and prints small.
  return el("p", { class: "note-line", "data-block": row.block, "data-kind": row.kind },
    row.text ?? "");
}
function openerView(opener, row) {
  // A page can hold the tail of one story and the start of the next. The page head names the
  // story the reader is already in; this marks where another piece begins, in the source's
  // own words.
  //
  // Two forms, and the plan says which (`prints`): when the piece's first block already prints
  // its name, that row *is* the opener — drawn as one, and still a source block, so it keeps
  // its data-block and the ledger still accounts for it. Otherwise the name prints before the
  // row and carries no data-block: page furniture, not a source block. Either way the name is
  // printed once.
  if (opener.prints === "as-title") {
    return el("p", { class: "opener", "data-opener": "", "data-block": row.block, "data-kind": row.kind },
      row.text ?? opener.title ?? "");
  }
  return el("p", { class: "opener", "data-opener": "" }, opener.title ?? "");
}

function story(region, page) {
  const item = region.blocks ?? {};
  const wrap = el("div", { class: `region ${region.role}` });
  wrap.style.setProperty("--span", region.span);
  // The page's own cues are furniture, not story: they print in the running head and the folio,
  // where they cost the page no body height at all. Drawing them inside the story's flow spent
  // 88px of every reading page (3.3 lines at 18/27px) on two lines that belong to the sheet's
  // margins. The plan states each cue once, on the page; the head and the folio draw it.
  // Orientation: the story's running title leads, the section is subordinate. A repeated
  // word ("READING") tells the reader nothing they can use at the top of a page.
  // Material that is not the lead's text says what it is, in the kicker: closing matter is
  // named as closing matter, and it prints with no story head above it to borrow.
  // The kicker names the material. On a page that continues a piece the page head already
  // names the story and its source, so the plan leaves these empty and nothing prints.
  const kicker = item.label ? `${item.label} · ${item.source || ""}` : (item.source || "");
  if (kicker) {
    wrap.append(el("p", { class: "kicker", "data-material": item.kind ?? "" }, kicker));
  }
  if (item.title) wrap.append(el("h2", { class: "head" }, item.title));
  if (!region.continued && item.deck) wrap.append(el("p", { class: "deck" }, item.deck));
  if (!region.continued && item.byline) wrap.append(el("p", { class: "byline" }, item.byline));

  if (region.pull_quote) {
    // A repeat, labelled. The paragraph it came from prints in full below.
    wrap.append(
      el("blockquote", { class: "pull", "data-repeat": "pull_quote" },
        el("p", { "data-repeat-text": "" }, region.pull_quote),
        el("p", { class: "repeat", "data-repeat-label": "" }, REPEAT_LABEL)),
    );
  }

  const dropCapBlock = region.drop_cap_block ?? null;
  wrap.append(
    el("div", { class: "body" },
      // Every row prints in source order, each once. The plate is one of these rows; a credit
      // line is one of these rows drawn small. Nothing is drawn twice and nothing is skipped.
      (item.body ?? []).flatMap((row) => {
        const node = row.note ? noteView(row) : blockView(row);
        if (dropCapBlock !== null && row.block === dropCapBlock) node.classList.add("start");
        // The material that starts here is named where it starts, not by the page head: the
        // reader is in the story the head names, and this is a different one.
        if (!row.section_opener) return [node];
        if (row.section_opener.prints === "as-title") return [openerView(row.section_opener, row)];
        return [openerView(row.section_opener, row), node];
      })),
  );
  // Where the story goes next, after the last block of the page: the folio carries it, at the
  // foot of the sheet, where a reader looks for it. Nothing is appended to the flow.

  return wrap;
}

function statView(region) {
  const wrap = el("div", { class: "region stat", "data-repeat": "figure" });
  wrap.style.setProperty("--span", region.span);
  wrap.append(el("div", { class: "value", "data-repeat-value": "" }, region.value ?? ""));
  wrap.append(el("p", { class: "clause", "data-repeat-clause": "" }, region.clause ?? ""));
  wrap.append(el("p", { class: "repeat", "data-repeat-label": "" }, REPEAT_LABEL));
  return wrap;
}

function why(page, total) {
  const box = el("div", { class: "why" });
  const reason = page.reason ?? {};
  box.append(el("b", {}, `Why this page is a ${page.role}`));
  box.append(el("p", {}, el("code", {}, `${reason.kind}:${reason.code} ${JSON.stringify(reason.params ?? {})}`)));
  const moves = (page.regions ?? []).map((region) => {
    const blocks = region.blocks?.body?.length ?? 0;
    const at = (region.ranges ?? []).map((r) => `blocks ${r.start}\u2013${r.end}`).join(" + ");
    return `${region.role} · ${region.span}/12 · ${blocks} block${blocks === 1 ? "" : "s"}${at ? ` · ${at}` : ""}`;
  });
  box.append(el("ol", {}, moves.map((line) => el("li", {}, line))));
  for (const [name, verdict] of Object.entries({ ...(page.structure ?? {}), ...(page.devices ?? {}) })) {
    box.append(
      el("p", {},
        el("b", {}, verdict.used ? `${name}: used` : `${name}: withheld`), " ",
        el("code", {}, `${verdict.kind}:${verdict.code} ${JSON.stringify(verdict.params ?? {})}`)),
    );
  }
  // A seam the rules could not establish is named on the page that carries it. An
  // invented clean break would be the only thing worse than saying so.
  for (const gap of page.unresolved ?? []) {
    box.append(
      el("p", { class: "unresolved", "data-unresolved": gap.reason.code },
        el("b", {}, "unresolved boundary"), " ",
        el("code", {}, `${gap.reason.code} at block ${gap.at}`)),
    );
  }
  box.append(el("p", {}, `${page.number} of ${total}`));
  return box;
}

function pageView(page, total) {
  const section = el("section", { class: "page", id: `page-${page.number}`, "data-role": page.role ?? "" });
  const head = el("div", { class: "page-head" });
  head.append(el("span", { class: "section" }, page.section || "The Daily Tea"));
  // A cue prints at the end of the page it points away from. The incoming cue names where the
  // reader came from, so it prints at the head of the page, before the first block they read;
  // the outgoing cue prints in the folio, below the last. Both are the plan's strings; only the
  // position is the renderer's, and the check reads the drawn box, not the text.
  if (page.jump_in) head.append(el("span", { class: "jump in" }, page.jump_in));
  const role = el("span", { class: "role" });
  const running = page.running_title || page.role || "";
  const toggle = el("button", { type: "button", "aria-expanded": "false", title: "why this page" }, page.role ?? "");
  head.append(el("span", { class: "running" }, running));
  role.append(toggle);
  head.append(role);
  // A cue is the page's, not a region's: the plan states `jump_in` and `jump_out` on the page
  // and this draws those fields. Reading a region field nothing wrote is how no page ever
  // printed a continuation mark, while the plan said every page had one.
  section.append(head);

  const drawer = why(page, total);
  section.append(drawer);
  toggle.addEventListener("click", () => {
    const open = drawer.hasAttribute("data-open");
    if (open) drawer.removeAttribute("data-open");
    else drawer.setAttribute("data-open", "");
    toggle.setAttribute("aria-expanded", String(!open));
  });

  const sheet = el("div", { class: "sheet" });

  if (page.role === "close") {
    sheet.append(el("div", { class: "region held" },
      el("p", { class: "kicker" }, "not included in this slice"),
      el("ol", { class: "held-list" }, ...(page.list ?? []).map((row) =>
        el("li", {},
          el("span", { class: "held-title" }, row.title),
          el("span", { class: "why-code" }, `${row.blocks} blocks · ${String(row.code || "").replace(/-/g, " ")}`))))));
    if (page.counts) {
      sheet.append(
        el("div", { class: "region counts" },
          el("p", { class: "kicker" }, "this edition"),
          el("ul", {},
            el("li", {}, `${page.counts.edition_pages} pages, ${page.counts.blocks} source blocks, ${page.counts.pictures} pictures`),
            el("li", {}, `${page.counts.held} items held`),
            ...(page.archive ?? []).map((row) => el("li", {}, `${row.label} — ${row.detail}`)))),
      );
    }
  } else {
    for (const region of page.regions ?? []) {
      sheet.append(region.role === "stat" ? statView(region) : story(region, page));
    }
  }
  section.append(sheet);
  // The out-cue prints in the folio: the last line of the sheet is where a reader looks for
  // "where does this go on", and the folio already names the page. The paper's own label
  // ellipsizes before the cue does, so the destination is never the part that is cut.
  // The page's number is the plan's (`plan.py:_page_label`): the folio prints it and every cue
  // quotes it, so the two cannot be spelled differently. A missing label prints nothing rather
  // than guessing a second spelling here.
  const folio = el("div", { class: "folio" },
    el("span", { class: "folio-page" }, `${page.folio?.label ?? ""} / ${page.folio?.of ?? ""}`));
  if (page.jump_out) folio.append(el("span", { class: "jump out" }, page.jump_out));
  folio.append(el("span", { class: "mld" }, "the daily tea"));
  section.append(folio);
  return section;
}

function ledgerView() {
  if (!LEDGER) return null;
  const reading = LEDGER.reading ?? [];
  const texts = reading.filter((row) => row.kind !== "image");
  const pictures = LEDGER.pictures ?? [];
  const repeats = LEDGER.repeats ?? [];
  return el("section", { class: "ledger" },
    el("p", { class: "kicker" }, "emission ledger"),
    el("ul", {},
      el("li", {}, `${texts.length} source blocks printed, each once, in reading order`),
      el("li", {}, `${pictures.length} pictures by occurrence: ${pictures.map((p) => p.occurrence).join(", ")}`),
      el("li", {}, `${repeats.length} labelled repeats: ${repeats.map((r) => r.device).join(", ")}`),
      el("li", {}, `${(LEDGER.omissions ?? []).length} justified omissions`)),
    el("p", { class: "why-code" }, "reconciled by backend/app/composition/intent/ledger.py"));
}

/* The page box comes from the plan (backend/app/composition/intent/geometry.py), so the
 * planner's content box and the browser's are the same numbers. Nothing here decides a
 * width: the CSS reads these variables. */
function applyGeometry(geometry) {
  if (!geometry) return;
  const root = document.documentElement.style;
  root.setProperty("--page-w", `${geometry.page_w}px`);
  root.setProperty("--page-h", `${geometry.page_h}px`);
  root.setProperty("--margin-x", `${geometry.margin_x}px`);
  root.setProperty("--margin-top", `${geometry.margin_top}px`);
  root.setProperty("--margin-bottom", `${geometry.margin_bottom}px`);
  root.setProperty("--header-h", `${geometry.header_h}px`);
  root.setProperty("--content-w", `${geometry.content_w}px`);
  root.setProperty("--content-h", `${geometry.content_h}px`);
  root.setProperty("--text-w", `${geometry.text_w}px`);
  root.setProperty("--body-font", `${geometry.font_px}px`);
  root.setProperty("--line-h", `${geometry.line_h}`);
  document.body.dataset.format = geometry.format;
}

function render(plan) {
  applyGeometry(plan.geometry);
  $("#masthead").textContent = plan.title || "The Daily Tea";
  $("#shape").dataset.shape = String(plan.label ?? "").includes("phone") ? "phone" : "a4";
  $("#shape").textContent = plan.label ?? "";
  $("#sub").textContent = `${plan.pages.length} pages · ${plan.renderer?.kind ?? ""} renderer`;
  const main = $("#paper");
  main.replaceChildren(...plan.pages.map((page) => pageView(page, plan.pages.length)));
  observe();
}

function observe() {
  const pages = [...document.querySelectorAll(".page")];
  const bar = $("#bar");
  const io = new IntersectionObserver((entries) => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      const index = pages.indexOf(entry.target);
      bar.style.width = `${((index + 1) / pages.length) * 100}%`;
      $("#where").textContent = `page ${index + 1}`;
    }
  }, { threshold: 0.45 });
  pages.forEach((page) => io.observe(page));
}

$("#mode").addEventListener("click", (event) => {
  const on = document.body.classList.toggle("page-mode");
  event.currentTarget.setAttribute("aria-pressed", String(on));
  event.currentTarget.textContent = on ? "continuous" : "page by page";
});

/* The width picks the plan; the plan picks the measure. No sheet is scaled down. */
function shape() {
  return innerWidth < 760 ? "phone" : "a4";
}

/* The plan directory comes from ?plans=..., so one surface draws any snapshot's
 * out/ directory. No plan is copied next to the renderer. */
function plans() {
  return new URLSearchParams(location.search).get("plans")?.replace(/\/$/, "") ?? ".";
}

async function load() {
  const which = shape();
  const base = plans();
  try {
    const response = await fetch(`${base}/plan-${which}.json`, { cache: "no-store" });
    render(await response.json());
  } catch (error) {
    $("#paper").textContent = `no plan for ${which}: ${error}`;
    return;
  }
  try {
    const response = await fetch(`${base}/ledger.json`, { cache: "no-store" });
    LEDGER = await response.json();
    const ledger = ledgerView();
    if (ledger) $("#paper").append(ledger);
  } catch {
    LEDGER = null;
  }
}

let resizeTimer = null;
addEventListener("resize", () => {
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(() => {
    if (shape() !== $("#shape").dataset.shape) load();
  }, 220);
});

load();
