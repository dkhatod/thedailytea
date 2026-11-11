// Read the pictures the reader actually drew: input, drawn element, painted box.
// node scripts/slice/probe-images.mjs <snapshot>[,<snapshot>] [width] [out.json]
//
// The plan states a picture URL and (on some pages) a `picture_boxes` cost. This probe
// reads what the browser has instead: every <img> that loaded or failed, its natural
// size, and the box the sheet paints for it. A picture that the reader refuses to draw
// (the fixture's data: URI) appears as a [role=img] placeholder, not an <img>, so both
// are collected: a report that only lists <img> would silently drop the failure.
//
// It also measures the masthead on the front sheet at the real text size: its drawn
// height, its nameplate type size, and the clearance to the first line of content.
import { askedForHelp, sayHelp } from "./usage.mjs";

const USAGE = "[--help] [options]";
// A flag that means "tell me what you do" must never do the thing (TASK-DK0352).
if (askedForHelp()) sayHelp("node scripts/slice/probe-images.mjs", USAGE);

import fs from "node:fs";
import { createHash } from "node:crypto";

const CDP = process.env.CHROME_PORT || "9341";
const [, , snaps = "long-read,image-heavy,mixed-day", w = "1440", out = "/tmp/probe-images.json"] =
	process.argv;
const BASE = process.env.READER_ORIGIN || "http://127.0.0.1:5199";
const width = Number(w);

const { webSocketDebuggerUrl } = await (await fetch(`http://127.0.0.1:${CDP}/json/version`)).json();
const target = await (await fetch(`http://127.0.0.1:${CDP}/json/new?about:blank`, { method: "PUT" })).json();
const ws = new WebSocket(target.webSocketDebuggerUrl);
let id = 0;
const pending = new Map();
ws.addEventListener("message", (e) => {
	const m = JSON.parse(e.data);
	if (m.id && pending.has(m.id)) {
		pending.get(m.id)(m);
		pending.delete(m.id);
	}
});
await new Promise((r) => ws.addEventListener("open", r));
const send = (method, params = {}) =>
	new Promise((r) => {
		const c = ++id;
		pending.set(c, r);
		ws.send(JSON.stringify({ id: c, method, params }));
	});
const evaluate = async (expression, awaitPromise = false) => {
	const reply = await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise });
	if (reply.result?.exceptionDetails) throw new Error(JSON.stringify(reply.result.exceptionDetails));
	return reply.result?.result?.value;
};

await send("Page.enable");
await send("Runtime.enable");
await send("Network.enable");
await send("Network.setCacheDisabled", { cacheDisabled: true });
await send("Emulation.setDeviceMetricsOverride", {
	width,
	height: 1200,
	deviceScaleFactor: 1,
	mobile: false
});

