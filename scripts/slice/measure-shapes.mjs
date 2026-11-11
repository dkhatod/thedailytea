// The shape pass: measure every picture the material carries, including the ones the plan excludes.
//
//   node scripts/slice/measure-shapes.mjs <snapshot | material.json> [width]
//   node scripts/slice/measure-shapes.mjs --help
//
// Why this is its own pass, and not part of a page render: a page only draws what the plan draws.
// A picture the plan excludes is never drawn, so the DOM never reports its size, so the shape that
// justified excluding it is lost — and the sponsor banner is recognised by its shape. Measured
// once already: `image-heavy` went 14 -> 17 pages because two pictures had no shape and an
// advertisement printed. This pass reads the material's own image URLs instead, one page, no
// pagination, and records what the browser reports for each of them.
//
// **Intrinsic, not rendered.** The measurement is `naturalWidth`/`naturalHeight`: the portrait or
// landscape fact must not depend on how a page happened to lay the picture out. The column width
// on the command line only converts that size into the height the picture prints at
// (`width * h / w`), which is how the value is read back here; the store keeps the intrinsic pair,
// because that is what `image_shapes_from_evidence` consumes.
//
// **It does not write the store itself.** `scripts/slice/build.py` does, and this script asks it
// twice: once for the work order (the picture URLs, the derivation, the column width) and once to
// record what the browser said. The key (`asset_identity`), the derivation the store is refusable
// under, and the file's shape therefore have exactly one author, and this script re-types none of
// them. Nothing here invents a shape: a picture that fails to load is recorded as `unmeasured`
// with the reason, and the command exits non-zero.
//
// The loop it belongs to, for one snapshot:
//
//   node scripts/slice/measure-shapes.mjs long-read                       # 1 the shapes
//   PYTHONPATH=backend uv run --project backend python scripts/slice/build.py long-read
//   node scripts/slice/probe-dom.mjs \
//     "http://127.0.0.1:9411/scripts/slice/surface/index.html?plans=/harness-local/slice/out/long-read" \
//     1440 harness-local/slice/out/long-read/dom-1440.json 0          # 2 what the page drew
//   node scripts/slice/probe-dom.mjs \
//     "http://127.0.0.1:9411/scripts/slice/surface/index.html?plans=/harness-local/slice/out/long-read" \
//     390 harness-local/slice/out/long-read/dom-390.json 1
//   PYTHONPATH=backend uv run --project backend python scripts/slice/build.py --measured long-read
//   node scripts/slice/probe-dom.mjs ... 1440 ... 0                     # 3 re-measure the same way
//   node scripts/slice/probe-dom.mjs ... 390 ... 1
//   PYTHONPATH=backend uv run --project backend python scripts/slice/manifest.py
//   PYTHONPATH=backend uv run --project backend python scripts/slice/build.py --shapes-check \
//     long-read image-heavy sparse synthetic                            # 4 the freeze gate
//
// Step 4 is the mechanical block: it exits 1 while any picture in any of those snapshots has no
// measured shape, or while two pictures share an identity with two different sizes. A picture that
// genuinely cannot be measured — offline, 404, a blocked host — is named, counted and blocking.
//
// Chrome must be running on `CHROME_PORT` (default 9341). This pass needs no static server: the
// measuring page is `about:blank`. The probe step below it does, on 9411.
import { askedForHelp, sayHelp } from "./usage.mjs";

const USAGE = "[--help] [--snapshot NAME]";
// A flag that means "tell me what you do" must never do the thing (TASK-DK0352).
if (askedForHelp()) sayHelp("node scripts/slice/measure-shapes.mjs", USAGE);

import fs from "node:fs";
import path from "node:path";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const BUILD = path.join(ROOT, "scripts", "slice", "build.py");
const CDP = process.env.CHROME_PORT || "9341"; // Chrome DevTools port; set CHROME_PORT to move it
const SERVER_PORT = process.env.SLICE_PORT || "9411"; // the static server the probe step needs
const TIMEOUT_MS = Number(process.env.SHAPE_TIMEOUT_MS || "15000");
const HELP = fs
  .readFileSync(fileURLToPath(import.meta.url), "utf8")
  .split("\n")
  .filter((line) => line.startsWith("//"))
  .map((line) => line.replace(/^\/\/ ?/, ""))
  .join("\n");

