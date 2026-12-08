/** Response shapes the /home page reads. */
import type { components } from "../api/generated/client";
import type { SceneData } from "../onboarding/work";

type Schemas = components["schemas"];

export type Paper = Schemas["PaperOut"];
export type Source = Schemas["SourceOut"];
export type AddSourceResponse = Schemas["AddSourceResponse"];
export type FetchNowResponse = Schemas["FetchNowResponse"];
export type StarterSource = Schemas["StarterSourceResponse"];

/** A loaded plugin from the catalog the worker writes; the setup card opens on one. */
export type PluginOut = Schemas["PluginOut"];

/** A connected outside account (Spotify): who it is and whether it works. No tokens. */
export type Connection = Schemas["ConnectionOut"];

/** `GET /v1/connections/providers`: whether this instance has set a provider up. */
export type ProviderStatus = Schemas["ProviderOut"];

/** `GET /v1/jobs/{id}`: `status` is pending | running | succeeded | failed | dead. */
export type JobStatus = Schemas["JobStatusResponse"];

/*
 * `POST /v1/profiles/{id}/editions` and `GET /v1/profiles/{id}/editions`
 * return untyped JSON (no response model), so openapi.json does not describe
 * them. These mirror `app.schemas.editions`; switch to `Schemas[...]` if those
 * routes gain a `response_model`.
 */

/** `POST /v1/profiles/{id}/editions` → 202 (or 200 when one is already queued). */
export interface GenerateResponse {
  job_id: number;
}

/** One row of `GET /v1/profiles/{id}/editions`, newest first. */
export interface EditionSummary {
  id: string;
  number: number;
  composed_at?: string;
  item_count?: number;
}

/** What the home page renders: the paper, its sources, the compose job and the
 * newest edition. The route `load` composes it; the view reads it. */
import type { Appearance } from "./layout";

export interface PaperOverview {
  /** The preparing scene to paint over this page while a build runs (`?build=`). */
  reveal?: SceneData | null;
  paper: Paper | null;
  sources: Source[];
  /** Every tag the paper uses: what the tag fields offer as you type. */
  tags: string[];
  /** The starter catalog, offered as suggestions when adding a source. */
  catalog: StarterSource[];
  /** The loaded plugins; the setup card opens on one. */
  plugins: PluginOut[];
  /** Which outside accounts this instance has set up; null when it could not be read. */
  providers?: ProviderStatus[] | null;
  /** This user's connected accounts; null when they could not be read. */
  connections?: Connection[] | null;
  /** What to say after a return from a provider's sign-in (`?connected=`, `?connect_error=`). */
  notice?: { kind: "connected" | "error"; message: string } | null;
  job: JobStatus | null;
  /** A page-limit failure not followed by a successful compose. */
  pageLimitFailure?: boolean;
  latest: EditionSummary | null;
  /** Where each source prints, and the look its block chose (design §12). */
  appearances: Record<string, Appearance[]>;
  error: string | null;
}

/** The list endpoint may return a bare array or a cursor page `{items}`. */
export function editionRows(body: unknown): EditionSummary[] {
  if (Array.isArray(body)) return body as EditionSummary[];
  if (
    body &&
    typeof body === "object" &&
    Array.isArray((body as { items?: unknown }).items)
  ) {
    return (body as { items: EditionSummary[] }).items;
  }
  return [];
}
