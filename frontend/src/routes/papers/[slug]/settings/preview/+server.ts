/**
 * The paper's preview (ADR-0043; TASK-DK0103).
 *
 * The settings page draws the paper it is editing. The composer decides that
 * page, so this route asks FastAPI to plan the draft without writing it and
 * returns the same shape the reader already renders. The browser never calls
 * FastAPI (docs/auth-and-api.md §5).
 *
 * A draft costs a compose, so the caller sends the layout it already has and
 * the answer carries `ms`, which the page turns into "that took too long, show
 * thumbnails instead" rather than a spinner nobody can predict.
 *
 * `mode` names the question (ADR-0047): `today`, `fullest` or `sketch`. It is
 * forwarded, not assumed — for a while this route sent only the layout, so every
 * tab asked the composer the same question and the pane's own labels were the
 * only thing that changed.
 */
import { json } from "@sveltejs/kit";
import type { EditionDetailDto } from "../../../../../lib/api/editions";
import { pageLimitMessage } from "../../../../../lib/paper/composeErrors";
import { apiFetch } from "../../../../../lib/server/api";
import type { RequestHandler } from "./$types";

/** The questions the preview answers (ADR-0047). Anything else is `today`. */
const PREVIEW_MODES = new Set(["today", "fullest", "sketch"]);

export const POST: RequestHandler = async (event) => {
  if (!event.cookies.get("tdt_session"))
    return json({ code: "unauthenticated" }, { status: 401 });

  let body: { layout?: unknown; mode?: unknown; section?: unknown } | null = null;
  try {
    body = await event.request.json();
  } catch {
    body = null;
  }
  if (!body || typeof body.layout !== "object" || body.layout === null) {
    return json({ code: "invalid_layout" }, { status: 422 });
  }

  const mode = PREVIEW_MODES.has(String(body.mode)) ? String(body.mode) : "today";
  // A question about a section names it. Without one the API refuses, because a
  // preview that opened every section at once is how a paper with no length
  // budget reached the page ceiling (TASK-DK0180).
  const section = typeof body.section === "string" ? body.section : null;
  const result = await apiFetch<EditionDetailDto>(
    event,
    `/v1/profiles/${encodeURIComponent(event.params.slug)}/editions/preview`,
    { method: "POST", body: { layout: body.layout, mode, section } },
  );
  if (!result.ok) {
    return json(
      { code: result.code ?? "unavailable", errors: result.errors ?? [], message: pageLimitMessage(result.code) },
      { status: result.status },
    );
  }
  return json(result.data);
};
