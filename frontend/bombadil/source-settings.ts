/**
 * Bombadil trial: one surface, one invariant.
 *
 * Surface: the source-settings card on `/papers/[slug]/sources`
 * (`?settings=<source id>`), the modal a reader opens to edit one source.
 * Invariant (ADR-0014, accepted 2026-10-21): secrets are write-only — "the app
 * never shows a stored secret", "Secrets appear only as password inputs", and
 * "A stored secret cannot reach a response, a log line, or a validation error."
 * (`AGENTS.md` §Non-negotiable contracts: "Never log secrets or item content.")
 *
 * Only the browser-visible arm is claimed here: a secret the reader types shows
 * up in that password input and nowhere else — not in the DOM, `localStorage`,
 * `sessionStorage`, or a console warning/error — and once the card marks it
 * stored its value is gone from the page. What the browser cannot see — the
 * API never returning the value, encryption at rest, never logging it — is
 * pinned by `backend/tests/test_source_settings_db.py`
 * (`test_a_secret_is_stored_encrypted_and_never_returned`),
 * `test_source_settings_rules.py` (`test_errors_never_carry_the_offending_value`)
 * and `test_source_secrets.py` (`test_ciphertext_does_not_contain_the_plaintext`).
 *
 * Run with `make bombadil-sources` (see docs/bombadil-trial-design.md).
 */
import { always, extract } from "@antithesishq/bombadil";
import {
	registerCustomAction,
	type Point,
	type State,
} from "@antithesishq/bombadil/browser";
import { actions, isAction, weighted, type Range } from "@antithesishq/bombadil/actions";
import { clicks, inputs, reload } from "@antithesishq/bombadil/browser/defaults/actions";
import {
	noConsoleErrors,
	noUncaughtExceptions,
	noUnhandledPromiseRejections,
} from "@antithesishq/bombadil/browser/defaults/properties";

/** A value no real config carries, so seeing it anywhere outside its field is a leak. */
const SENTINEL = "bombadil-secret-7Qx2";

type Rect = { left: number; top: number; right: number; bottom: number };

const card = extract((state: State): Rect | null => {
	const element = state.document.querySelector(".source-settings-card");
	if (!element) return null;
	const { left, top, right, bottom } = element.getBoundingClientRect();
	return { left, top, right, bottom };
});

/** The card says a secret is stored (the `••••••` mark, never the value). */
const storedSecretShown = extract(
	(state: State) => state.document.querySelector('[aria-label="Stored secret"]') !== null,
);

/**
 * The sentinel outside a password input: an attribute, visible text, the JSON
 * editor, an alert, or any non-password control. `outerHTML` does not carry a
 * password input's live value, so typing into the field is not a violation.
 */
const secretOutsidePassword = extract((state: State): boolean => {
	const doc = state.document;
	if ((doc.documentElement.outerHTML ?? "").includes(SENTINEL)) return true;
	const controls = Array.from(doc.querySelectorAll<HTMLInputElement | HTMLTextAreaElement>("textarea, input"));
	return controls.some(
		(control) => control.type !== "password" && (control.value ?? "").includes(SENTINEL),
	);
});

/** The sentinel anywhere in the page, including a password input's value. */
const secretShownAnywhere = extract((state: State): boolean => {
	const doc = state.document;
	if ((doc.documentElement.outerHTML ?? "").includes(SENTINEL)) return true;
	const controls = Array.from(doc.querySelectorAll<HTMLInputElement | HTMLTextAreaElement>("textarea, input"));
	return controls.some((control) => (control.value ?? "").includes(SENTINEL));
});

/**
 * The sentinel in browser storage or in the console. Bombadil 0.8.1's
 * `ConsoleEntry` captures only `warning` and `error` levels — `console.log`
 * (and info/debug) is invisible to `state.console`, so this property cannot
 * see a secret logged with `console.log`; the DOM properties and the backend
 * tests cover the rest.
 */