const args = process.argv.slice(2);
if (args.includes("--help") || args.includes("-h") || args.length === 0) {
  console.log(HELP);
  process.exit(0);
}

const target = args.find((arg) => !arg.startsWith("--"));
const widthArg = args.find((arg) => /^\d+(\.\d+)?$/.test(arg));
if (!target) {
  console.error("measure-shapes: name a snapshot or a material file. See --help.");
  process.exit(2);
}

/** The Python that can import `backend/`: the repo venv when it exists, else `python3`. */
const python = (() => {
  if (process.env.PYTHON) return process.env.PYTHON;
  const venv = path.join(ROOT, ".venv", "bin", "python");
  return fs.existsSync(venv) ? venv : "python3";
})();

/** Ask `build.py` a question and parse its JSON answer. */
function ask(flag, extra = [], input = undefined) {
  const out = execFileSync(python, [BUILD, flag, ...extra], {
    cwd: ROOT,
    input,
    encoding: "utf8",
    env: { ...process.env, PYTHONPATH: path.join(ROOT, "backend") },
    maxBuffer: 32 * 1024 * 1024,
  });
  return out;
}

// The work order: which URLs to measure, the column width to read them against, and the derivation
// the store will be written under. `--material` measures a file that is not bound to a snapshot.
const candidate = path.resolve(process.cwd(), target);
const asMaterial = target.endsWith(".json") && fs.existsSync(candidate);
const named = asMaterial ? ["--material", candidate] : [target];
const plan = JSON.parse(ask("--shapes-plan", named));
const width = widthArg ? Number(widthArg) : plan.width;

/** The file's own header, for a caller that pipes this script's output. */
console.log(`${plan.snapshot}: ${plan.pictures.length} picture(s) to measure against ${width}px`);
if (plan.pictures.length === 0) {
  // Nothing to measure, so no browser is opened. The material carries no pictures and the store
  // has nothing to add.
  ask("--shapes-record", named, JSON.stringify({ measured: {}, failed: {} }));
  console.log(`measure-shapes: ${plan.snapshot} has no pictures; nothing to measure`);
  process.exit(0);
}

