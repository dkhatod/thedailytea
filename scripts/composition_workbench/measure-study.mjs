// Measure a prototype sheet the way a reader would see it.
//
// A CSS rule is not a guarantee: `overflow:hidden` can clip text and pictures at the
// sheet edge, and an uncropped image can still be cut by the page boundary. This script
// loads a study page, waits for images, and reports per sheet:
//   - the sheet box and its content height (overflow in pixels),
//   - how many elements have their bottom below the sheet's,
//   - per picture: its visible box against its natural aspect (a picture whose visible
//     height differs from width / natural ratio is cropped by the layout, not by CSS),
//   - per text block: whether it is fully inside,
//   - whether content reaches the foot rule: an absolutely positioned foot is not the
//     sheet edge, so a page can be "inside" and still sit on top of its own footer,
//   - whether every picture actually loaded: a missing image has no natural size, so the
//     crop check alone cannot tell you it never displayed.
//
// usage: node measure-study.mjs <endpoint> <url> <out-json>

import { writeFile } from "node:fs/promises";

const [endpoint, url, out] = process.argv.slice(2);
const version = await (await fetch(`${endpoint}/json/version`)).json();
const socket = new WebSocket(version.webSocketDebuggerUrl);
await new Promise((resolve) => socket.addEventListener("open", resolve, { once: true }));

let next = 1;
const waiting = new Map();
socket.addEventListener("message", (event) => {
  const message = JSON.parse(event.data);
  const pending = waiting.get(message.id);
  if (!pending) return;
  waiting.delete(message.id);
  message.error ? pending.reject(new Error(JSON.stringify(message.error))) : pending.resolve(message.result);
});
const send = (method, params = {}, sessionId, timeout = 40000) =>
  new Promise((resolve, reject) => {
    const id = next++;
    const timer = setTimeout(() => {
      waiting.delete(id);
      reject(new Error(`${method} timed out`));
    }, timeout);
    waiting.set(id, {
      resolve: (value) => {
        clearTimeout(timer);
        resolve(value);
      },
      reject: (error) => {
        clearTimeout(timer);
        reject(error);
      },
    });
    socket.send(JSON.stringify({ id, method, params, sessionId }));
  });

const { targetId } = await send("Target.createTarget", { url: "about:blank" });
const { sessionId } = await send("Target.attachToTarget", { targetId, flatten: true });
await send("Page.enable", {}, sessionId);
await send("Runtime.enable", {}, sessionId);
await send(
  "Emulation.setDeviceMetricsOverride",
  { width: 3200, height: 2400, deviceScaleFactor: 1, mobile: false },
  sessionId,
);
await send("Page.navigate", { url }, sessionId);
await new Promise((done) => setTimeout(done, 2500));
await send(
  "Runtime.evaluate",
  { expression: "document.fonts.ready.then(() => true)", awaitPromise: true },
  sessionId,
).catch(() => {});
for (let wait = 0; wait < 40; wait += 1) {
  const pending = await send(
    "Runtime.evaluate",
    {
      expression: "[...document.images].filter((img) => !img.complete).length",
      returnByValue: true,
    },
    sessionId,
  ).then((r) => r.result.value);
  if (!pending) break;
  await new Promise((done) => setTimeout(done, 150));
}

