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

/* The stance is a stylesheet, not a constant.
 *
 * `surface/stance.css` is generated from the chosen stance file by
 * `scripts/slice/stance_tokens.py`: the ten-step scale, its grid-snapped leading, the ink, the
 * paper, the measure. This file restates none of those numbers. Two things it does do:
 *
 *   1. name the stance on <html> and refuse to draw if the sheet has not emitted every token it
 *      promises. A hole in the block would otherwise print at a browser default, which looks like
 *      a design decision and is not one;
 *   2. answer the one question a stylesheet cannot: is this column wide enough to justify?
 *
 * The stance is the plan's (`intent/voice.py` chooses it and the plan states it), because the
 * choice is part of the edition. `?stance=…` re-rolls it for a comparison, which is the reader's
 * one control over the voice (ADR-0071 §1); the page prints which voice it drew.
 */
const STANCE_DEFAULT = "broadside";

function stanceName(plan, search = location.search) {
  return (
    new URLSearchParams(search).get("stance") || plan?.stance?.name || STANCE_DEFAULT
  );
}

/** The tokens the loaded sheet says it emitted, in the order it emitted them. */
function stanceRoster(read) {
  return (read("--dt-token-names") || "").trim().split(/\s+/).filter(Boolean);
}

/** Every token the sheet promised and did not set. Empty means the block is whole. */
function missingTokens(read) {
  const roster = stanceRoster(read);
  if (!roster.length) return ["--dt-token-names"];
  return roster.filter((name) => !(read(name) || "").trim());
}

/** Justify only above the stance's floor, and only if the stance justifies at all.
 *
 * Two facts, and both are the stance's: the floor is physical (below 2.4in the word spaces gape)
 * and the refusal is a voice (Field Notes sets its body left at every width).
 */
function justifies(widthPx, floorPx, allowed = true) {
  return (
    allowed &&
    Number.isFinite(widthPx) &&
    Number.isFinite(floorPx) &&
    widthPx >= floorPx
  );
}

/** Name the stance, or say on the page exactly which token is missing. */
function applyStance(name, root = document.documentElement) {
  root.dataset.stance = name;
  const style = getComputedStyle(root);
  const read = (property) => style.getPropertyValue(property);
  const missing = missingTokens(read);
  if (missing.length) {
    root.dataset.stanceError = missing.join(" ");
    const box = $("#paper");
    if (box) {
      box.textContent =
        `stance "${name}" has no ${missing.join(", ")}: surface/stance.css is stale — ` +
        "run scripts/slice/stance_tokens.py --write";
    }
    throw new Error(`stance ${name}: missing ${missing.join(", ")}`);
  }
  return read;
}

/* A two-column body fills column 1 to the foot before column 2 starts.
 *
 * `column-fill` defaults to `balance`, which equalises the columns and leaves two ragged bottoms
 * (TASK-DK0313). `auto` needs a *definite* height on the multicol container, so the height is
 * measured: the planned content box (`--content-h`, from `intent/geometry.py`) less whatever sits
 * above the body - the head, the deck and the byline. It is read from the plan's own numbers, not
 * from the live sheet, so the definite height can never feed back into the page box and grow it.
 *
 * Only a multi-column page gets one: a one-column body draws exactly as it did. A definite height
 * cannot grow the page - `.sheet` keeps its `min-height` - so this is safe on a page whose text
 * already overflows one column: the overflow is the paginator's, and it is what the next column is
 * for. Regions stacked *below* the body's are subtracted: their room is not the body's.
 */
function applyBodyHeight(root = document) {
  const css = getComputedStyle(document.documentElement);
  const contentH = parseFloat(css.getPropertyValue("--content-h"));
  const pageH = parseFloat(css.getPropertyValue("--page-h"));
  if (!Number.isFinite(contentH) || !Number.isFinite(pageH)) return;
  for (const page of root.querySelectorAll(".page")) {
    const sheet = page.querySelector(".sheet");
    const body = page.querySelector(".body");
    if (!sheet || !body) continue;
    if (page.dataset.columns === "1") continue;
    // The sheet's own top margin is room too: it sits between the content box's first row and
    // the sheet's rect, so measuring from the rect understates what sits above the body.
    const marginTop = parseFloat(getComputedStyle(sheet).marginTop) || 0;
    const above =
      body.getBoundingClientRect().top - (sheet.getBoundingClientRect().top - marginTop);
    // Whatever sits *below* the body's region (a stat, a held list) is not the body's room: a
    // page with two stacked regions grows when the body takes the whole content box.
    const region = body.closest(".region");
    const later = [...sheet.children].slice([...sheet.children].indexOf(region) + 1);
    // The gap *between* regions is room too. Counting only the stacked regions' heights let a
    // page draw 40px of grid gap plus a trailing margin the body was never charged for:
    // `image-heavy` A4 page 7's sheet stood 937px in an 881px box, so the page reported
    // `over-box` +53.2 while every plan number said `fits` (TASK-DK0331). The gap is the
    // stylesheet's own constant, read from the computed style, never from the live box, so the
    // definite height still cannot feed back into the page.
    const gap = later.length ? (parseFloat(getComputedStyle(sheet).rowGap) || 0) : 0;
    const below =
      later.reduce(
        (sum, node) =>
          sum + node.getBoundingClientRect().height + (parseFloat(getComputedStyle(node).marginBottom) || 0),
        0,
      ) +
      gap * later.length;
    const height = contentH - above - below;
    if (height > 0) body.style.setProperty("--body-h", `${Math.round(height * 100) / 100}px`);
  }
}

