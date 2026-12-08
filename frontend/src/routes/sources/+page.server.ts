/**
 * Home: the signed-in user's paper controls.
 *
 * - The source manager: add a source (a starter name, a Substack handle or a feed
 *   link), see each source's status, fetch one now, remove one. Those actions
 *   are shared with setup (`lib/server/sourceActions.ts`).
 * - "Generate my paper": `POST /v1/profiles/{id}/editions` (TASK-DK0003)
 *   queues a compose and answers with a job id. The page then reloads itself
 *   (meta refresh, so it works without JavaScript) until `GET /v1/jobs/{id}`
 *   is finished, and shows the newest edition from the edition list.
 * - Source settings (`?settings=<id>`): the card is rendered over this page and
 *   saved by the `save` action, so there is no separate settings route.
 *
 * Rendering the edition itself belongs to the reading story.
 */
import { error, fail, isHttpError, isRedirect, redirect, type RequestEvent } from "@sveltejs/kit";
import { apiFetch, messageFor, postAuth } from "../../lib/server/api";
import {
  editionRows,
  type GenerateResponse,
  type JobStatus,
  type Paper,
  type PaperOverview,
  type Source,
  type PluginOut,
  type Connection,
  type ProviderStatus,
  type StarterSource,
} from "../../lib/paper/types";
import {
  directUpdateFromForm,
  formFields,
  updateFromForm,
  type SourceSettings,
} from "../../lib/settings/schemaForm";
import type { FieldError } from "../../lib/settings/validate";
import { sourceActions } from "../../lib/server/sourceActions";
import { connectionActions } from "../../lib/server/connectionActions";
import { noticeFromQuery } from "../../lib/paper/connections";
import { readerPath } from "../../lib/paper/routes";
import {
  LOOK_CHOICES,
  appearancesOf,
  describeLayoutFault,
  setBlockLook,
  type Appearance,
  type Layout,
} from "../../lib/paper/layout";
import { sceneFor } from "../../lib/onboarding/work";
import type { Actions, PageServerLoad } from "../home/$types";

type ApiEvent = Pick<RequestEvent, "fetch" | "cookies" | "url" | "request">;

/** Every tag on any source, once, sorted. */
function tagsOf(sources: Source[]): string[] {
  const seen = new Map<string, string>();
  for (const source of sources) {
    for (const tag of source.channels ?? []) {
      const key = tag.toLowerCase();
      if (!seen.has(key)) seen.set(key, tag);
    }
  }
  return [...seen.values()].sort((a, b) => a.localeCompare(b));
}

/**
 * The tags from the card's field. The card sends JSON (the input is client
 * state); a no-JavaScript post may send one tag per repeated field instead.
 */
function tagsFrom(form: FormData): string[] | null {
  const raw = form.get("tags");
  if (typeof raw === "string") {
    try {
      const parsed: unknown = JSON.parse(raw);
      if (Array.isArray(parsed))
        return parsed.filter((one): one is string => typeof one === "string");
    } catch {
      return null;
    }
    return null;
  }
  const repeated = form.getAll("tags").map(String);
  return repeated.length ? repeated : null;
}

/** The user's default paper, or a redirect to /login when the session is gone. */
async function defaultPaper(event: ApiEvent): Promise<Paper> {
  const slug = (event as ApiEvent & { params?: { slug?: string } }).params?.slug;
  const path = slug ? `/v1/profiles/${encodeURIComponent(slug)}` : "/v1/profiles/default";
  const paper = await apiFetch<Paper>(event, path);
  if (!paper.ok) {
    if (paper.status === 401) redirect(303, "/login");
    if (paper.status === 404) error(404, "Paper not found");
    throw new Error(`default paper: ${paper.code ?? paper.status}`);
  }
  return paper.data;
}

