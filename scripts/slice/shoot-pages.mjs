// S1: capture the pages under judgement, and measure every page at that width.
//
//   node scripts/slice/shoot-pages.mjs <url> <width> <height> <prefix> [mobile] [pages]
//
// `pages` is a comma list ("1,2,6"). Absent or `all` captures every page. The measurement is
// cheap and it is the witness, so it always covers every page; only the image is expensive and
// on request. A captured page writes a sidecar beside its PNG, naming the image's size, the
// plan and surface hashes it was taken under, the page, the rendered height, the page box, the
// page count and the time. Without it the image cannot say what it is a picture of.
import { askedForHelp, sayHelp } from "./usage.mjs";

const USAGE = "[--help] [options]";
// A flag that means "tell me what you do" must never do the thing (TASK-DK0352).
if (askedForHelp()) sayHelp("node scripts/slice/shoot-pages.mjs", USAGE);

import fs from "node:fs";
import { createHash } from "node:crypto";

const CDP = process.env.CHROME_PORT || "9341"; // Chrome DevTools port; set CHROME_PORT to move it

const [, , url, w = "1440", h = "900", prefix = "/tmp/slice", mobile = "0", pages = "all"] =
  process.argv;
const only = pages === "all" || pages === "" ? null : new Set(pages.split(",").map(Number));
const shape = Number(w) < 760 ? "phone" : "a4";
const origin = new URL(url).origin;
const planDir = new URL(url).searchParams.get("plans") ?? ".";
const planText = await (await fetch(`${origin}${planDir}/plan-${shape}.json`, { cache: "no-store" })).text();
const plan = JSON.parse(planText);
const planSha = createHash("sha256").update(planText).digest("hex");
const surfaceDigest = createHash("sha256");
for (const name of ["index.html", "slice.css", "slice.js"]) {
  const text = await (await fetch(`${origin}/scripts/slice/surface/${name}`, { cache: "no-store" })).text();
  surfaceDigest.update(name).update("\0").update(text);
}
const surfaceSha = surfaceDigest.digest("hex");
const versionRes = await fetch(`http://127.0.0.1:${CDP}/json/version`);
const { webSocketDebuggerUrl } = await versionRes.json();
const targetRes = await fetch(`http://127.0.0.1:${CDP}/json/new?about:blank`, { method: "PUT" });
const target = await targetRes.json();

const ws = new WebSocket(target.webSocketDebuggerUrl);
let id = 0;
const pending = new Map();
ws.addEventListener("message", (event) => {
  const message = JSON.parse(event.data);
  if (message.id && pending.has(message.id)) {
    pending.get(message.id)(message);
    pending.delete(message.id);
  }
});
await new Promise((resolve) => ws.addEventListener("open", resolve));
const send = (method, params = {}) =>
  new Promise((resolve) => {
    const call = ++id;
    pending.set(call, resolve);
    ws.send(JSON.stringify({ id: call, method, params }));
  });
const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

await send("Page.enable");
await send("Runtime.enable");
// Draw the surface whose hash the sidecar will name, not a cached copy of an older one.
await send("Network.enable");
await send("Network.setCacheDisabled", { cacheDisabled: true });
await send("Emulation.setDeviceMetricsOverride", {
  width: Number(w), height: Number(h), deviceScaleFactor: 2, mobile: mobile === "1",
});
await send("Page.navigate", { url });
await pause(3000);

