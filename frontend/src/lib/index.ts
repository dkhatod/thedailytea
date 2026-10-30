// place files you want to import through the `#lib` alias in this folder.
/**
 * Shared look for form controls, after the sign-in card (layout.css, "Paper
 * screens"): a line under the text, thicker and tea-coloured on focus.
 */
export const inputClass =
	'w-full border-0 border-b border-(--pp-ink-3) bg-transparent px-0 py-2 text-base ' +
	'text-(--pp-ink) placeholder:text-(--pp-ink-3) placeholder:italic ' +
	'focus:border-b-2 focus:border-(--pp-tea) aria-invalid:border-(--pp-red)';

export const buttonClass =
	'w-full rounded-md bg-(--pp-coffee) px-4 py-3 font-ui text-[11px] font-semibold ' +
	'tracking-[0.24em] text-(--pp-paper) uppercase hover:bg-(--pp-tea) disabled:opacity-60';

/** A small-caps label, as above the sign-in fields. */
export const labelClass =
	'font-ui text-[10px] font-semibold tracking-[0.18em] text-(--pp-ink-3) uppercase';

/** A link in the card: coffee, with a tea underline. */
export const linkClass =
	'font-semibold text-(--pp-coffee) underline decoration-(--pp-tea) underline-offset-4';
