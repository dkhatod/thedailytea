// What a continued paragraph draws, as the reader's DOM has it.
//
//   node scripts/slice/probe-parts.mjs <url> [width] [out.json]
//
// TASK-DK0321: the plan states a continued block in two pieces, and the reader
// must print each piece once. This reads the drawn page, not the plan: every
// paragraph's text, the piece it says it is (`data-part` / `data-parts`), the
// lines it actually took, and every paragraph whose words appear twice. A defect
// that prints a paragraph whole on both pages shows up here as a duplicate and as
// no `data-part` at all.
import { askedForHelp, sayHelp } from "./usage.mjs";

const USAGE = "<url> [width=1440] [out] [--help]";
// A flag that means "tell me what you do" must never do the thing (TASK-DK0352).
if (askedForHelp()) sayHelp("node scripts/slice/probe-parts.mjs", USAGE);

import fs from "node:fs";
const CDP = process.env.CHROME_PORT || "9341";
const [, , url, w = "1440", out = ""] = process.argv;
const width = Number(w);
const { webSocketDebuggerUrl } = await (await fetch(`http://127.0.0.1:${CDP}/json/version`)).json();
const target = await (await fetch(`http://127.0.0.1:${CDP}/json/new?about:blank`, { method: "PUT" })).json();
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
await new Promise((resolve) => ws.addEventListener("open", resolve, { once: true }));
const send = (method, params = {}) =>
  new Promise((resolve) => {
    const call = ++id;
    pending.set(call, resolve);
    ws.send(JSON.stringify({ id: call, method, params }));
  });
await send("Page.enable");
await send("Runtime.enable");
// A cached script is a different renderer from the one this probe names.
await send("Network.enable");
await send("Network.setCacheDisabled", { cacheDisabled: true });
await send("Emulation.setDeviceMetricsOverride", { width, height: 900, deviceScaleFactor: 1, mobile: width < 760 });
await send("Page.navigate", { url });
await new Promise((resolve) => setTimeout(resolve, 3000));

const probe = await send("Runtime.evaluate", {
  returnByValue: true,
  expression: `JSON.stringify((() => {
    const text = (node) => (node.textContent ?? "").replace(/\\s+/g, " ").trim();
    const lines = (node) => {
      const height = node.getBoundingClientRect().height;
      const lineHeight = parseFloat(getComputedStyle(node).lineHeight) || 0;
      return lineHeight ? Math.round(height / lineHeight) : null;
    };
    const paragraphs = [...document.querySelectorAll("p")].filter((node) => text(node).length > 0);
    const pieces = paragraphs
      .filter((node) => node.dataset.part)
      .map((node) => ({
        part: Number(node.dataset.part),
        parts: Number(node.dataset.parts),
        split_after_lines: Number(node.dataset.splitAfter),
        split_at: node.dataset.splitAt === undefined ? null : Number(node.dataset.splitAt),
        stated_lines: Number(node.dataset.lines),
        drawn_lines: lines(node),
        chars: text(node).length,
        text: text(node),
      }));
    const counts = new Map();
    for (const node of paragraphs) {
      const words = text(node);
      if (words.length < 60) continue;
      counts.set(words, (counts.get(words) ?? 0) + 1);
    }
    const duplicates = [...counts.entries()]
      .filter(([, count]) => count > 1)
      .map(([words, count]) => ({ count, chars: words.length, text: words.slice(0, 120) }));
    // A paragraph drawn twice prints the same words twice; a split one prints the
    // head and the tail, which share only their boundary. Both sentences count.
    const sentences = new Map();
    for (const node of paragraphs) {
      for (const sentence of text(node).split(/(?<=[.!?]) /)) {
        if (sentence.length < 40) continue;
        sentences.set(sentence, (sentences.get(sentence) ?? 0) + 1);
      }
    }
    const repeatedSentences = [...sentences.entries()]
      .filter(([, count]) => count > 1)
      .map(([sentence, count]) => ({ count, sentence: sentence.slice(0, 120) }));
    return {
      url: location.href,
      inner_width: innerWidth,
      paragraphs: paragraphs.length,
      pieces,
      duplicates,
      repeated_sentences: repeatedSentences,
      page_text_chars: text(document.body).length,
    };
  })())`,
});
const answer = JSON.parse(probe.result?.result?.value ?? "null");
const record = { probed: new Date().toISOString(), width, ...answer };
const json = JSON.stringify(record, null, 2);
if (out) fs.writeFileSync(out, json);
console.log(json);
await send("Target.closeTarget", { targetId: target.id });
ws.close();