const MEASURE = `(() => {
  const r = (el) => { const b = el.getBoundingClientRect(); return {
    x: Math.round(b.x * 10) / 10, y: Math.round(b.y * 10) / 10,
    w: Math.round(b.width * 10) / 10, h: Math.round(b.height * 10) / 10 }; };
  const cut = (s, n = 64) => (s || '').length > n ? s.slice(0, n) + '…' : (s || '');
  // The ink a picture actually paints inside its box: object-fit contain keeps the picture's
  // own aspect, so a box the plan charged for the wrong aspect prints as a letterbox. This is the
  // number that separates "drew the box" from "filled the box".
  const ink = (img, box) => {
    const nw = img.naturalWidth, nh = img.naturalHeight;
    if (!nw || !nh || !box.w || !box.h) return null;
    if (getComputedStyle(img).objectFit === 'cover') return { w: box.w, h: box.h };
    const s = Math.min(box.w / nw, box.h / nh);
    return { w: Math.round(nw * s * 10) / 10, h: Math.round(nh * s * 10) / 10 };
  };
  // The reader draws one absolutely placed sheet per page, keyed data-page (PlacedSheet).
  const pages = [...document.querySelectorAll('.sheet[data-page], .page[data-page]')];
  return {
    url: location.href,
    fonts: [...new Set([...document.querySelectorAll('.story-body p')].slice(0, 6)
      .map((p) => getComputedStyle(p).fontFamily))],
    pages: pages.map((page) => {
      const cs = getComputedStyle(page);
      const masthead = page.querySelector('header');
      const nameplate = masthead?.querySelector('h1') ?? null;
      const dateline = masthead?.querySelector('time') ?? null;
      const runningHead = page.querySelector('.running-head');
      const firstText = [...page.querySelectorAll('.story-headline, .story-body p, .story-deck')]
        .filter((el) => el.textContent.trim().length > 0)
        .sort((a, b) => a.getBoundingClientRect().top - b.getBoundingClientRect().top)[0] ?? null;
      const imgs = [...page.querySelectorAll('img')].map((img) => {
        const st = getComputedStyle(img);
        const fig = img.closest('figure');
        const box = r(img);
        return {
          src: cut(img.currentSrc || img.src, 72),
          dataUri: (img.currentSrc || img.src).startsWith('data:'),
          natural: [img.naturalWidth, img.naturalHeight],
          complete: img.complete,
          box,
          ink: ink(img, box),
          figure: fig ? r(fig) : null,
          objectFit: st.objectFit,
          aspectRatio: st.aspectRatio,
          cssClass: cut(img.className, 90),
          loaded: img.complete && img.naturalWidth > 0
        };
      });
      const placeholders = [...page.querySelectorAll('[role="img"]')].map((el) => ({
        ariaLabel: el.getAttribute('aria-label'),
        label: cut(el.textContent.trim(), 48),
        box: r(el),
        figure: el.closest('figure') ? r(el.closest('figure')) : null
      }));
      return {
        key: page.dataset.page,
        role: page.dataset.role ?? null,
        transform: cut(cs.transform, 60),
        box: r(page),
        scale: Math.round((r(page).h / 1122.52) * 1000) / 1000,
        masthead: masthead
          ? {
              box: r(masthead),
              /* The band the sheet reserves: the grid item the nameplate sits in, and the rows it
                 spans. A nameplate drawn smaller than its band is furniture the composer paid for
                 and the sheet did not use. */
              band: masthead.parentElement
                ? { ...r(masthead.parentElement), gridRow: masthead.parentElement.getAttribute('style') }
                : null,
              nameplateFontPx: nameplate ? parseFloat(getComputedStyle(nameplate).fontSize) : null,
              nameplateLinePx: nameplate ? Math.round(nameplate.getBoundingClientRect().height) : null,
              nameplate: nameplate?.textContent.trim() ?? null,
              dateline: dateline?.textContent.trim() ?? null,
              datelineRaw: dateline?.getAttribute('datetime') ?? null
            }
          : null,
        insideLine: page.querySelector('[data-inside-line]')
          ? {
              box: r(page.querySelector('[data-inside-line]')),
              entries: page.querySelectorAll('[data-inside-entry]').length,
              row: page.querySelector('[data-inside-line]').getAttribute('style')
            }
          : null,
        runningHead: runningHead ? { text: runningHead.textContent.replace(/\\s+/g, ' ').trim(), box: r(runningHead) } : null,
        firstText: firstText
          ? { text: cut(firstText.textContent.replace(/\\s+/g, ' ').trim(), 70), top: Math.round(firstText.getBoundingClientRect().top * 10) / 10,
              /* In plan px from the sheet's own top, so two runs can be compared: the desk moves
                 every sheet, so an absolute viewport coordinate says nothing. */
              relTop: Math.round((firstText.getBoundingClientRect().top - page.getBoundingClientRect().top) / (page.getBoundingClientRect().height / 1122.52) * 10) / 10 }
          : null,
        linePx: firstText ? Math.round(parseFloat(getComputedStyle(firstText).lineHeight) * 10) / 10 : null,
        imgs,
        placeholders,
        textLength: page.textContent.replace(/\\s+/g, ' ').trim().length
      };
    })
  };
})()`;