/** Set each column's verdict; `.body[data-measure="justify"]` is the stylesheet's answer. */
function applyMeasure(read, root = document) {
  const floor = parseFloat(read("--dt-justify-floor"));
  // `never` is a stance that refuses justification; a missing token is refused before this runs,
  // so an empty read here means the roster check already spoke.
  const allowed = (read("--dt-justify") || "").trim() !== "never";
  for (const body of root.querySelectorAll(".body")) {
    const width = body.getBoundingClientRect().width;
    body.dataset.measure = justifies(width, floor, allowed) ? "justify" : "ragged";
  }
}

let LEDGER = null;
const REPEAT_LABEL = "repeated from the text";

/* Where the incoming cue prints.
 *
 * One question, asked once per page: does the head's own line still hold the running title in
 * full **beside** the cue? `head` is the room that line has for words (after the paper's name,
 * the role and the gaps), `title` and `cue` are their natural widths. Either answer is the head
 * of the page; only the line differs. The renderer asks it and records the three numbers it
 * answered with, so the choice is checkable instead of assumed.
 */
function cuePlacement(head, title, cue) {
  return title + cue <= head ? "head" : "column";
}

function naturalWidth(node, container) {
  const probe = node.cloneNode(true);
  probe.style.position = "absolute";
  probe.style.visibility = "hidden";
  probe.style.pointerEvents = "none";
  probe.style.margin = "0";
  probe.style.whiteSpace = "nowrap";
  probe.style.insetInlineStart = "-10000px";
  container.append(probe);
  const width = probe.getBoundingClientRect().width;
  probe.remove();
  return width;
}

function pageCues() {
  for (const page of document.querySelectorAll(".page")) {
    const head = page.querySelector(".page-head");
    const cue = head?.querySelector(".jump.in");
    if (!head || !cue) continue;
    const title = head.querySelector(".running");
    const share = head.querySelector(".section");
    const role = head.querySelector(".role");
    const gap = parseFloat(getComputedStyle(head).columnGap) || 0;
    // Four parts and three gaps on the head's line: paper's name, cue, title, role. The widths
    // are the drawn boxes, not `clientWidth` (which rounds up and can claim a fit the browser
    // then refuses), and no part carries a margin - the line's spacing is the flex `gap` alone,
    // so this sum is the line. A margin on the cue or the role made `mixed-day` A4 pages 5-7
    // wrap the running title into a second row and draw +27px over a page whose plan said `fits`.
    const room = head.getBoundingClientRect().width
      - (share?.getBoundingClientRect().width ?? 0)
      - (role?.getBoundingClientRect().width ?? 0)
      - 3 * gap;
    const titleW = title ? naturalWidth(title, head) : 0;
    const cueW = naturalWidth(cue, head);
    const home = cuePlacement(room, titleW, cueW);
    head.dataset.cueHome = home;
    head.dataset.cueRoom = String(Math.round(room * 10) / 10);
    head.dataset.titleW = String(Math.round(titleW * 10) / 10);
    head.dataset.cueW = String(Math.round(cueW * 10) / 10);
    if (home === "column") {
      // The head has no room for it: the cue takes its own line directly above the first body
      // block, inside the text column, where the reader still meets it before the text.
      const body = page.querySelector(".sheet .region .body");
      if (body) body.parentElement.insertBefore(cue, body);
    }
  }
}

