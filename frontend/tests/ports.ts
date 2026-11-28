/**
 * The two local servers every e2e lane must own.
 *
 * Playwright's `use.baseURL` and the preview webServer read `PREVIEW_PORT`;
 * the fake API reads `FAKE_API_PORT`. Tests that need an absolute URL (cookie
 * domains, APIRequestContext calls) derive it here instead of naming a port,
 * so a second lane cannot silently address the first lane's server.
 */
export const previewPort = process.env.PREVIEW_PORT ?? process.env.WORKSPACE_TEST_PORT ?? '4173';
export const PREVIEW_URL = `http://localhost:${previewPort}`;
export const FAKE_API = `http://localhost:${process.env.FAKE_API_PORT ?? 4180}`;