// The served renderer, not the tree: a dev server can serve a module that a concurrent
// edit has already replaced on disk, so the numbers below name the code that drew them.
const RENDERER = [
	"/src/lib/reader/PlacedSheet.svelte",
	"/src/lib/layout/Masthead.svelte",
	"/src/lib/renderers/Blocks.svelte",
	"/src/lib/renderers/Media.svelte",
	"/src/lib/layout/page.ts",
	"/src/lib/layout/fromPlan.ts"
];
const sha = (text) => createHash("sha256").update(text).digest("hex").slice(0, 12);
const served = {};
for (const name of RENDERER) {
	const text = await (await fetch(`${BASE}${name}`, { cache: "no-store" })).text();
	served[name] = sha(text);
}
const planSha = (snapshot, shape) => {
	try {
		return sha(fs.readFileSync(`harness-local/slice/out/${snapshot}/plan-${shape}.json`, "utf8"));
	} catch {
		try {
			return sha(fs.readFileSync(`harness-local/plan-reader/${snapshot}-${shape}.json`, "utf8"));
		} catch {
			return null;
		}
	}
};

const results = { served, snapshots: {} };
for (const snapshot of snaps.split(",")) {
	const shapeQ = width < 760 ? "phone" : "a4";
	const url = `${BASE}/workbench/plan?snapshot=${snapshot}&shape=${shapeQ}&chrome=0`;
	await send("Page.navigate", { url });
	await new Promise((r) => setTimeout(r, 2500));
	// Every sheet is in the DOM on one desk, but a lazy <img> on a sheet the camera is
	// not over has no natural size yet, and 0x0 reads as a broken picture rather than an
	// unloaded one. Eager loading makes the element's state a statement about the URL.
	await evaluate(
		`(async () => {
      document.querySelectorAll('img').forEach((img) => { img.loading = 'eager'; });
      const step = innerHeight;
      for (let y = 0; y < document.documentElement.scrollHeight; y += step) {
        window.scrollTo(0, y); await new Promise((r) => setTimeout(r, 120));
      }
      window.scrollTo(0, 0);
      await Promise.all([...document.querySelectorAll('img')].map((img) =>
        img.complete ? 0 : new Promise((r) => { img.onload = img.onerror = r; })));
    })()`,
		true
	);
	await new Promise((r) => setTimeout(r, 1500));
	// Press Fit so the camera is a stated choice, not whatever the last visit stored: the
	// camera's own zoom is recorded with every box below.
	await evaluate(
		`(() => { const b = [...document.querySelectorAll('button')].find((n) => n.textContent.trim() === 'Fit'); if (b) b.click(); return !!b; })()`
	);
	await new Promise((r) => setTimeout(r, 900));
	const measured = await evaluate(MEASURE);
	results.snapshots[snapshot] = { ...measured, plan_sha256: planSha(snapshot, shapeQ) };
	console.log(
		`${snapshot}: ${measured.pages.length} pages, ${measured.pages.reduce((n, p) => n + p.imgs.length, 0)} <img>, ` +
			`${measured.pages.reduce((n, p) => n + p.placeholders.length, 0)} placeholders`
	);
	const shotDir = "/tmp/probe-images";
	fs.mkdirSync(shotDir, { recursive: true });
	for (const page of measured.pages) {
		if (page.box.w < 100 || !(page.imgs.length || page.placeholders.length)) continue;
		const clip = { x: page.box.x, y: page.box.y, width: page.box.w, height: page.box.h, scale: 1 };
		const shot = await send("Page.captureScreenshot", { format: "png", clip, captureBeyondViewport: true });
		const data = shot.result?.data;
		if (data) fs.writeFileSync(`${shotDir}/${snapshot}-${page.key}.png`, Buffer.from(data, "base64"));
	}
}
fs.writeFileSync(out, JSON.stringify(results, null, 1));
console.log(`wrote ${out}`);
ws.close();