/* One paragraph, two pages.
 *
 * The plan states the line the first piece ends on, and both pieces carry the whole text. This
 * cuts the text at that line, at a **word boundary found by measuring the real column**: never
 * mid-word, never by clipping a box, so the second piece begins a line rather than a fragment of
 * one. Both pieces read the same split point and the same width, so the second knows where the
 * first stops without the first having drawn yet.
 *
 * The cut is a **source offset**, and each piece is a slice of the source text. Splitting into
 * words and re-joining them with a space is what the ledger used to check against a normalised
 * source, so an NBSP, a double space or a curly quote could change on the way through and the
 * check would still report a match. A word boundary is a whitespace run the source already has,
 * so the cut can only fall there; the characters on either side are the source's own.
 *
 * The offset is **UTF-16 code units**, the unit of a JavaScript string index and of everything
 * this function does (`matchAll`, `slice`, `textContent`). It is stated under that name
 * (`data-split-offset-utf16`) because the unit is the whole of the fact: the ledger slices a
 * Python string, which counts characters, and an emoji is two code units there and one character
 * here. A bare `split_offset` read as a character index refused every faithful split that
 * contained one.
 */
function splitAtLines(template, text, lines) {
  const starts = [...text.matchAll(/\S+/g)].map((match) => match.index);
  if (starts.length <= 1 || !lines) return [text, "", 0];
  const probe = document.createElement("p");
  probe.style.position = "absolute";
  probe.style.visibility = "hidden";
  probe.style.pointerEvents = "none";
  probe.style.insetInlineStart = "-10000px";
  probe.style.width = `${template.getBoundingClientRect().width}px`;
  probe.style.margin = "0";
  // The probe must break its lines exactly where the real paragraph does, so it takes the
  // first-line indent of the piece it is measuring.
  probe.style.textIndent = getComputedStyle(template).textIndent;
  template.parentElement.append(probe);
  const lineHeight = parseFloat(getComputedStyle(template).lineHeight) || 0;
  const limit = lines * lineHeight;
  let low = 1;
  let high = starts.length - 1;
  let take = 1;
  while (low <= high) {
    const mid = (low + high) >> 1;
    probe.textContent = text.slice(0, starts[mid]);
    if (probe.getBoundingClientRect().height <= limit + 0.5) {
      take = mid;
      low = mid + 1;
    } else {
      high = mid - 1;
    }
  }
  probe.remove();
  // `take` words stay on the first page; the cut is where the next word starts in the source.
  const offset = starts[take] ?? text.length;
  return [text.slice(0, offset), text.slice(offset), offset];
}

function lineCount(node) {
  const lineHeight = parseFloat(getComputedStyle(node).lineHeight) || 0;
  return lineHeight ? Math.max(0, Math.round(node.getBoundingClientRect().height / lineHeight)) : 0;
}

function placeContinued() {
  const pieces = new Map();
  for (const node of document.querySelectorAll("[data-part]")) {
    const block = node.dataset.block;
    if (!pieces.has(block)) pieces.set(block, {});
    pieces.get(block)[Number(node.dataset.part)] = node;
  }
  for (const [, piece] of pieces) {
    const first = piece[1];
    const second = piece[2];
    if (!first || !second) continue;
    const [head, tail, offset] = splitAtLines(
      first,
      first.textContent ?? "",
      Number(first.dataset.splitAfter),
    );
    first.textContent = head;
    second.textContent = tail;
    // Where the cut fell in the source, stated on both pieces: the ledger compares each half
    // with its own slice instead of re-joining them with a space it invented. The field says
    // which unit it counts, because the ledger's slice counts characters, not these.
    first.dataset.splitOffsetUtf16 = String(offset);
    second.dataset.splitOffsetUtf16 = String(offset);
    // How many lines each piece actually took: the check reads this, so "at least two lines on
    // each side" is a measurement of the page and not a restatement of the plan.
    first.dataset.lines = String(lineCount(first));
    second.dataset.lines = String(lineCount(second));
  }
}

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
    // A subhead: a section of the story it sits in, in the paper's own words, at the
    // subhead step — sentence case, no tracking, one step above body. Never the display
    // type an opener gets: a section of this story is not a piece of new material
    // (TASK-DK0321).
    return el("h3", { class: "subhead", "data-block": block.block, "data-kind": "heading" },
      block.text ?? "");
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
  // A paragraph may print in two pieces across a page break. Both pieces carry the whole text
  // and the line the first ends on; the piece says which half it is, so the ledger can join
  // them back into one block and the second opens without the indent that starts a paragraph.
  const attrs = { "data-block": block.block, "data-kind": "paragraph" };
  if (block.part) {
    attrs["data-part"] = block.part.index;
    attrs["data-split-after"] = block.part.split_after_lines;
    attrs["data-parts"] = block.part.of;
  }
  return el("p", attrs, block.text ?? "");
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
  // The page's own cues are furniture, not story: the outgoing cue prints in the folio and the
  // incoming one at the head of the page, where `pageCues` puts it. Orientation: the story's
  // running title leads, the section is subordinate. A repeated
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
  const body = el("div", { class: "body" },
    // Every row prints in source order, each once. The plate is one of these rows; a credit
    // line is one of these rows drawn small. Nothing is drawn twice and nothing is skipped.
    (item.body ?? []).flatMap((row) => {
      const node = row.note ? noteView(row) : blockView(row);
      if (dropCapBlock !== null && row.block === dropCapBlock) node.classList.add("start");
      // The material that starts here is named where it starts, not by the page head: the
      // reader is in the story the head names, and this is a different one.
      const before = row.material_label
        // A run whose blocks nothing proves are the item's words. The head above them names the
        // item, so the words say whose they are at the block that starts the run (TASK-DK0288).
        ? [el("p", { class: "material-label", "data-material-label": "" }, row.material_label)]
        : [];
      if (!row.section_opener) return [...before, node];
      if (row.section_opener.prints === "as-title") return [openerView(row.section_opener, row)];
      return [openerView(row.section_opener, row), ...before, node];
    }));
  wrap.append(body);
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