const secretInStorageOrConsole = extract((state: State): boolean => {
	const storageHit = (storage: Storage): boolean => {
		for (let i = 0; i < storage.length; i++) {
			const key = storage.key(i);
			if (key === null) continue;
			if (key.includes(SENTINEL) || (storage.getItem(key) ?? "").includes(SENTINEL)) return true;
		}
		return false;
	};
	if (storageHit(state.window.localStorage) || storageHit(state.window.sessionStorage)) return true;
	return state.console.some((entry) => JSON.stringify(entry.args).includes(SENTINEL));
});

const saveEnabled = extract((state: State): boolean => {
	const button = Array.from(state.document.querySelectorAll("button")).find(
		(button) => (button.textContent ?? "").trim() === "Save changes",
	) as HTMLButtonElement | undefined;
	return !!button && !button.disabled;
});

/** ADR-0014 §6: a secret appears only in the password input being typed into. */
export const a_secret_appears_only_in_a_password_input = always(
	() => !secretOutsidePassword.current,
);

/** ADR-0014: once the card marks a secret stored, its value is never shown. */
export const a_saved_secret_is_never_shown = always(
	() => !(storedSecretShown.current && secretShownAnywhere.current),
);

/** ADR-0014 + AGENTS.md:66: a typed secret never reaches storage or the console. */
export const a_secret_is_never_in_storage_or_the_console = always(
	() => !secretInStorageOrConsole.current,
);

function inCard(point: Point<Range>): boolean {
	const rect = card.current;
	if (rect === null) return false;
	const { x, y } = point;
	return (
		typeof x === "number" &&
		typeof y === "number" &&
		x >= rect.left &&
		x <= rect.right &&
		y >= rect.top &&
		y <= rect.bottom
	);
}

/**
 * Exploration stays inside the settings card: no close/cancel link (the trial
 * owns one modal), no look menu, no paper behind the dialog.
 */
const cardClicks = clicks.filter((action) => {
	if (!isAction(action, "Click")) return false;
	if (!inCard(action.Click.point)) return false;
	const { href, accessibleName } = action.Click.fingerprint;
	return href !== "/sources" && accessibleName !== "Close source settings";
});

/**
 * Typing stays in the card too: Escape closes the native modal, which leaves
 * the trial's one surface, so the default input keys drop it.
 */
const cardInputs = inputs.filter(
	(action) => !(isAction(action, "PressKey") && action.PressKey.code === 27),
);

/** Reloading only keeps the card when the settings URL is still the current one. */
const cardReload = reload.when(() => card.current !== null);

/** Types the sentinel into the secret field, opening "Replace" if it is stored. */
const typeSecret = registerCustomAction("typeSecret", async (document, _window, value: string) => {
	let input = document.querySelector<HTMLInputElement>("input.secret-input");
	if (!input) {
		const replace = document.querySelector<HTMLButtonElement>('button[aria-label="Replace API key"]');
		replace?.click();
		for (let i = 0; i < 40 && !input; i++) {
			await new Promise((resolve) => setTimeout(resolve, 25));
			input = document.querySelector<HTMLInputElement>("input.secret-input");
		}
	}
	if (!input) throw new Error("the API key field did not open");
	const setValue = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set;
	setValue?.call(input, value);
	input.dispatchEvent(new Event("input", { bubbles: true }));
	input.focus();
});

const saveCard = registerCustomAction("saveCard", async (document) => {
	const button = Array.from(document.querySelectorAll("button")).find(
		(button) => (button.textContent ?? "").trim() === "Save changes",
	) as HTMLButtonElement | undefined;
	if (!button || button.disabled) throw new Error("Save is not enabled");
	button.click();
});

export const typeSecretSentinel = actions(() => {
	if (card.current === null) return [];
	return [typeSecret(SENTINEL)];
});

export const saveCardNow = actions(() => (saveEnabled.current ? [saveCard()] : []));

export const cardActions = weighted([
	[100, cardClicks],
	[60, cardInputs],
	[60, typeSecretSentinel],
	[20, saveCardNow],
	[5, cardReload],
]);

export { noConsoleErrors, noUncaughtExceptions, noUnhandledPromiseRejections };