const { result } = await send(
  "Runtime.evaluate",
  {
    expression: `JSON.stringify([...document.querySelectorAll(".sheet")].map((sheet) => {
      const box = sheet.getBoundingClientRect();
      const section = sheet.closest(".direction, .dir");
      const items = [];
      for (const el of sheet.querySelectorAll("*")) {
        const r = el.getBoundingClientRect();
        if (r.height === 0 && r.width === 0) continue;
        const kind = el.tagName.toLowerCase();
        const entry = {
          kind,
          tag: el.className && typeof el.className === "string" ? el.className.split(" ")[0] : kind,
          bottom: Math.round(r.bottom - box.top),
          top: Math.round(r.top - box.top),
          height: Math.round(r.height),
        };
        if (kind === "img") {
          entry.natural = { width: el.naturalWidth, height: el.naturalHeight };
          entry.rendered = { width: Math.round(r.width), height: Math.round(r.height) };
          entry.fit = getComputedStyle(el).objectFit;
          entry.alt = el.getAttribute("alt");
          /* content box: padding and border on the picture are frame, not crop */
          const cs = getComputedStyle(el);
          const cw = (el.clientWidth || r.width) - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
          const ch = (el.clientHeight || r.height) - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom);
          if (el.naturalWidth && el.naturalHeight) {
            const expected = (cw * el.naturalHeight) / el.naturalWidth;
            const fit = getComputedStyle(el).objectFit;
            /* contain letterboxes: the whole picture is inside the box, so a box
               that is taller or shorter than the natural ratio is not a crop. */
            entry.declaredCrop = el.getAttribute("data-crop") === "recorded";
            entry.croppedByLayout =
              !entry.declaredCrop &&
              fit !== "contain" &&
              Math.abs(expected - ch) > Math.max(2, ch * 0.02);
          }
        }
        items.push(entry);
      }
      /* A multi-column box clips its own overflow, so a fragment can sit past the box's
         foot without any element rect leaving the sheet. Compare the box's scroll height
         against its client height, and report the worst offender. */
      let multicolOverflow = 0;
      let multicolWhere = "";
      for (const el of sheet.querySelectorAll("*")) {
        if (getComputedStyle(el).columnCount === "auto") continue;
        const extra = el.scrollHeight - el.clientHeight;
        if (extra > multicolOverflow) {
          multicolOverflow = extra;
          multicolWhere = el.className || el.tagName;
        }
      }
      const below = items.filter((entry) => entry.bottom > Math.round(box.height) + 1);
      /* The foot rule is inside the sheet, absolutely positioned. Content that reaches it
         overlaps the footer even though it never leaves the sheet. */
      const foot = sheet.querySelector(".pl-foot, .foot, .sp-foot");
      const footTop = foot ? Math.round(foot.getBoundingClientRect().top - box.top) : null;
      /* An element that ends below the foot rule's top, and is not the foot itself. */
      let overlapsFoot = 0;
      if (footTop !== null) {
        for (const el of sheet.querySelectorAll("*")) {
          /* the footer, its children, and any box that wraps the footer are frame, not
             content: their bottom is the sheet's, by construction. */
          if (el === foot || foot.contains(el) || el.contains(foot)) continue;
          const r = el.getBoundingClientRect();
          if (r.height === 0) continue;
          if (Math.round(r.bottom - box.top) > footTop + 1) overlapsFoot += 1;
        }
      }
      const pictures = items.filter((entry) => entry.kind === "img");
      return {
        section: section ? section.id : "",
        page: sheet.dataset.page,
        label: sheet.querySelector(".folio, figcaption") ? null : null,
        sheet: { width: Math.round(box.width), height: Math.round(box.height) },
        contentHeight: Math.round(sheet.scrollHeight),
        overflowPx: Math.max(0, Math.round(sheet.scrollHeight - box.height)),
        multicolOverflow,
        multicolWhere,
        belowBoundary: below.length,
        belowKinds: [...new Set(below.map((entry) => entry.kind))].slice(0, 6),
        pictures: pictures.length,
        picturesCroppedByLayout: pictures.filter((entry) => entry.croppedByLayout).length,
        picturesWithDeclaredCrop: pictures.filter((entry) => entry.declaredCrop).length,
        picturesWithoutAlt: pictures.filter((entry) => !entry.alt).length,
        picturesUnloaded: pictures.filter(
          (entry) => !entry.natural.width || !entry.natural.height,
        ).length,
        footTop,
        overlapsFoot,
        pictureDetail: pictures.map((entry) => ({
          natural: entry.natural,
          rendered: entry.rendered,
          fit: entry.fit,
          cropped: Boolean(entry.croppedByLayout),
          top: entry.top,
          bottom: entry.bottom,
        })),
        textBottom: items
          .filter((entry) => ["p", "blockquote", "h1", "h2"].includes(entry.kind))
          .reduce((max, entry) => Math.max(max, entry.bottom), 0),
      };
    }))`,
    returnByValue: true,
  },
  sessionId,
);
await writeFile(out, JSON.stringify(JSON.parse(result.value), null, 1));
console.log(`measured ${JSON.parse(result.value).length} sheets -> ${out}`);
await send("Target.closeTarget", { targetId });
socket.close();