function why(page, total, plan) {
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
  // Whether a device printed is one decision for the whole paper, and the plan states it once,
  // at the edition level, where the record carries `used` beside its reason. A page's own copy
  // carried the reason alone; read here, it labelled every device that printed as "withheld".
  for (const [name, record] of Object.entries({ ...(plan.structure ?? {}), ...(plan.devices ?? {}) })) {
    const verdict = record.reason ?? {};
    box.append(
      el("p", {},
        el("b", {}, record.used ? `${name}: used` : `${name}: withheld`), " ",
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

function pageView(page, total, plan) {
  const section = el("section", { class: "page", id: `page-${page.number}`, "data-role": page.role ?? "" });
  const head = el("div", { class: "page-head" });
  // The head's line, in reading order: the paper's name, the page's role, the story's running
  // title. The incoming cue joins that line when it fits beside the title in full; `pageCues`
  // asks the question from measured widths and moves it when the answer is no.
  const cue = page.jump_in ? el("span", { class: "jump in" }, page.jump_in) : null;
  head.append(el("span", { class: "section" }, page.section || "The Daily Tea"));
  if (cue) head.append(cue);
  const role = el("span", { class: "role" });
  const running = page.running_title || page.role || "";
  const toggle = el("button", { type: "button", "aria-expanded": "false", title: "why this page" }, page.role ?? "");
  const titleNode = el("span", { class: "running" }, running);
  head.append(titleNode);
  role.append(toggle);
  head.append(role);
  // A cue is the page's, not a region's: the plan states `jump_in` and `jump_out` on the page
  // and this draws those fields. Reading a region field nothing wrote is how no page ever
  // printed a continuation mark, while the plan said every page had one.
  section.append(head);

  const drawer = why(page, total, plan);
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
      el("p", { class: "kicker" }, "Not in this edition"),
      el("ol", { class: "held-list" }, ...(page.list ?? []).map((row) =>
        el("li", {},
          el("span", { class: "held-title" }, row.title),
          el("span", { class: "why-code" }, `${row.blocks} blocks · ${String(row.code || "").replace(/-/g, " ")}`))))));
    // The stories held for length, as doors: the source's own title and summary, opening the
    // item's own URL in the reader. A brief is not a print - the item stays held above
    // (TASK-DK0297), and a source that states no summary says so rather than having one written.
    if (page.briefs?.length) {
      sheet.append(
        el("div", { class: "region briefs" },
          el("p", { class: "kicker" }, "still in the day"),
          ...page.briefs.map((brief) =>
            el("div", { class: "brief", "data-brief": brief.item },
              el("p", { class: "brief-title" },
                brief.url
                  ? el("a", { href: brief.url, rel: "noopener", "data-brief-link": "" }, brief.title)
                  : brief.title),
              brief.summary
                ? el("p", { class: "brief-summary" }, brief.summary)
                : el("p", { class: "brief-absent", "data-brief-absent": "" },
                    "the source states no summary"),
              el("p", { class: "why-code" },
                [brief.source, brief.reason?.code ?? ""].filter(Boolean).join(" · "))))),
      );
    }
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
  // After the sheet is populated, so the page's bodies are there to be told their own count: the
  // fill rule asks a body for `--body-columns` and must find the page's, not a default.
  applyPageGrid(section, page.grid, page.number);
  // The out-cue prints in the folio: the last line of the sheet is where a reader looks for
  // "where does this go on", and the folio already names the page. The paper's own label
  // ellipsizes before the cue does, so the destination is never the part that is cut.
  // The page's number is the plan's (`plan.py:_page_label`): the folio prints it and every cue
  // quotes it, so the two cannot be spelled differently. A missing label prints nothing rather
  // than guessing a second spelling here.
  const folio = el("div", { class: "folio" },
    el("span", { class: "folio-page" }, `${page.folio?.label ?? ""} / ${page.folio?.of ?? ""}`));
  // The cue names the page it sends the reader to, and states the block that continues there:
  // a page can finish one story and carry another that goes on, so the destination is the
  // continuing block's page and not the page's own piece (plan.py:_continues_on_next).
  if (page.jump_out)
    folio.append(
      el("span", { class: "jump out", "data-jump-block": page.jump_out_block ?? null },
        page.jump_out),
    );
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
 * width: the CSS reads these variables.
 *
 * `font_px` and `line_h` are set because they are the geometry the plan *measured* with. The
 * page no longer draws them: the stance sets the type (`--dt-body-px`, `--dt-body-line`), which
 * is why a page measured at 18px and drawn at the stance's 15px can leave air at its foot. */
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

/* The body's grid comes from the plan's *page*, never from this file or the stylesheet.
 *
 * `intent/furniture.page_grid` sets a grid per page role: a front reads wide (one column at the
 * stance's measure), a reading page takes the stance's count. So the grid is applied to the page
 * element, and the edition-level `body_grid` is context, not a drawing instruction - applying it
 * to every page drew a one-column front as two columns (TASK-DK0309).
 *
 * A page whose grid is missing is refused, with its number, in the same voice as a stale
 * `stance.css`: a guessed grid is a paper the plan did not describe.
 */
const GRID_FIELDS = ["columns", "column_w", "gutter", "measure_w"];

/** The page numbers whose grid the plan does not state. Empty means every page may be drawn. */
function pagesWithoutGrid(pages = []) {
  return pages.filter((page) => !page.grid).map((page) => page.number);
}

function applyPageGrid(node, grid, number) {
  if (!grid) {
    throw new Error(`page ${number}: the plan states no grid, so the surface has nothing to draw`);
  }
  const style = node.style;
  style.setProperty("--body-columns", String(grid.columns));
  style.setProperty("--body-gutter", `${grid.gutter}px`);
  style.setProperty("--body-w", `${grid.measure_w}px`);
  // The count on the page, for the fill rule: it asks the page, not the body it has not drawn yet.
  node.dataset.columns = String(grid.columns);
  // The same count on the body itself, so the stylesheet's `column-count` is the page's own.
  for (const body of node.querySelectorAll(".body")) {
    body.style.setProperty("--body-columns", String(grid.columns));
  }
}

function render(plan) {
  const stance = stanceName(plan);
  const read = applyStance(stance);
  applyGeometry(plan.geometry);
  // One refusal for the whole plan, before a page is drawn: the number is what a reader needs.
  const missing = pagesWithoutGrid(plan.pages);
  if (missing.length) {
    document.documentElement.dataset.gridError = missing.join(" ");
    const box = $("#paper");
    if (box) {
      box.textContent =
        `the plan states no grid for page ${missing.join(", ")}: ` +
        "the plan is stale — rebuild it (scripts/slice/build.py) rather than drawing a guess";
    }
    throw new Error(`plan: no grid for page ${missing.join(", ")}`);
  }
  $("#masthead").textContent = plan.title || "The Daily Tea";
  $("#shape").dataset.shape = String(plan.label ?? "").includes("phone") ? "phone" : "a4";
  $("#shape").textContent = plan.label ?? "";
  // The stance is on the line so a reader comparing two papers can see which voice they are in.
  $("#sub").textContent =
    `${plan.pages.length} pages · ${plan.renderer?.kind ?? ""} renderer · ${stance} stance`;
  const main = $("#paper");
  main.replaceChildren(...plan.pages.map((page) => pageView(page, plan.pages.length, plan)));
  pageCues();
  placeContinued();
  applyBodyHeight();
  applyMeasure(read);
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
    // A refusal that already named itself (a stale stance sheet, a plan page with no grid) keeps
    // its own words: "no plan" would bury the page number and the command that fixes it.
    const named =
      document.documentElement.dataset.gridError || document.documentElement.dataset.stanceError;
    if (!named) $("#paper").textContent = `no plan for ${which}: ${error}`;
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
