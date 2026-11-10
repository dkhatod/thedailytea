// S1: capture each slice page at the width the reader will meet it, and measure
// the type at that width. A sheet that scaled to a phone can be correct and
// unreadable, so this reports the rendered font-size and the measure, not the plan.
//
// node harness-local/slice/shoot-pages.mjs <url> <width> <height> <prefix> [mobile]
import fs from "node:fs";

const [, , url, w = "1440", h = "900", prefix = "/tmp/slice", mobile = "0"] = process.argv;
const versionRes = await fetch("http://127.0.0.1:9341/json/version");
const { webSocketDebuggerUrl } = await versionRes.json();
const targetRes = await fetch("http://127.0.0.1:9341/json/new?about:blank", { method: "PUT" });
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
  const shot = await send("Page.captureScreenshot", {
    format: "png",
    captureBeyondViewport: true,
    clip: { x: 0, y: page.top, width: Number(w), height: Math.min(page.height, 6000), scale: 1 },
  });
  const file = `${prefix}-p${index + 1}.png`;
  fs.writeFileSync(file, Buffer.from(shot.result.data, "base64"));
  page.file = file;
}
fs.writeFileSync(`${prefix}-measure.json`, JSON.stringify(report, null, 2) + "\n");
console.log(JSON.stringify({
  url, width: Number(w), innerWidth: report.innerWidth, scrollWidth: report.scrollWidth,
  shape: report.shape, pages: report.pages.map((p) => `${p.role} ${p.height}px ${p.bodyFontPx ?? "-"}px/${p.charsPerLine ?? "-"}ch`),
}));
await fetch(`http://127.0.0.1:9341/json/close/${target.id}`);
ws.close();
process.exit(0);
