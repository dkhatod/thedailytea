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
 */
import { json } from "@sveltejs/kit";
import type { EditionDetailDto } from "../../../../../lib/api/editions";
import { apiFetch } from "../../../../../lib/server/api";
import type { RequestHandler } from "./$types";

export const POST: RequestHandler = async (event) => {
  if (!event.cookies.get("tdt_session"))
    return json({ code: "unauthenticated" }, { status: 401 });

  let body: { layout?: unknown } | null = null;
  try {
    body = await event.request.json();
  } catch {
    body = null;
  }
  if (!body || typeof body.layout !== "object" || body.layout === null) {
    return json({ code: "invalid_layout" }, { status: 422 });
  }

  const result = await apiFetch<EditionDetailDto>(
    event,
    `/v1/profiles/${encodeURIComponent(event.params.slug)}/editions/preview`,
    { method: "POST", body: { layout: body.layout } },
  );
  if (!result.ok) {
    return json(
      { code: result.code ?? "unavailable", errors: result.errors ?? [] },
      { status: result.status },
    );
  }
  return json(result.data);
};
