/**
 * The connected-account form actions (docs/adr/0118), mounted by the pages that
 * show a connection card: start a sign-in, disconnect, and add the source a
 * connected account makes. Every one works as a plain form post.
 *
 * The browser never sees a token: the API starts the sign-in (it holds the
 * app's secret), the provider sends the browser back to the callback route, and
 * the API finishes it. These actions only carry an id and a redirect.
 */
import { fail, redirect, type RequestEvent } from "@sveltejs/kit";
import { connectedSourceName, providerName } from "../paper/connections";
import { apiFetch, messageFor } from "./api";
import type { AddSourceResponse } from "../paper/types";

const PROVIDER = /^[a-z]{1,32}$/;
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/**
 * Where a provider's sign-in page lives. The browser is sent only here: an
 * address the API returns on any other origin is refused, not followed.
 */
const SIGN_IN_ORIGIN: Record<string, string> = {
  spotify: "https://accounts.spotify.com",
};

/** Plugin id per provider: the source an account makes. */
const PLUGIN_FOR: Record<string, string> = { spotify: "spotify" };

export const connectionActions = {
  /**
   * Starts a sign-in and sends the browser to the provider's page. Also the
   * "Reconnect" button: a reconnect is the same flow, and the same account
   * comes back as the same connection, so its sources work again.
   */
  connectProvider: async (event: RequestEvent) => {
    const form = await event.request.formData();
    const provider = String(form.get("provider") ?? "");
    if (!PROVIDER.test(provider)) {
      return fail(400, {
        action: "connectProvider" as const,
        message: messageFor("not_found"),
      });
    }
    const result = await apiFetch<{ authorize_url: string }>(
      event,
      `/v1/connections/${provider}/start`,
      { method: "POST", body: { return_to: "/sources" } },
    );
    if (!result.ok) {
      if (result.status === 401) redirect(303, "/login");
      return fail(result.status >= 500 ? 502 : result.status, {
        action: "connectProvider" as const,
        message: messageFor(result.code),
      });
    }
    // The provider's own page, on its own domain: a full navigation, not a route.
    const allowed = SIGN_IN_ORIGIN[provider];
    let target: URL | null = null;
    try {
      target = new URL(result.data.authorize_url);
    } catch {
      // Not an address: refused below.
    }
    if (!allowed || !target || target.origin !== allowed) {
      return fail(502, {
        action: "connectProvider" as const,
        message: messageFor("unavailable"),
      });
    }
    redirect(303, target.href, { external: [allowed] });
  },

  /** Forgets the stored tokens. The sources stay and read "Reconnect". */
  disconnectProvider: async (event: RequestEvent) => {
    const form = await event.request.formData();
    const id = String(form.get("connection_id") ?? "");
    if (!UUID.test(id)) {
      return fail(400, {
        action: "disconnectProvider" as const,
        message: messageFor("not_found"),
      });
    }
    const result = await apiFetch<unknown>(
      event,
      `/v1/connections/${id}/disconnect`,
      {
        method: "POST",
      },
    );
    if (!result.ok) {
      if (result.status === 401) redirect(303, "/login");
      return fail(result.status >= 500 ? 502 : result.status, {
        action: "disconnectProvider" as const,
        message: messageFor(result.code),
      });
    }
    return { action: "disconnectProvider" as const, disconnected: true };
  },

  /**
   * Adds the source a connected account makes, with its default parts. No first
   * fetch is waited for: a Spotify account that is not allowed (development
   * mode) would be refused as "not a feed", which is the wrong sentence. The
   * source row shows how its first fetch went.
   */
  addConnected: async (event: RequestEvent) => {
    const form = await event.request.formData();
    const provider = String(form.get("provider") ?? "");
    const id = String(form.get("connection_id") ?? "");
    const display =
      String(form.get("display_name") ?? "").trim() || providerName(provider);
    const pluginId = PLUGIN_FOR[provider];
    if (!pluginId || !UUID.test(id)) {
      return fail(400, {
        action: "addConnected" as const,
        message: messageFor("not_found"),
      });
    }
    const result = await apiFetch<AddSourceResponse>(
      event,
      "/v1/sources",
      {
        method: "POST",
        body: {
          type: "plugin",
          plugin_id: pluginId,
          config: { connection_id: id },
          name: connectedSourceName(providerName(provider), display),
          verify: false,
        },
      },
    );
    if (!result.ok) {
      if (result.status === 401) redirect(303, "/login");
      return fail(result.status >= 500 ? 502 : result.status, {
        action: "addConnected" as const,
        message: messageFor(result.code),
      });
    }
    // The same answer `addSource` gives, so the page confirms it the same way
    // ("Following Spotify · Ada") and lists the new source.
    return {
      action: "addSource" as const,
      added: result.data.name,
      already: result.data.already_following,
    };
  },

  /**
   * Stores the instance's Spotify app — client id, secret and the address its
   * sign-in returns to — encrypted in the database (ADR-0128). Only an admin
   * may: the API answers 403 for anyone else, and the form is hidden from them.
   *
   * The secret is posted once and never read back: the page shows a masked id
   * afterwards, so a browser cannot recover a credential it did not already have.
   */
  setInstanceApp: async (event: RequestEvent) => {
    const form = await event.request.formData();
    const clientId = String(form.get("client_id") ?? "").trim();
    const clientSecret = String(form.get("client_secret") ?? "").trim();
    const publicBaseUrl = String(form.get("public_base_url") ?? "").trim();
    if (!clientId || !clientSecret || !publicBaseUrl) {
      return fail(400, {
        action: "setInstanceApp" as const,
        message: "The client id, client secret and address are all required.",
      });
    }
    const result = await apiFetch<unknown>(
      event,
      "/v1/instance/connected-app",
      {
        method: "PUT",
        body: {
          client_id: clientId,
          client_secret: clientSecret,
          public_base_url: publicBaseUrl,
        },
      },
    );
    if (!result.ok) {
      if (result.status === 401) redirect(303, "/login");
      return fail(result.status >= 500 ? 502 : result.status, {
        action: "setInstanceApp" as const,
        message: messageFor(result.code),
      });
    }
    return {
      action: "setInstanceApp" as const,
      ok: true,
      message: "Stored. Connect Spotify is offered on this instance now.",
    };
  },

  /** Forgets the stored app; the environment decides again (ADR-0128). */
  clearInstanceApp: async (event: RequestEvent) => {
    const result = await apiFetch<unknown>(
      event,
      "/v1/instance/connected-app",
      {
        method: "DELETE",
      },
    );
    if (!result.ok) {
      if (result.status === 401) redirect(303, "/login");
      return fail(result.status >= 500 ? 502 : result.status, {
        action: "clearInstanceApp" as const,
        message: messageFor(result.code),
      });
    }
    return {
      action: "clearInstanceApp" as const,
      ok: true,
      message: "Cleared.",
    };
  },
};
