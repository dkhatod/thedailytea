import { error } from "@sveltejs/kit";
import { pictureProxy } from "#lib/server/pictureProxy.js";
import type { RequestHandler } from "./$types";

/**
 * One picture's matte cut-out, of one of the reader's own items (ADR-0125).
 *
 * The plan states a plate as `/cutouts/<digest>.webp`. A digest is a hash of a public picture's
 * bytes, so it is not a capability: the internal route serves the plate only when the caller owns
 * the item, the plate's sidecar recomputes to that digest, and the record names a source that is
 * exactly one of the item's stored pictures. This route passes the plan's own reference on and the
 * session through, and turns every refusal into a 404 the mask falls back from.
 */
export const GET: RequestHandler = (event) => {
  const url = event.url.searchParams.get("url");
  if (!url || url.length > 2048) error(400, "invalid cutout url");
  const item = encodeURIComponent(event.params.item);
  return pictureProxy(
    event,
    `/v1/items/${item}/cutout?url=${encodeURIComponent(url)}`,
  );
};
