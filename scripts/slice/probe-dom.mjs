// Read the drawn page, not the plan: what the reader would actually meet.
// node scripts/slice/probe-dom.mjs <url> <width> <out.json> [mobile]
//
// The drawn document, as data. Every drawn source block carries data-block /
// data-kind / data-occurrence (scripts/slice/surface/slice.js), so the emission ledger
// can be reconciled against what the browser actually has, not against the plan.
import fs from "node:fs";
const [, , url, w = "1440", out = "/tmp/dom.json", mobile = "0"] = process.argv;
const { webSocketDebuggerUrl } = await (await fetch("http://127.0.0.1:9341/json/version")).json();
const target = await (await fetch("http://127.0.0.1:9341/json/new?about:blank", { method: "PUT" })).json();
const ws = new WebSocket(target.webSocketDebuggerUrl);
let id = 0; const pending = new Map();
ws.addEventListener("message", (e) => { const m = JSON.parse(e.data); if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); } });
await new Promise((r) => ws.addEventListener("open", r));
const send = (method, params = {}) => new Promise((r) => { const c = ++id; pending.set(c, r); ws.send(JSON.stringify({ id: c, method, params })); });
await send("Page.enable"); await send("Runtime.enable");
await send("Emulation.setDeviceMetricsOverride", { width: Number(w), height: 900, deviceScaleFactor: 2, mobile: mobile === "1" });
await send("Page.navigate", { url });
await new Promise((r) => setTimeout(r, 2500));
// Force lazy pictures to load: a picture below the fold has no intrinsic size yet, and
// "0x0" would be read as a broken image rather than an unloaded one.
await send("Runtime.evaluate", { expression: `(async () => {
  const step = innerHeight;
  for (let y = 0; y < document.documentElement.scrollHeight; y += step) {
    window.scrollTo(0, y);
    await new Promise((r) => setTimeout(r, 120));
  }
  window.scrollTo(0, 0);
  await Promise.all([...document.querySelectorAll('img')].map((img) =>
    img.complete ? Promise.resolve() : new Promise((r) => { img.onload = img.onerror = r; })));
})()` , awaitPromise: true });
await new Promise((r) => setTimeout(r, 1200));
const probe = await send("Runtime.evaluate", {
  returnByValue: true,
  expression: `JSON.stringify({
    innerWidth, scrollWidth: document.documentElement.scrollWidth,
    pages: [...document.querySelectorAll('.page')].map((page) => {
      const text = (el) => el ? el.textContent.trim() : null;
      const ps = [...page.querySelectorAll('.body p')].map((p) => p.textContent.trim());
      return {
        id: page.id, role: page.dataset.role,
        section: text(page.querySelector('.page-head .section')),
        kicker: text(page.querySelector('.kicker')),
        head: text(page.querySelector('h2.head')),
        deck: text(page.querySelector('.deck')),
        byline: text(page.querySelector('.byline')),
        pull: text(page.querySelector('blockquote.pull')),
        stat: page.querySelector('.stat') ? { value: text(page.querySelector('.stat .value')), clause: text(page.querySelector('.stat .clause')) } : null,
        jump: text(page.querySelector('.jump')),
        note: text(page.querySelector('.note')),
        held: [...page.querySelectorAll('.held-list li')].map((li) => li.textContent.trim()),
        folio: text(page.querySelector('.folio')),
        paragraphs: ps.length,
        first: ps[0] ? ps[0].slice(0, 70) : null,
        last: ps.length ? ps[ps.length - 1].slice(0, 70) : null,
        pictures: [...page.querySelectorAll('img')].map((img) => ({ w: img.naturalWidth, h: img.naturalHeight, ok: img.naturalWidth > 0, src: img.src.slice(-40) })),
        blocks: [...page.querySelectorAll('[data-block]')].map((node) => ({
          block: Number(node.dataset.block),
          kind: node.dataset.kind,
          occurrence: node.dataset.occurrence === undefined ? null : Number(node.dataset.occurrence),
          text: node.dataset.kind === 'image' ? null : node.textContent.trim(),
        })),
        bodyFontPx: page.querySelector('.body p') ? parseFloat(getComputedStyle(page.querySelector('.body p')).fontSize) : null,
      };
    }),
  })`,
});
fs.writeFileSync(out, JSON.stringify(JSON.parse(probe.result.result.value), null, 2) + "\n");
const r = JSON.parse(probe.result.result.value);
console.log(JSON.stringify({ ok: true, out, pages: r.pages.length, width: r.innerWidth, scrollWidth: r.scrollWidth }));
await fetch(`http://127.0.0.1:9341/json/close/${target.id}`); ws.close(); process.exit(0);