/** The paper, its sources, the compose job and the newest edition. */
async function loadPaperOverview(event: ApiEvent): Promise<PaperOverview> {
  if (!event.cookies.get("tdt_session")) redirect(303, "/login");

  let paper: Paper;
  try {
    paper = await defaultPaper(event);
  } catch (e) {
    // defaultPaper redirects to /login on 401; that redirect must win.
    if (isRedirect(e) || isHttpError(e)) throw e;
    return {
      paper: null,
      sources: [],
      tags: [],
      catalog: [],
      plugins: [],
      providers: null,
      connections: null,
      notice: null,
      job: null,
      latest: null,
      appearances: {},
      error: messageFor("unavailable"),
    };
  }

  // `?build=` is the pour: only the Generate button mints it, and it is what
  // makes this page's data carry a scene. Plain `?job=` stays a quiet,
  // bookmarkable job indicator.
  const jobId =
    event.url.searchParams.get("build") ?? event.url.searchParams.get("job");
  const [
    sources,
    catalog,
    plugins,
    providers,
    connections,
    job,
    editions,
    layout,
    pageLimitFailures,
  ] = await Promise.all([
    apiFetch<Source[]>(event, `/v1/profiles/${paper.id}/sources`),
    apiFetch<StarterSource[]>(event, "/v1/onboarding/catalog"),
    apiFetch<PluginOut[]>(event, "/v1/plugins"),
    apiFetch<ProviderStatus[]>(event, "/v1/connections/providers"),
    apiFetch<Connection[]>(event, "/v1/connections"),
    jobId && /^[\w-]{1,64}$/.test(jobId)
      ? apiFetch<JobStatus>(event, `/v1/jobs/${jobId}`)
      : Promise.resolve(null),
    apiFetch<unknown>(event, `/v1/profiles/${paper.id}/editions`),
    // One read of the paper, so a source card can say where it prints and let
    // the reader change that block's look (design §12).
    apiFetch<{ layout: Layout }>(event, `/v1/profiles/${paper.id}/layout`),
    apiFetch<{ items: unknown[] }>(
      event,
      `/v1/jobs/failures?profile_id=${encodeURIComponent(paper.id)}&unresolved=true&error_code=edition_page_limit&limit=1`,
    ),
  ]);

  const latest = editions.ok ? (editionRows(editions.data)[0] ?? null) : null;
  const building = event.url.searchParams.has("build");

  return {
    paper,
    sources: sources.ok ? sources.data : [],
    // The tags the paper already uses: offered while typing, so one idea keeps
    // one spelling instead of growing a second vocabulary.
    tags: tagsOf(sources.ok ? sources.data : []),
    // Suggestions are a convenience: without them the field still takes a link.
    catalog: catalog.ok ? catalog.data : [],
    // The setup card opens on one; like the catalog, it is a convenience.
    plugins: plugins.ok ? plugins.data : [],
    // Connected accounts: null means "could not be read", which the card says
    // plainly instead of offering a Connect that cannot work.
    providers: providers.ok ? providers.data : null,
    connections: connections.ok ? connections.data : null,
    notice: noticeFromQuery(event.url.searchParams),
    job: job?.ok ? job.data : null,
    pageLimitFailure:
      pageLimitFailures.ok && pageLimitFailures.data.items.length > 0,
    latest,
    appearances: appearancesBySource(
      layout.ok ? layout.data.layout : null,
      sources.ok ? sources.data : [],
    ),
    error: null,
    // The same scene as setup: it pours while the worker runs, then opens the
    // edition it built. Data, not a client flag, so it is server-rendered.
    reveal:
      building && job?.ok
        ? sceneFor(
            job.data.status,
            sources.ok ? sources.data : null,
            latest ? readerPath(paper.id, latest.number) : null,
          )
        : null,
  };
}

export const load: PageServerLoad = async (event) => {
  const overview = await loadPaperOverview(event);
  // Sources belong to a paper (ADR-0140): the page lives at /papers/<id>/sources. This route
  // only forwards there, keeping the query so setup, settings and job links still work.
  if (overview.paper && !(event.params as { slug?: string }).slug) {
    redirect(303, `/papers/${encodeURIComponent(overview.paper.id)}/sources${event.url.search}`);
  }
  // `?settings=<id>` opens the settings card over the paper, so that URL is a
  // real page: a reload or a link renders the card server-side, and without
  // JavaScript the form below still posts and validates.
  const requested = event.url.searchParams.get("settings");
  if (!requested) {
    // `?setup=<plugin_id>` opens the setup card (create mode): the plugin is
    // read from the catalog the worker wrote, with the same tolerance as the
    // suggestions — without it the link field still works.
    const setupId = event.url.searchParams.get("setup");
    if (!setupId)
      return {
        ...overview,
        openSettings: null,
        settingsError: null,
        openSetup: null,
        setupLink: null,
      };
    const plugin = overview.plugins.find((entry) => entry.id === setupId);
    if (!plugin) {
      return {
        ...overview,
        openSettings: null,
        settingsError: null,
        openSetup: null,
        setupLink: event.url.searchParams.get("link") ?? "",
      };
    }
    return {
      ...overview,
      openSettings: null,
      settingsError: null,
      openSetup: plugin,
      setupLink: event.url.searchParams.get("link") ?? "",
    };
  }

  const result = await apiFetch<SourceSettings>(
    event,
    `/v1/sources/${encodeURIComponent(requested)}/settings`,
  );
  if (!result.ok) {
    if (result.status === 401) redirect(303, "/login");
    return {
      ...overview,
      openSettings: null,
      settingsError: messageFor(result.code),
    };
  }
  return {
    ...overview,
    openSettings: result.data,

    settingsError: null,
    openSetup: null,
    setupLink: null,
  };
};

