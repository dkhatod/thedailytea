// Capture consecutive printed sheets, one PNG each, from the reading surface.
//
// The failures that shaped this camera:
//   1. A clip into a 77-page document returned cropped and blank frames.
//   2. The page holds two "paper" roots; a selector over both framed the desk.
//   3. An occluded tab commits no frames, so a scroll produced the previous page:
//      two different sheets came back byte-identical.
//   4. Rebuilding one sheet per document returned one cached raster for all of them.
//
// So the camera makes the frame large enough to hold the sheets it wants, loads the
// reader once at that size, and takes ONE screenshot of the whole viewport. Each
// sheet is cropped from that single raster by the box the page reported. Nothing
// scrolls after the shutter, so no frame can be stale; `review.py` then checks every
// crop for size, ink, both printed margins and distinctness.
//
// usage: node capture.mjs <http-endpoint> <out-dir> <prefix> <first> <count>

const [endpoint, outDir, prefix, firstText, countText] = process.argv.slice(2);
const first = Number(firstText ?? 1);
const count = Number(countText ?? 4);

const { mkdir, writeFile } = await import("node:fs/promises");
const { createHash } = await import("node:crypto");

const version = await (await fetch(`${endpoint}/json/version`)).json();
const socket = new WebSocket(version.webSocketDebuggerUrl);
await new Promise((resolve, reject) => {
  socket.addEventListener("open", resolve, { once: true });
  socket.addEventListener("error", reject, { once: true });
});

let next = 1;
const waiting = new Map();
socket.addEventListener("message", (event) => {
  const message = JSON.parse(event.data);
  const pending = waiting.get(message.id);
  if (!pending) return;
  waiting.delete(message.id);
  if (message.error) pending.reject(new Error(JSON.stringify(message.error)));
  else pending.resolve(message.result);
});

