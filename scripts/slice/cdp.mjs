// A headless page you can evaluate one expression in, and nothing else.
//
// The probe scripts in this directory each open Chrome, disable the cache, set a viewport,
// navigate, wait for the document to settle, wake the pictures, evaluate, and close. That
// sequence is browser plumbing, not evidence: it lives here once so a probe is only the
// expression it asks.
const DEFAULT_CDP = "9341"; // Chrome DevTools port; set CHROME_PORT to move it
export const VIEWPORT = { width: 1440, height: 1200, deviceScaleFactor: 1, mobile: false };

/**
 * Evaluate `expression` in a fresh page after `url` has settled, and return its JSON value.
 *
 * The cache is disabled because a cached bundle is a different renderer from the one a probe
 * claims to have measured. Pictures are walked into view first: a below-the-fold image has no
 * intrinsic size yet, and a zero box would be read as a missing picture rather than an unloaded
 * one. `awaitPromise` is always on — every caller here runs an async body.
 */
export async function evaluateOnPage(
  url,
  expression,
  { viewport = VIEWPORT, settleMs = 4500, cdpPort = process.env.CHROME_PORT || DEFAULT_CDP } = {}
) {
  const { webSocketDebuggerUrl } = await (await fetch(`http://127.0.0.1:${cdpPort}/json/version`)).json();
  const target = await (await fetch(`http://127.0.0.1:${cdpPort}/json/new?about:blank`, { method: "PUT" })).json();
  const socket = new WebSocket(target.webSocketDebuggerUrl);
  let id = 0;
  const pending = new Map();
  socket.addEventListener("message", (event) => {
    const message = JSON.parse(event.data);
    if (message.id && pending.has(message.id)) {
      pending.get(message.id)(message);
      pending.delete(message.id);
    }
  });
  await new Promise((resolve) => socket.addEventListener("open", resolve));
  const send = (method, params = {}) =>
    new Promise((resolve) => {
      const call = ++id;
      pending.set(call, resolve);
      socket.send(JSON.stringify({ id: call, method, params }));
    });

  const close = async () => {
    await fetch(`http://127.0.0.1:${cdpPort}/json/close/${target.id}`);
    socket.close();
  };

  try {
    await send("Page.enable");
    await send("Runtime.enable");
    await send("Network.enable");
    await send("Network.setCacheDisabled", { cacheDisabled: true });
    await send("Emulation.setDeviceMetricsOverride", viewport);
    await send("Page.navigate", { url });
    await new Promise((resolve) => setTimeout(resolve, settleMs));
    await send("Runtime.evaluate", {
      expression: `(async () => {
        const step = innerHeight;
        for (let y = 0; y < document.documentElement.scrollHeight; y += step) {
          window.scrollTo(0, y);
          await new Promise((r) => setTimeout(r, 120));
        }
        window.scrollTo(0, 0);
        await Promise.all([...document.querySelectorAll('img')].map((img) =>
          img.complete ? Promise.resolve() : new Promise((r) => { img.onload = img.onerror = r; })));
      })()`,
      awaitPromise: true,
    });
    await new Promise((resolve) => setTimeout(resolve, 800));
    const result = await send("Runtime.evaluate", { returnByValue: true, expression, awaitPromise: true });
    const value = result.result?.result?.value;
    if (value === undefined) {
      throw new Error(
        `the page could not be read: ${JSON.stringify(result.result?.exceptionDetails ?? result).slice(0, 300)}`
      );
    }
    return JSON.parse(value);
  } finally {
    await close();
  }
}