const probe = await send("Runtime.evaluate", {
  expression: `(() => {
    const pages = [...document.querySelectorAll('.page')];
    return JSON.stringify({
      innerWidth,
      scrollWidth: document.documentElement.scrollWidth,
      shape: document.querySelector('#shape')?.textContent,
      deviceScaleFactor: window.devicePixelRatio,
      pages: pages.map((page) => {
        const paragraph = page.querySelector('.body p');
        const body = page.querySelector('.body');
        const box = body?.getBoundingClientRect();
        const size = paragraph ? parseFloat(getComputedStyle(paragraph).fontSize) : null;
        // Sample the body column, not one stray line: the longest paragraphs on the page.
        const samples = [...page.querySelectorAll('.body > p')]
          .filter((p) => (p.textContent ?? '').trim().length >= 120)
          .sort((a, b) => (b.textContent ?? '').length - (a.textContent ?? '').length)
          .slice(0, 3);
        let sampledChars = 0;
        let sampledLines = 0;
        for (const sample of samples) {
          const range = document.createRange();
          range.selectNodeContents(sample);
          const tops = new Set();
          for (const rect of range.getClientRects()) {
            if (rect.width > 2 && rect.height > 2) tops.add(Math.round(rect.top));
          }
          sampledChars += (sample.textContent ?? '').length;
          sampledLines += tops.size;
        }
        const lines = sampledLines || null;
        const chars = sampledLines ? Math.round(sampledChars / sampledLines) : null;
        return {
          role: page.dataset.role,
          id: page.id,
          top: Math.round(page.getBoundingClientRect().top + window.scrollY),
          height: Math.round(page.getBoundingClientRect().height),
          paragraphs: page.querySelectorAll('.body p').length,
          pictures: page.querySelectorAll('img').length,
          bodyFontPx: size,
          measurePx: box ? Math.round(box.width) : null,
          charsPerLine: chars,
          lines,
          columns: body ? getComputedStyle(body).columnCount : null,
        };
      }),
    });
  })()`,
  returnByValue: true,
});

const report = JSON.parse(probe.result.result.value);
for (const [index, page] of report.pages.entries()) {
  // The measurement covers every page: it is the witness, and it is cheap.
  page.box_height_px = page.height;
  page.box_px = plan.geometry?.page_h ?? null;
  if (only && !only.has(index + 1)) {
    page.status = "not-captured";
    continue;
  }
  const shot = await send("Page.captureScreenshot", {
    format: "png",
    captureBeyondViewport: true,
    clip: { x: 0, y: page.top, width: Number(w), height: Math.min(page.height, 6000), scale: 1 },
  });
  const file = `${prefix}-p${index + 1}.png`;
  const png = Buffer.from(shot.result.data, "base64");
  fs.writeFileSync(file, png);
  // The sidecar: what this image is a picture of. A capture without one is unbound, and an
  // unbound capture is not evidence.
  const sidecar = {
    image: file,
    image_bytes: png.length,
    // The image's own hash: a sidecar is a claim about a file, and a claim nobody compares
    // with the file is not a witness. A replaced PNG no longer matches its sidecar.
    image_sha256: createHash("sha256").update(png).digest("hex"),
    // The path as given on the command line (repo-relative when run from the repo), so the
    // gate can tell that a sidecar sits beside the image it describes.
    path: file,
    capture_w: Number(w),
    capture_h: Number(h),
    mobile: mobile === "1",
    page: index + 1,
    role: page.role,
    rendered_px: page.height,
    scroll_px: page.scroll,
    box_height_px: plan.geometry?.page_h ?? null,
    plan_path: `${planDir}/plan-${shape}.json`,
    plan_sha256: planSha,
    surface_sha256: surfaceSha,
    pages: report.pages.length,
    taken_at: new Date().toISOString(),
  };
  fs.writeFileSync(`${file}.json`, JSON.stringify(sidecar, null, 2) + "\n");
  page.status = "captured";
  page.file = file;
  page.sidecar = `${file}.json`;
}
fs.writeFileSync(`${prefix}-measure.json`, JSON.stringify(report, null, 2) + "\n");
console.log(JSON.stringify({
  url, width: Number(w), innerWidth: report.innerWidth, scrollWidth: report.scrollWidth,
  shape: report.shape, pages: report.pages.map((p) => `${p.role} ${p.height}px ${p.bodyFontPx ?? "-"}px/${p.charsPerLine ?? "-"}ch`),
}));
await fetch(`http://127.0.0.1:${CDP}/json/close/${target.id}`);
ws.close();
process.exit(0);