const send = (method, params = {}, sessionId, timeoutMs = 25000) =>
  new Promise((resolve, reject) => {
    const id = next++;
    const timer = setTimeout(() => {
      waiting.delete(id);
      reject(new Error(`${method} timed out after ${timeoutMs}ms`));
    }, timeoutMs);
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

const evaluate = async (expression, sessionId) => {
  const { result, exceptionDetails } = await send(
    "Runtime.evaluate",
    { expression, awaitPromise: true, returnByValue: true },
    sessionId,
    30000,
  );
  if (exceptionDetails) throw new Error(JSON.stringify(exceptionDetails));
  return result.value;
};

const sleep = (ms) => new Promise((done) => setTimeout(done, ms));

let sessionId = null;
let sheetCount = 0;
for (const info of (await send("Target.getTargets")).targetInfos) {
  if (info.type !== "page") continue;
  const attached = await send("Target.attachToTarget", { targetId: info.targetId, flatten: true });
  await send("Runtime.enable", {}, attached.sessionId);
  const found = await evaluate(
    'document.querySelectorAll(".reader-surface [data-page]").length',
    attached.sessionId,
  ).catch(() => 0);
  if (found > sheetCount) {
    sessionId = attached.sessionId;
    sheetCount = found;
  }
}
if (!sessionId || sheetCount === 0) {
  console.log(JSON.stringify({ captured: 0, shots: [], note: "no sheet on any target" }));
  socket.close();
  process.exit(0);
}
await send("Page.enable", {}, sessionId);
await send("Page.bringToFront", {}, sessionId).catch(() => {});
await mkdir(outDir, { recursive: true });

const url = await evaluate("location.href", sessionId);
const names = await evaluate(
  '[...document.querySelectorAll(".reader-surface [data-page]")].map((el) => el.dataset.page)',
  sessionId,
);
const wanted = names.slice(first - 1, first - 1 + count);

// The sheet's own layout box, so the frame can be sized to hold two spreads.
const box0 = await evaluate(
  '(() => {' +
    '  const el = document.querySelector("[data-page]");' +
    '  const style = getComputedStyle(el);' +
    '  return { width: Math.round(el.offsetWidth), height: Math.round(el.offsetHeight),' +
    '    gap: Math.round(parseFloat(style.marginRight || "0") +' +
    '      parseFloat(getComputedStyle(el.parentElement).columnGap || "0")) };' +
    '})()',
  sessionId,
);
const frameWidth = Math.min(4000, box0.width * 2 + 240);
const frameHeight = Math.min(4000, box0.height * 2 + 240);
await send(
  "Emulation.setDeviceMetricsOverride",
  { width: frameWidth, height: frameHeight, deviceScaleFactor: 2, mobile: false },
  sessionId,
);
await sleep(400);
// A reload after the resize: the first resize may leave the frame as it was.
await send("Page.navigate", { url }, sessionId);
for (let wait = 0; wait < 60; wait += 1) {
  await sleep(250);
  const ready = await evaluate(
    'document.querySelectorAll(".reader-surface [data-page]").length',
    sessionId,
  ).catch(() => 0);
  if (ready >= names.length) break;
}
// One frame, sized to hold every sheet asked for. Sheets are laid out in rows with
// the reader's own spacing, and a scroll inside its container does not reliably
// repaint, so the frame is made big enough that nothing has to scroll.
const wantedBoxes = await evaluate(
  '(() => {' +
    '  const out = [];' +
    '  for (const el of document.querySelectorAll(".reader-surface [data-page]")) {' +
    '    const r = el.getBoundingClientRect();' +
    '    out.push({ page: el.dataset.page, left: Math.round(r.left + window.scrollX),' +
    '      top: Math.round(r.top + window.scrollY),' +
    '      width: Math.round(r.width), height: Math.round(r.height) });' +
    '  }' +
    '  return out.filter((box) => ' + JSON.stringify(wanted) + '.includes(box.page));' +
  '})()',
  sessionId,
);
const wide = Math.max(...wantedBoxes.map((box) => box.left + box.width)) + 60;
const tall = Math.max(...wantedBoxes.map((box) => box.top + box.height)) + 60;
await send(
  "Emulation.setDeviceMetricsOverride",
  {
    width: Math.min(4000, wide),
    height: Math.min(8000, tall),
    deviceScaleFactor: 2,
    mobile: false,
  },
  sessionId,
);
await sleep(400);
await send("Page.navigate", { url }, sessionId);
for (let wait = 0; wait < 60; wait += 1) {
  await sleep(250);
  const ready = await evaluate(
    'document.querySelectorAll(".reader-surface [data-page]").length',
    sessionId,
  ).catch(() => 0);
  if (ready >= names.length) break;
}
const placed = await evaluate(
  '(() => {' +
    '  const out = [];' +
    '  for (const el of document.querySelectorAll(".reader-surface [data-page]")) {' +
    '    const r = el.getBoundingClientRect();' +
    '    out.push({ page: el.dataset.page, left: Math.round(r.left), top: Math.round(r.top),' +
    '      width: Math.round(r.width), height: Math.round(r.height) });' +
    '  }' +
    '  return { sheets: out, viewportWidth: innerWidth, viewportHeight: innerHeight,' +
    '    fonts: document.fonts.status };' +
    '})()',
  sessionId,
);
const shot = await send(
  "Page.captureScreenshot",
  { format: "png", captureBeyondViewport: true },
  sessionId,
);
const bytes = Buffer.from(shot.data, "base64");
const frameFile = `${outDir}/${prefix}.frame.png`;
await writeFile(frameFile, bytes);
const imageWidth = bytes.readUInt32BE(16);
const scale = imageWidth / placed.viewportWidth;
const shots = [];
for (const sheet of placed.sheets) {
  if (!wanted.includes(sheet.page)) continue;
  if (
    sheet.left < 0 ||
    sheet.top < 0 ||
    sheet.left + sheet.width > placed.viewportWidth ||
    sheet.top + sheet.height > placed.viewportHeight
  ) {
    throw new Error(
      `page ${sheet.page} is outside the ${placed.viewportWidth}x` +
        `${placed.viewportHeight} frame: ${sheet.left},${sheet.top} ` +
        `${sheet.width}x${sheet.height}`,
    );
  }
  shots.push({
    page: sheet.page,
    frameFile,
    left: sheet.left,
    top: sheet.top,
    width: sheet.width,
    height: sheet.height,
    scale,
    viewportWidth: placed.viewportWidth,
    viewportHeight: placed.viewportHeight,
  });
}
await send("Emulation.clearDeviceMetricsOverride", {}, sessionId).catch(() => {});
if (shots.length !== wanted.length) {
  throw new Error(`captured ${shots.length} of ${wanted.length} sheets in one frame`);
}
await writeFile(
  `${outDir}/${prefix}.shots.json`,
  JSON.stringify({ shots }, null, 1),
);
console.log(JSON.stringify({ captured: shots.length, frameFile, scale }, null, 1));
socket.close();