/**
 * Every source's blocks, keyed by source id (design §12).
 *
 * Computed once for the page rather than per open card, because a card can open
 * from client state as well as from `?settings=`. A paper that has no layout yet
 * simply has no shortcuts: the card still works.
 */
function appearancesBySource(
  layout: Layout | null,
  sources: Source[],
): Record<string, Appearance[]> {
  if (layout === null) return {};
  return Object.fromEntries(
    sources.map((source) => [source.id, appearancesOf(layout, source)]),
  );
}

export const actions: Actions = {
  /** Saves one source's settings from the card. The card carries its own id in
   * a hidden field, so the action does not depend on the query string. */
  save: async (event) => {
    const form = await event.request.formData();
    const sourceId = String(form.get("source_id") ?? "");
    if (!sourceId) {
      return fail(400, {
        action: "save" as const,
        message: "No source was selected.",
        errors: [] as FieldError[],
      });
    }
    const path = `/v1/sources/${encodeURIComponent(sourceId)}/settings`;
    // A JavaScript save carries the whole non-secret config (config_json) and
    // the secrets typed or cleared — PUT straight, no read. The backend's
    // apply_update is the validation boundary either way. A no-JS form view
    // sends unchanged JSON, so its JSON-only fields still merge against the
    // server-stored config and keep the read-merge path.
    let update = directUpdateFromForm(form);
    if (update !== null && !("error" in update)) {
      // The JSON document carries the card's tags as well as the plugin
      // config. The tags are written by their own endpoint below, so they
      // must not reach the config column (the plugin schema refuses them).
      const { tags: _tags, ...config } = update.config;
      update = { ...update, config };
    }
    if (update === null) {
      const current = await apiFetch<SourceSettings>(event, path);
      if (!current.ok) {
        if (current.status === 401) redirect(303, "/login");
        return fail(current.status >= 500 ? 502 : current.status, {
          action: "save" as const,
          message: messageFor(current.code),
          errors: [] as FieldError[],
        });
      }
      update = updateFromForm(
        formFields(current.data.config_schema),
        current.data.config,
        form,
      );
    }
    if ("error" in update) {
      return fail(400, {
        action: "save" as const,
        message: messageFor(update.error),
        errors: [] as FieldError[],
      });
    }

    const result = await apiFetch<SourceSettings>(event, path, {
      method: "PUT",
      body: { config: update.config, secrets: update.secrets },
    });
    if (!result.ok) {
      if (result.status === 401) redirect(303, "/login");
      return fail(result.status >= 500 ? 502 : result.status, {
        action: "save" as const,
        message: messageFor(result.code),
        errors: result.errors ?? [],
      });
    }
    // The tags the reader set on the card. A section prints the sources that
    // carry a tag it names (TASK-DK0102). The config saved already, so a
    // refusal here must say so rather than look like a no-op.
    const channels = tagsFrom(form);
    if (channels === null) {
      return {
        action: "save" as const,
        saved: true as const,
        settings: result.data,
      };
    }
    const tags = await apiFetch<{ channels: string[] }>(
      event,
      `/v1/sources/${encodeURIComponent(sourceId)}/tags`,
      { method: "PUT", body: { tags: channels } },
    );
    if (!tags.ok) {
      if (tags.status === 401) redirect(303, "/login");
      return fail(400, {
        action: "save" as const,
        message: `Settings saved, but the tags did not save: ${messageFor(tags.code)}`,
        errors: [] as FieldError[],
      });
    }
    return {
      action: "save" as const,
      saved: true as const,
      settings: { ...result.data, channels: tags.data.channels },
    };
  },

  /**
   * Change the look of the block a source card names ("Appears in Listening as
   * Covers") — design §12. The card sends the block; the alias, the section title
   * and the look's label are read here, so the form cannot point at another
   * user's block or at a block that does not print this source.
   */
  blockLook: async (event) => {
    const form = await event.request.formData();
    const sourceId = String(form.get("source_id") ?? "");
    const sectionIndex = Number(form.get("section_index") ?? "");
    const blockKey = String(form.get("block_key") ?? "");
    const look = String(form.get("look") ?? "");
    if (!sourceId || !Number.isInteger(sectionIndex) || !blockKey) {
      return fail(400, {
        action: "blockLook" as const,
        message: "No block was selected.",
      });
    }

    const paper = await defaultPaper(event);
    const [sources, current] = await Promise.all([
      apiFetch<Source[]>(event, `/v1/profiles/${paper.id}/sources`),
      apiFetch<{ layout: Layout }>(event, `/v1/profiles/${paper.id}/layout`),
    ]);
    if (!sources.ok) {
      if (sources.status === 401) redirect(303, "/login");
      return fail(502, {
        action: "blockLook" as const,
        message: messageFor(sources.code),
      });
    }
    if (!current.ok) {
      if (current.status === 401) redirect(303, "/login");
      return fail(502, {
        action: "blockLook" as const,
        message: messageFor(current.code),
      });
    }
    const source = sources.data.find((one) => one.id === sourceId);
    if (!source) {
      return fail(404, {
        action: "blockLook" as const,
        message: messageFor("not_found"),
      });
    }
    // The block must really print this source by name. A block that routes by
    // a tag is not this source's to edit, which the card says in words.
    const here = appearancesOf(current.data.layout, source).find(
      (one) =>
        one.because === "alias" &&
        one.sectionIndex === sectionIndex &&
        one.blockKey === blockKey,
    );
    if (!here) {
      return fail(404, {
        action: "blockLook" as const,
        message:
          "That block does not name this source any more. Reload the page.",
      });
    }

    const parsed = setBlockLook(
      current.data.layout,
      sectionIndex,
      blockKey,
      look,
    );
    if (!parsed.ok) {
      return fail(400, {
        action: "blockLook" as const,
        message: parsed.message,
      });
    }
    const saved = await apiFetch<{ layout: Layout }>(
      event,
      `/v1/profiles/${paper.id}/layout`,
      {
        method: "PUT",
        body: { layout: parsed.layout },
      },
    );
    if (!saved.ok) {
      if (saved.status === 401) redirect(303, "/login");
      const fault = saved.errors?.[0];
      return fail(saved.status >= 500 ? 502 : saved.status, {
        action: "blockLook" as const,
        message: fault ? describeLayoutFault(fault) : messageFor(saved.code),
      });
    }
    const label =
      LOOK_CHOICES.find((choice) => choice.value === look)?.label ?? look;
    return {
      action: "blockLook" as const,
      message: `${here.section} now prints ${source.name} as ${label}. The next edition shows it.`,
      appearance: { ...here, look },
    };
  },

  ...sourceActions,
  ...connectionActions,

  generate: async (event) => {
    const paper = await defaultPaper(event);
    const result = await apiFetch<GenerateResponse>(
      event,
      `/v1/profiles/${paper.id}/editions`,
      { method: "POST" },
    );
    if (!result.ok) {
      if (result.status === 401) redirect(303, "/login");
      return fail(result.status >= 500 ? 502 : result.status, {
        action: "generate" as const,
        message: messageFor(result.code),
      });
    }
    // `build` asks the page for the pour; `job` alone only marks a job in flight.
    const slug = (event.params as { slug?: string } | undefined)?.slug;
    redirect(
      303,
      `${slug ? `/papers/${encodeURIComponent(slug)}/sources` : '/sources'}?build=${encodeURIComponent(String(result.data.job_id))}`,
    );
  },

  logout: async (event) => {
    // The API revokes the session and answers with a cookie that clears it.
    await postAuth(event, "/v1/logout", null);
    // Drop it here too, so an unreachable API does not leave the user looking signed in.
    event.cookies.delete("tdt_session", { path: "/" });
    redirect(303, "/login");
  },
};
