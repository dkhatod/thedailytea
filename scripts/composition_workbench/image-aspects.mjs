// Record each source picture's natural aspect so a page can tell a picture from a rule.
//
// The corpus stores no dimensions. A 2000x182 promotional strip is not a plate: printed
// as the page's only picture it says something the source did not. This pass loads every
// unique image URL once, reads its natural size, and writes {url: width/height}.
//
// usage: node image-aspects.mjs <endpoint> <scenario-json> <out-json>

import { readFile, writeFile } from "node:fs/promises";

const [endpoint, scenarioPath, out] = process.argv.slice(2);
const scenario = JSON.parse(await readFile(scenarioPath, "utf8"));
const urls = [
  ...new Set(
    Object.values(scenario.items).flatMap((item) =>
      (item.body || []).filter((block) => block.kind === "image").map((block) => block.url),
    ),
  ),
];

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
const send = (method, params = {}, sessionId) =>
  new Promise((resolve, reject) => {
    const id = next++;
    waiting.set(id, { resolve, reject });
    socket.send(JSON.stringify({ id, method, params, sessionId }));
  });

const { targetId } = await send("Target.createTarget", { url: "about:blank" });
const { sessionId } = await send("Target.attachToTarget", { targetId, flatten: true });
await send("Page.enable", {}, sessionId);
await send("Runtime.enable", {}, sessionId);
await send("Page.navigate", { url: "about:blank" }, sessionId);

const aspects = {};
for (const url of urls) {
  const { result } = await send(
    "Runtime.evaluate",
    {
      expression: `new Promise((resolve) => {
        const img = new Image();
        img.crossOrigin = "anonymous";
        img.onload = () => resolve(JSON.stringify({ w: img.naturalWidth, h: img.naturalHeight }));
        img.onerror = () => resolve("null");
        img.src = ${JSON.stringify(url)};
        setTimeout(() => resolve("null"), 15000);
      })`,
      awaitPromise: true,
      returnByValue: true,
    },
    sessionId,
  );
  const size = JSON.parse(result.value || "null");
  if (size && size.w && size.h) aspects[url] = Number((size.w / size.h).toFixed(3));
}
await writeFile(out, JSON.stringify(aspects, null, 1));
console.log(`recorded ${Object.keys(aspects).length} of ${urls.length} picture aspects -> ${out}`);
await send("Target.closeTarget", { targetId });
socket.close();