async function measureEveryPicture(pictures) {
  // One page, no pagination: `about:blank` is enough, because an intrinsic size needs no layout.
  try {
    await fetch(`http://127.0.0.1:${CDP}/json/version`);
  } catch {
    console.error(
      `measure-shapes: no Chrome answering on ${CDP}. Start it, or set CHROME_PORT. Nothing was ` +
        "measured and nothing was written: a shape is never invented.",
    );
    process.exit(2);
  }
  const page = await (
    await fetch(`http://127.0.0.1:${CDP}/json/new?about:blank`, { method: "PUT" })
  ).json();
  // This pass needs no static server — the pictures are remote and the page is `about:blank` — but
  // the probe step after it does, and a frozen round whose probe silently fails is worse than a
  // warning here.
  try {
    await fetch(`http://127.0.0.1:${SERVER_PORT}/`);
  } catch {
    console.warn(
      `measure-shapes: no static server on ${SERVER_PORT}. The shapes are fine; the probe step ` +
        "after this one will not run until it is up.",
    );
  }
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  let id = 0;
  const pending = new Map();
  // The page reports "load failed"; only the network layer says *why* (a 404, a name that does not
  // resolve, a host a policy blocked). Both are collected by request, and joined by URL below.
  const requested = new Map();
  const answered = new Map();
  const broke = new Map();
  ws.addEventListener("message", (event) => {
    const message = JSON.parse(event.data);
    if (message.id && pending.has(message.id)) {
      pending.get(message.id)(message);
      pending.delete(message.id);
      return;
    }
    const params = message.params ?? {};
    if (message.method === "Network.requestWillBeSent") requested.set(params.requestId, params.request.url);
    if (message.method === "Network.responseReceived") {
      answered.set(params.requestId, { url: params.response.url, status: params.response.status });
    }
    if (message.method === "Network.loadingFailed") broke.set(params.requestId, params);
  });
  await new Promise((resolve) => ws.addEventListener("open", resolve));
  const send = (method, params = {}) =>
    new Promise((resolve) => {
      const call = ++id;
      pending.set(call, resolve);
      ws.send(JSON.stringify({ id: call, method, params }));
    });
  await send("Page.enable");
  await send("Runtime.enable");
  await send("Network.enable");
  await send("Network.setCacheDisabled", { cacheDisabled: true });
  await send("Page.navigate", { url: "about:blank" });
  await new Promise((resolve) => setTimeout(resolve, 250));

  const urls = pictures.map((picture) => picture.url);
  const drawn = await send("Runtime.evaluate", {
    returnByValue: true,
    awaitPromise: true,
    expression: `(async () => {
      // An unloaded picture reports 0x0, and 0x0 is indistinguishable from a broken asset: so every
      // job resolves on its own event, with its own timeout, and never on "the page went quiet".
      const one = (url) => new Promise((resolve) => {
        const image = new Image();
        const settle = (how) => resolve({ url, how, w: image.naturalWidth, h: image.naturalHeight });
        const timer = setTimeout(() => settle("timeout"), ${TIMEOUT_MS});
        image.onload = () => { clearTimeout(timer); settle("load"); };
        image.onerror = () => { clearTimeout(timer); settle("error"); };
        image.src = url;
      });
      return JSON.stringify(await Promise.all(${JSON.stringify(urls)}.map(one)));
    })()`,
  });
  const rows = JSON.parse(drawn.result.result.value);
  // Let the last network events land: `onerror` fires in the page before the protocol event that
  // says why, and a race here would report "load-failed" for a plain 404.
  await new Promise((resolve) => setTimeout(resolve, 300));

  /** Why a request did not produce a picture, in the words of the layer that knows. */
  const why = (url) => {
    for (const answer of answered.values()) {
      if (answer.url === url) return `http ${answer.status}`;
    }
    for (const [requestId, failure] of broke) {
      if (requested.get(requestId) !== url) continue;
      const blocked = failure.blockedReason ? ` (${failure.blockedReason})` : "";
      return `${failure.errorText || "load failed"}${blocked}`;
    }
    return "load-failed";
  };

  const measured = {};
  const failed = {};
  const lines = [];
  const picturesByUrl = new Map(pictures.map((picture) => [picture.url, picture]));
  for (const row of rows) {
    const identity = picturesByUrl.get(row.url)?.identity ?? "?";
    const aspect = row.w && row.h ? row.w / row.h : null;
    const printed = aspect ? width / aspect : null;
    if (row.how === "load") {
      // A `load` with a zero box is a broken asset. `build.py` judges that; this only says what the
      // browser reported.
      measured[row.url] = [row.w, row.h];
      lines.push(
        `  measured    ${String(row.w).padStart(5)}x${String(row.h).padEnd(5)}` +
          ` aspect ${aspect ? aspect.toFixed(2).padStart(5) : "  n/a"}` +
          ` at ${width.toFixed(1)}px -> ${printed ? printed.toFixed(1) : "n/a"}px  ${identity}`,
      );
    } else {
      failed[row.url] = row.how === "timeout" ? `timeout after ${TIMEOUT_MS}ms` : why(row.url);
      // "LOAD FAILED", not "UNMEASURED": this run did not fetch it, and the store decides whether
      // a shape is still known for it. A stored shape is evidence about the asset; a failed fetch
      // is just a failed fetch, and the two are not the same claim.
      lines.push(`  LOAD FAILED  ${row.url}  ${failed[row.url]}`);
    }
  }
  for (const line of lines) console.log(line);

  const recorded = ask("--shapes-record", named, JSON.stringify({ measured, failed }));
  await fetch(`http://127.0.0.1:${CDP}/json/close/${page.id}`);
  ws.close();
  // `--shapes-record` prints the store's verdict and nothing else, so this is the second channel:
  // the file says what is in it, and the counter above says what the browser answered.
  return JSON.parse(recorded);
}

const summary = await measureEveryPicture(plan.pictures);
const unmeasured = summary.unmeasured_count ?? 0;
const ambiguous = (summary.conflicts ?? []).length;
if (unmeasured || ambiguous) {
  console.error(
    `measure-shapes: ${unmeasured} picture(s) unmeasured, ${ambiguous} identity(ies) ambiguous. ` +
      "The store is not verified and the freeze is blocked; re-run when the hosts answer.",
  );
  process.exit(1);
}
console.log(`measure-shapes: ${summary.measured_count} picture(s) measured; store verified`);
